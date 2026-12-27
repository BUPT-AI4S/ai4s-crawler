"""Crossref 正式论文集采集：DBLP 尚未收录某届会议时的备用路径。

`crossref_proceedings.json` 按「会议 → 年份」登记该届正式论文集在 Crossref 上的识别方式：

- `container_titles`：论文集的完整名称，按 Crossref `container-title` 精确匹配；
- `issn` + `issues`：会议论文刊登在期刊专辑时（如 ISSTA 的 PACMSE、ISMB 的 Bioinformatics 增刊），
  按期刊 ISSN、出版年份和期号枚举；不写 `issues` 时取该年全部；主会论文次年才见刊时
  （如 IEEE VIS 刊于次年 1 月的 TVCG）用 `pub_year` 指定出版年份；与普通论文同期时用 `page_prefix`
  按页码前缀区分（如 ISMB 2019 的 i4-i12）；
- `isbns`：按卷出版的丛书论文集（如 LNCS），按各卷 ISBN 枚举。

只采登记了的届次，不猜名称。记录字段与 DBLP 路径一致，摘要依次取 Crossref、
`abstract_sources.fill_abstracts`（OpenAlex、Europe PMC、PubMed、Semantic Scholar）和出版社公开 HTML。
"""
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup
from loguru import logger

from abstract_sources import fill_abstracts
from ccf_venues import CONFERENCES, annotate_ccf_record
from fetch_util import bibliography_only, get_json
from kdd_meta import _doi_key, openalex_abstracts
from paper_record import make_record, norm_space

API = 'https://api.crossref.org/works'
SPEC_FILE = Path(__file__).with_name('crossref_proceedings.json')
ROWS = 1000
SELECT = 'DOI,title,author,container-title,page,issued,published,abstract,type,issue,volume,URL'


def load_specs() -> dict:
    return json.loads(SPEC_FILE.read_text(encoding='utf-8')) if SPEC_FILE.exists() else {}


def spec_for(venue: str, year: int) -> dict | None:
    return load_specs().get(venue, {}).get(str(year))


def _clean(text: str | None) -> str | None:
    if not text:
        return None
    return norm_space(BeautifulSoup(text, 'lxml').get_text(' ', strip=True))


def _abstract(text: str | None) -> str | None:
    value = _clean(text)
    return re.sub(r'^(?:abstract|summary)[\s:.]*', '', value, flags=re.I) or None if value else None


def _pages(params: dict):
    cursor, fetched = '*', 0
    while True:
        message = get_json(API, params={**params, 'cursor': cursor, 'rows': ROWS, 'select': SELECT},
                           timeout=60, retries=3)['message']
        items = message.get('items') or []
        yield items
        cursor = message.get('next-cursor')
        fetched += len(items)
        total = message.get('total-results')
        if not isinstance(total, int):
            if not items or not cursor or len(items) < ROWS:
                return
        elif fetched >= total:
            return
        elif not items or not cursor:
            raise RuntimeError(f'Crossref 只返回 {fetched}/{total} 条，保留断点后重试')


def _container_items(title: str, year: int) -> list[dict]:
    if ',' not in title:
        # 精确过滤；Crossref 的 filter 以逗号分隔，含逗号的名称改走检索加本地精确比对。
        return [it for page in _pages({'filter': f'container-title:{title}'}) for it in page]
    # 游标翻页不按相关度排序，这里按相关度用偏移量翻页（Crossref 上限 10000 条）。
    found, empty_pages = [], 0
    params = {'query.container-title': title, 'sort': 'score', 'rows': ROWS, 'select': SELECT,
              'filter': f'from-pub-date:{year - 1}-07-01,until-pub-date:{year + 1}-06-30'}
    for offset in range(0, 10000, ROWS):
        page = get_json(API, params={**params, 'offset': offset}, timeout=60, retries=3)['message']['items']
        hits = [it for it in page if title in (it.get('container-title') or [])]
        found += hits
        empty_pages = 0 if hits else empty_pages + 1
        if not page or (found and empty_pages >= 2) or (not found and offset >= 2 * ROWS):
            break
    return found


