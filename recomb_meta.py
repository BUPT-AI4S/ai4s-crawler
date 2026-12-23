"""RECOMB editions without an LNCS volume (2021): the conference's own proceedings directory.

The conference paper is identified by its preprint DOI where there is one: the journal version often
appeared later under another title.
"""
from loguru import logger

from abstract_sources import fill_abstracts
from ccf_venues import CONFERENCES, annotate_ccf_record
from conference_meta import crossref_abstract
from fetch_util import get_json
from kdd_meta import _doi_key, openalex_abstracts
from paper_record import make_record, norm_space

LIST_URL = 'https://recomb.org/proceedings/json/recomb{year}.json'
PAGE_URL = 'https://recomb.org/proceedings/proceedings/2025-2021/{year}/'


def crawl_recomb(year: int, limit: int | None, existing: dict, on_new) -> list[dict]:
    papers = (get_json(LIST_URL.format(year=year), timeout=60).get('papers') or [])[:limit]
    if not papers:
        raise RuntimeError(f'RECOMB {year}: 官方目录没有论文，不能认定采集完整')
    records = []
    for paper in papers:
        doi = _doi_key(paper.get('preprint_doi') or paper.get('journal_doi'))
        title = norm_space(paper.get('title'))
        row = make_record(
            id=doi or f'recomb-{year}:{title}', doi=doi, venue='recomb', venue_type='conference', year=year,
            conference_title=CONFERENCES['recomb']['name'], title=title,
            authors=[name.strip() for name in (paper.get('author') or '').split(',') if name.strip()],
            published=str(year), url=f'https://doi.org/{doi}' if doi else PAGE_URL.format(year=year),
            source='recomb.org', article_type='Conference Paper', track='main', booktitle='RECOMB')
        cached = existing.get(row['id'])
        if cached and cached.get('abstract'):
            row['abstract'], row['source'] = cached['abstract'], cached.get('source') or row['source']
        records.append(annotate_ccf_record(row, 'recomb'))
    found = fill_abstracts([r['doi'] for r in records if r['doi'] and not r.get('abstract')], openalex_abstracts)
    for row in records:
        match = found.get(_doi_key(row['doi']))
        if match and not row.get('abstract'):
            row['abstract'], host = match
            row['source'] = f'recomb.org+{host}'
        if row['doi'] and not row.get('abstract'):
            try:
                row['abstract'] = crossref_abstract(row['doi'])
            except Exception as exc:  # noqa: BLE001 - keep the record, flag the gap
                logger.warning(f"摘要补全失败 {row['id']}: {exc}")
        row['screening_status'] = 'ready' if row.get('abstract') else 'needs_abstract'
        on_new(row)
    return records
