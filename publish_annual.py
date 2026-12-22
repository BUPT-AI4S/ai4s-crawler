"""Build one year's annual files, snapshot and publishing archive from per-source files.

    python publish_annual.py metadata --year 2023 --manifest run-manifest-2023.json --archive out.tar.gz

Reads one source at a time, so memory stays small. The archive holds the per-source files, the
snapshot and the annual ai4s.json, but not the annual papers.json (Git LFS): the snapshot records
its digest. `captured_at` must never change once published, so an existing snapshot is refused.

--vocabulary-commit names the crawler commit whose tag-vocabulary.json screened the candidates;
the snapshot also records the sha256 of the file actually loaded, so the two can be checked.
"""
import argparse
import hashlib
import json
import os
import tarfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ai4s_filter import _VOCABULARY

NAMES = ('papers.json', 'ai4s.json')
GITHUB_LIMIT = 100 * 1024 * 1024


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return {'sha256': digest.hexdigest(), 'bytes': path.stat().st_size}


def assemble(root, year, sources, states):
    annual = root / str(year)
    stage = {name: annual / f'.{name}.merge' for name in NAMES}
    rows, empty = [], dict.fromkeys(NAMES, True)
    streams = {name: path.open('w', encoding='utf-8', newline='\n') for name, path in stage.items()}
    try:
        for source in sources:
            data = {name: read(root / source / str(year) / name) for name in NAMES}
            papers, candidates = (data[name] for name in NAMES)
            ids = {row['id'] for row in papers}
            for row in papers + candidates:
                if row['venue'] != source or str(row['year']) != str(year):
                    raise ValueError(f'{source}: record {row["id"]} belongs to {row["venue"]} {row["year"]}')
            if any(row['id'] not in ids for row in candidates):
                raise ValueError(f'{source}: a candidate is missing from papers.json')
            state = states[source]
            if state not in ('completed', 'abstract_incomplete', 'not_held') or (state == 'not_held' and papers):
                raise ValueError(f'{source}: state {state} with {len(papers)} papers is not publishable')
            for name, records in data.items():
                if records:
                    streams[name].write(('[\n' if empty[name] else ',\n') +
                                        json.dumps(records, ensure_ascii=False, indent=2)[2:-2])
                    empty[name] = False
            rows.append({'source': source, 'state': state, 'missing_files': [], 'papers': len(papers),
                         'with_abstract': sum(bool((r.get('abstract') or '').strip()) for r in papers),
                         'ai4s': len(candidates), 'duplicate_ids': len(papers) - len(ids)})
        for name, stream in streams.items():
            stream.write('[]\n' if empty[name] else '\n]\n')
    finally:
        for stream in streams.values():
            stream.close()
    return stage, rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--year', type=int, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--scope', default='')
    parser.add_argument('--vocabulary-commit', required=True,
                        help='crawler commit whose tag-vocabulary.json matches the deployed file')
    args = parser.parse_args()
    annual = args.root / str(args.year)
    if (annual / 'snapshot.json').exists():
        parser.error(f'{annual / "snapshot.json"} exists; captured_at must not change after publishing')
    sources = sorted(set(read(args.manifest)['sources']))
    states = {row['source']: row['state'] for row in read(annual / 'run-status.json')}
    stage, rows = assemble(args.root, args.year, sources, states)
    if stage['ai4s.json'].stat().st_size > GITHUB_LIMIT:
        raise SystemExit('annual ai4s.json is over 100 MB; split it with annual_candidates.write_shards')
    snapshot = {
        'year': args.year, 'scope': args.scope or f'{args.year} source manifest',
        'captured_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        'vocabulary_commit': args.vocabulary_commit,
        'vocabulary_sha256': fingerprint(_VOCABULARY)['sha256'] if _VOCABULARY.exists() else None,
        'states': Counter(row['state'] for row in rows),
        'sources': rows, 'totals': {k: sum(r[k] for r in rows) for k in ('papers', 'with_abstract', 'ai4s')},
        'annual_files': {name: fingerprint(path) for name, path in stage.items()},
    }
    for name, path in stage.items():
        os.replace(path, annual / name)
    (annual / 'snapshot.json').write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with tarfile.open(args.archive, 'w:gz', compresslevel=3) as bundle:
        for name in ('snapshot.json', 'ai4s.json'):
            bundle.add(annual / name, arcname=f'metadata/{args.year}/{name}')
        for source in sources:
            for name in NAMES:
                path = args.root / source / str(args.year) / name
                if path.stat().st_size > GITHUB_LIMIT:
                    raise SystemExit(f'{path} is over 100 MB')
                bundle.add(path, arcname=f'metadata/{source}/{args.year}/{name}')
    print(json.dumps(snapshot['totals']), dict(snapshot['states']), args.archive.stat().st_size)


if __name__ == '__main__':
    main()
