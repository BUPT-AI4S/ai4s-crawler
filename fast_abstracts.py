"""Fill the missing abstracts of a whole year by DOI, several services at once.

    python fast_abstracts.py metadata --year 2020 --manifest run-manifest-2020.json

OpenAlex answers first. Then OpenAIRE (10 DOIs a request, its maximum, many requests at a time within its
hourly quota) and Europe PMC (200 DOIs a request) work through one shared list from opposite ends:
OpenAIRE from the papers whose title mentions AI, Europe PMC from the biomedical journals. Semantic
Scholar is asked without a key as long as it answers. Hits are written back every few minutes, so a
stopped run continues where it was. Do not run it while a crawl of the same year is writing.
"""
import argparse
import json
import multiprocessing
import os
import sqlite3
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from loguru import logger

import academic
from abstract_sources import _openaire_text
from ai4s_filter import select_ai4s
from ai4s_taxonomy import has_ai_evidence
from fetch_util import get_json, request_post
from journal_abstract_backfill import _abstract_gap, _has_abstract, _parallel_openalex
from kdd_meta import _doi_key, _strip_jats
from paper_record import dump_records, load_records

GRAPH = 'https://api.openaire.eu/graph/v2/researchProducts'
EPMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/searchPOST'
S2 = 'https://api.semanticscholar.org/graph/v1/paper/batch'
WRITE_EVERY = 300
SCREEN_PROCESSES = max(1, min(16, (os.cpu_count() or 2) // 4))
BIOMEDICAL = ('medic', 'clinic', 'cancer', 'oncol', 'lancet', 'cell', 'bio', 'gene', 'genom', 'neuro', 'immun',
              'pharm', 'drug', 'health', 'disease', 'cardi', 'surg', 'psych', 'nutri', 'food', 'patholog', 'blood')


def openaire_batch(dois):
    data = get_json(GRAPH, params={'pid': ','.join(dois), 'pageSize': 100}, timeout=60, retries=1, sleep_s=0)
    found, wanted = {}, set(dois)
    for product in data.get('results') or []:
        text = next((t for t in map(_openaire_text, product.get('descriptions') or []) if len(t) > 200), None)
        if text:
            for pid in product.get('pids') or []:
                doi = _doi_key(pid.get('value')) if pid.get('scheme') == 'doi' else None
                if doi in wanted:
                    found.setdefault(doi, text)
    return found


def europe_pmc_batch(dois):
    query = '(' + ' OR '.join(f'DOI:"{doi}"' for doi in dois) + ') AND HAS_ABSTRACT:y'
    response = request_post(EPMC, data={'query': query, 'format': 'json', 'resultType': 'core', 'pageSize': 1000},
                            timeout=60)
    response.raise_for_status()
    found, wanted = {}, set(dois)
    for record in response.json().get('resultList', {}).get('result', []):
        doi, text = _doi_key(record.get('doi')), _strip_jats(record.get('abstractText'))
        if doi in wanted and text:
            found.setdefault(doi, text)
    return found


def semantic_scholar_batch(dois):
    response = request_post(S2, params={'fields': 'abstract'}, json={'ids': [f'DOI:{doi}' for doi in dois]},
                            timeout=60)
    response.raise_for_status()
    return {doi: item['abstract'].strip() for doi, item in zip(dois, response.json())
            if item and len((item.get('abstract') or '').strip()) > 100}


class Pool:
    """The DOIs still without an abstract; each service takes the ones it has not tried."""

    def __init__(self, order):
        self.order, self.found, self.lock = order, {}, threading.Lock()
        self.position = {}
        self.stopped = threading.Event()  # ends a service that is only waiting out its rate limit
        self.new, self.hits, self.asked = {}, Counter(), Counter()

    def take(self, service, order, size):
        with self.lock:
            at, batch = self.position.get(service, 0), []
            while at < len(order) and len(batch) < size:
                if order[at] not in self.found:
                    batch.append(order[at])
                at += 1
            self.position[service] = at
            return batch

    def add(self, service, asked, hits):
        with self.lock:
            self.asked[service] += asked
            for doi, text in hits.items():
                if doi not in self.found:
                    self.found[doi] = self.new[doi] = (text, service)
                    self.hits[service] += 1

    def drain(self):
        with self.lock:
            new, self.new = self.new, {}
            return new


def ask(pool, service, order, size, lookup, retries=4, wait=20):
    """One worker of one service. A failing batch is retried, then left for the other services."""
    failures = 0
    while batch := pool.take(service, order, size):
        for attempt in range(retries):
            try:
                pool.add(service, len(batch), lookup(batch))
                failures = 0
                break
            except Exception as exc:  # noqa: BLE001 - one batch must not stop the year
                error = exc
                if service != 'semanticscholar.org':
                    time.sleep(wait * (attempt + 1))
                elif pool.stopped.wait(wait * (attempt + 1)):
                    return
        else:
            failures += 1
            logger.warning(f'{service}: 一批 {len(batch)} 篇查询失败: {str(error)[:160]}')
            if failures >= 5:
                logger.warning(f'{service}: 连续失败，本次停用')
                return


def write_back(root, year, new, by_source, cache_path):
    if not new:
        return
    with closing(sqlite3.connect(cache_path, timeout=120)) as cache, cache:
        cache.execute('CREATE TABLE IF NOT EXISTS abstracts (doi TEXT PRIMARY KEY, abstract TEXT, source TEXT)')
        cache.executemany('INSERT OR IGNORE INTO abstracts VALUES (?, ?, ?)',
                          [(doi, text, host) for doi, (text, host) in new.items()])
    apply(root, year, new, by_source)


def apply(root, year, new, by_source):
    """Write hits into their sources and screen those again. Screening is pure CPU, so several processes share it."""
    jobs = []
    for source, dois in by_source.items():
        hits = {doi: new[doi] for doi in dois & new.keys()}
        if hits:
            jobs.append((root / source / str(year), hits))
    jobs.sort(key=lambda job: -len(job[1]))
    if len(jobs) < 8:
        for job in jobs:
            apply_source(job)
        return
    # spawn: this process already runs threads, which do not survive a fork
    with ProcessPoolExecutor(SCREEN_PROCESSES, mp_context=multiprocessing.get_context('spawn')) as pool:
        for _ in pool.map(apply_source, jobs):
            pass


def apply_source(job):
    folder, hits = job
    rows = load_records(folder / 'papers.json')
    if not rows:
        raise RuntimeError(f'{folder}: papers.json 读不出来，不覆盖')
    for row in rows:
        hit = hits.get(_doi_key(row.get('doi')))
        if hit and not _has_abstract(row):
            row['abstract'] = hit[0]
            row['source'] = f'{row.get("source") or "metadata"}+{hit[1]}'
            row['screening_status'] = ('needs_article_type' if row.get('article_type') in (None, 'unknown')
                                       else 'ready')
    dump_records(folder / 'papers.json', rows)
    dump_records(folder / 'ai4s.json', select_ai4s(rows))


def cached_abstracts(cache_path, dois):
    found = {}
    if Path(cache_path).exists():
        with closing(sqlite3.connect(cache_path, timeout=120)) as cache:
            for start in range(0, len(dois), 500):
                batch = dois[start:start + 500]
                found.update({doi: (text, host) for doi, text, host in cache.execute(
                    f'SELECT doi, abstract, source FROM abstracts WHERE doi IN ({",".join("?" * len(batch))})', batch)
                    if text})
    return found


def import_hits(cache_path, stream):
    """Store what abstract_worker.py found elsewhere; the next run applies it from the cache."""
    hits = {}
    for line in stream:
        item = json.loads(line)
        text = _openaire_text(item.get('text'))
        if len(text or '') > 200 and _doi_key(item.get('doi')):
            hits[_doi_key(item['doi'])] = text
    with closing(sqlite3.connect(cache_path, timeout=120)) as cache, cache:
        cache.execute('CREATE TABLE IF NOT EXISTS abstracts (doi TEXT PRIMARY KEY, abstract TEXT, source TEXT)')
        cache.executemany('INSERT OR IGNORE INTO abstracts VALUES (?, ?, ?)',
                          [(doi, text, 'openaire.eu') for doi, text in hits.items()])
    return len(hits)


def missing(root, year, sources, titles):
    by_source, ai, medical = {}, [], set()
    order = []
    for source in sources:
        path = root / source / str(year) / 'papers.json'
        rows = [row for row in load_records(path) if not _has_abstract(row) and _doi_key(row.get('doi'))
                and row.get('ccf_paper_status') != 'excluded'] if path.exists() else []
        by_source[source] = {_doi_key(row['doi']) for row in rows}
        biomedical = any(word in titles.get(source, '').lower() for word in BIOMEDICAL)
        for row in rows:
            doi = _doi_key(row['doi'])
            order.append(doi)
            if biomedical:
                medical.add(doi)
            if has_ai_evidence({'title': row.get('title')}):
                ai.append(doi)
    first = set(ai)
    return by_source, first, medical, list(dict.fromkeys(ai + [doi for doi in order if doi not in first]))


def run(root, year, sources, titles, workers):
    cache_path = root / 'journal-abstract-cache.sqlite3'
    by_source, first, medical, order = missing(root, year, sources, titles)
    logger.info(f'{year}: 缺摘要 {len(order)} 篇，其中标题带 AI 的 {len(first)} 篇')
    cached = cached_abstracts(cache_path, order)
    apply(root, year, cached, by_source)
    order = [doi for doi in order if doi not in cached]
    pool, started = Pool(order), time.time()

    def report():
        logger.info(f'{year}: 已补 {len(cached) + len(pool.found)}，用时 {(time.time() - started) / 60:.0f} 分钟；'
                    + '；'.join(f'{name} {pool.hits[name]}/{asked}' for name, asked in pool.asked.items()))

    try:
        _parallel_openalex(order, on_batch=lambda hits: pool.add('openalex.org', 0, hits))
        pool.asked['openalex.org'] = len(order)
    except Exception as exc:  # noqa: BLE001 - the other services cover the same papers
        logger.warning(f'OpenAlex 中断: {str(exc)[:160]}')
    write_back(root, year, pool.drain(), by_source, cache_path)
    report()

    general = sorted(order, key=lambda doi: (doi not in first, doi in medical))
    biomedical = [doi for doi in order if doi in medical] + [doi for doi in order if doi not in medical]
    jobs = [('openaire.eu', general, 10, openaire_batch)] * workers
    jobs += [('europepmc.org', biomedical, 200, europe_pmc_batch), ('semanticscholar.org', general, 500,
                                                                   semantic_scholar_batch)]
    with ThreadPoolExecutor(len(jobs)) as executor:
        futures = [executor.submit(ask, pool, *job) for job in jobs]
        written = time.time()
        while not all(future.done() for future in futures[:-1]):  # not worth waiting for Semantic Scholar alone
            time.sleep(1)
            if time.time() - written > WRITE_EVERY:
                write_back(root, year, pool.drain(), by_source, cache_path)
                report()
                written = time.time()
        pool.position['semanticscholar.org'] = len(general)
        pool.stopped.set()
    write_back(root, year, pool.drain(), by_source, cache_path)
    report()

    status = root / str(year) / 'run-status.json'
    states = {row['source']: row['state'] for row in load_records(status)}
    for source in sources:
        if states.get(source) in ('completed', 'abstract_queued', 'backfilling', 'abstract_incomplete'):
            states[source] = 'abstract_incomplete' if _abstract_gap(root, year, source)[0] else 'completed'
    academic.write_run_status(root, year, states)
    logger.info(f'{year}: 状态 {dict(Counter(states.values()))}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--year', type=int)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--import-hits', action='store_true', help='从标准输入读 abstract_worker.py 的结果，写入摘要缓存')
    parser.add_argument('--list-missing', action='store_true',
                        help='只列出已采完来源中缺摘要的 DOI，交给 abstract_worker.py')
    parser.add_argument('--workers', type=int, default=12, help='同时发给 OpenAIRE 的请求数')
    args = parser.parse_args()
    cache_path = args.root / 'journal-abstract-cache.sqlite3'
    if args.import_hits:
        print(import_hits(cache_path, sys.stdin))
        return
    if not (args.year and args.manifest):
        parser.error('需要 --year 和 --manifest')
    manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
    if args.list_missing:
        states = {row['source']: row['state'] for row in load_records(args.root / str(args.year) / 'run-status.json')}
        ready = [source for source in manifest['sources'] if states.get(source) == 'abstract_queued']
        _, first, medical, order = missing(args.root, args.year, ready, manifest.get('source_titles') or {})
        cached = cached_abstracts(cache_path, order)
        print('\n'.join(sorted((doi for doi in order if doi not in cached),
                               key=lambda doi: (doi not in first, doi in medical))))
        return
    run(args.root, args.year, manifest['sources'], manifest.get('source_titles') or {}, args.workers)


if __name__ == '__main__':
    sys.exit(main())