def _issue_items(issn: str, issues: list[str], year: int, page_prefix: str = '') -> list[dict]:
    wanted = {i.casefold() for i in issues}
    params = {'filter': f'issn:{issn},from-pub-date:{year}-01-01,until-pub-date:{year}-12-31'}
    return [it for page in _pages(params) for it in page
            if (not wanted or str(it.get('issue') or '').casefold() in wanted)
            and str(it.get('page') or '').startswith(page_prefix)]


def _isbn_items(isbn: str) -> list[dict]:
    return [it for page in _pages({'filter': f'isbn:{isbn}'}) for it in page]


def _record(item: dict, venue: str, year: int) -> dict | None:
    title = _clean((item.get('title') or [None])[0])
    doi = _doi_key(item.get('DOI'))
    if not title or not doi:
        return None
    people = [norm_space(' '.join(p for p in (a.get('given'), a.get('family')) if p) or a.get('name'))
              for a in item.get('author') or []]
    parts = ((item.get('published') or item.get('issued') or {}).get('date-parts') or [[None]])[0]
    published = '-'.join(f'{int(p):02d}' if i else str(p) for i, p in enumerate(parts) if p) or str(year)
    row = make_record(
        id=doi, doi=doi, venue=venue, venue_type='conference', year=year,
        conference_title=(CONFERENCES.get(venue) or {}).get('name'), title=title, authors=[p for p in people if p],
        abstract=_abstract(item.get('abstract')), pages=item.get('page'), published=published,
        url=f'https://doi.org/{doi}', source='crossref.org', article_type='Conference Paper',
        track='unverified', booktitle=(item.get('container-title') or [None])[0],
    )
    return annotate_ccf_record(row, venue)


def crawl_crossref_proceedings(venue: str, year: int, limit: int | None, existing: dict, on_new) -> list[dict]:
    spec = spec_for(venue, year)
    if not spec:
        raise ValueError(f'{venue} {year}: crossref_proceedings.json 未登记该届论文集')
    items = []
    for title in spec.get('container_titles') or []:
        items += _container_items(title, year)
    if spec.get('issn'):
        items += _issue_items(spec['issn'], spec.get('issues') or [], spec.get('pub_year') or year,
                              spec.get('page_prefix') or '')
    for isbn in spec.get('isbns') or []:
        items += _isbn_items(isbn)
    keep = set(spec.get('types') or ['proceedings-article', 'journal-article', 'book-chapter'])
    records, seen = [], set()
    for item in items:
        if item.get('type') not in keep:
            continue
        row = _record(item, venue, year)
        if not row or row['id'] in seen:
            continue
        seen.add(row['id'])
        cached = existing.get(row['id'])
        if cached and cached.get('abstract') and not row.get('abstract'):
            row['abstract'] = cached['abstract']
            row['source'] = cached.get('source') or row['source']
        records.append(row)
        if limit and len(records) >= limit:
            break
    if not records:
        raise RuntimeError(f'{venue} {year}: Crossref 未找到登记的论文集记录，不能认定采集完整')
    logger.info(f'{venue} {year}: Crossref 论文集 {len(records)} 条')
    missing = [r['doi'] for r in records if not r.get('abstract') and r.get('ccf_paper_status') != 'excluded']
    found = fill_abstracts(missing, openalex_abstracts) if missing else {}
    for row in records:
        match = found.get(_doi_key(row['doi']))
        if not row.get('abstract') and match:
            row['abstract'], host = match
            row['source'] = f'crossref.org+{host}'
    from conference_meta import publisher_abstract
    for row in records:
        if not row.get('abstract') and row.get('ccf_paper_status') != 'excluded' and not bibliography_only():
            try:
                row['abstract'] = publisher_abstract(row['url'])
                if row['abstract']:
                    row['source'] = 'crossref.org+publisher'
            except Exception as exc:  # noqa: BLE001 - keep the record, flag the gap
                logger.warning(f"公开HTML摘要不可用 {row['id']}: {exc}")
        row['screening_status'] = 'ready' if row.get('abstract') else 'needs_abstract'
        on_new(row)
    return records
