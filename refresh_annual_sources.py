"""Recrawl or resynchronise individual sources inside an already published year.

    python refresh_annual_sources.py --year 2026 --crawl icme,cikm --sync aaai --tag 20261215

--crawl  reruns academic.crawl_metadata_venue for each source into a temporary directory and
         replaces metadata/<source>/<year>/{papers,ai4s}.json and the source's block in both annual
         files (metadata/<year>/papers.json and ai4s.json).
--merge  like --crawl, but keeps the existing records and candidates of the source and only adds
         crawled records whose id is new (used when the existing set was already reviewed).
--sync   keeps the per-source files as they are (they were updated after the annual export) and
         copies their bibliography into the annual papers.json. The annual candidate list is left
         alone, because owners edit it directly during review.

The snapshot keeps captured_at, so existing reviews and feedback stay valid. Per-source counts,
totals (by difference) and annual file digests are updated, and a block named
roman_sources_<year>_<tag>_refresh records what changed. Files are written with LF line endings.
Source blocks that do not exist yet are appended at the end of the annual files.
"""
import argparse
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=2))


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return {'sha256': h.hexdigest(), 'bytes': path.stat().st_size}


def replace_candidates(path, blocks):
    """Annual ai4s.json keeps one compact record per line; swap each source's lines."""
    lines = path.read_text(encoding='utf-8').split('\n')
    assert lines[0] == '[' and lines[-2] == ']' and lines[-1] == '', path
    body = [line.rstrip(',') for line in lines[1:-2]]
    venues = [json.loads(line)['venue'] for line in body]
    out, done, removed = [], set(), {}
    for line, venue in zip(body, venues):
        if venue in blocks:
            removed[venue] = removed.get(venue, 0) + 1
            if venue not in done:
                out += [json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in blocks[venue]]
                done.add(venue)
            continue
        out.append(line)
    for venue, rows in blocks.items():
        if venue not in done:
            out += [json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows]
    with path.open('w', encoding='utf-8', newline='\n') as f:
        f.write('[\n' + ',\n'.join(out) + '\n]\n')
    return removed


def replace_papers(path, blocks):
    """Stream the LFS annual papers.json (indent=2) and swap each source's records."""
    encoded = {v: ',\n'.join('\n'.join('  ' + line for line in json.dumps(r, ensure_ascii=False, indent=2).splitlines())
                             for r in rows) for v, rows in blocks.items()}
    temporary = path.with_name(path.name + '.refresh')
    removed, done, written = {}, set(), 0
    with path.open('r', encoding='utf-8', newline='\n') as src, \
            temporary.open('w', encoding='utf-8', newline='\n') as dst:
        def emit(text):
            nonlocal written
            if not text:
                return
            dst.write((',\n' if written else '') + text)
            written += 1

        assert src.readline() == '[\n'
        dst.write('[\n')
        record = []
        for line in src:
            if line in (']\n', ']'):
                break
            record.append(line.rstrip('\n'))
            if line.startswith('  }'):
                text = '\n'.join(record).rstrip(',')
                record = []
                venue = json.loads(text)['venue']
                if venue in blocks:
                    removed[venue] = removed.get(venue, 0) + 1
                    if venue not in done:
                        emit(encoded[venue])
                        done.add(venue)
                    continue
                emit(text)
        assert not record
        for venue in blocks:
            if venue not in done:
                emit(encoded[venue])
        dst.write('\n]\n')
    temporary.replace(path)
    return removed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--year', type=int, required=True)
    ap.add_argument('--crawl', default='')
    ap.add_argument('--merge', default='')
    ap.add_argument('--sync', default='')
    ap.add_argument('--tag', required=True, help='date tag for the snapshot note, e.g. 20261215')
    args = ap.parse_args()
    crawl = [v for v in args.crawl.split(',') if v]
    sync = [v for v in args.sync.split(',') if v]
    merge = [v for v in args.merge.split(',') if v]
    year = args.year
    annual = ROOT / 'metadata' / str(year)
    snapshot_path = annual / 'snapshot.json'
    snapshot = read_json(snapshot_path)

    import academic
    papers, candidates, methods, before = {}, {}, {}, {}
    for venue in crawl + merge:
        source_dir = ROOT / 'metadata' / venue / str(year)
        old_candidates = read_json(source_dir / 'ai4s.json') if (source_dir / 'ai4s.json').exists() else []
        with tempfile.TemporaryDirectory() as tmp:
            records = academic.crawl_metadata_venue(venue, year, None, Path(tmp))
            new_papers = read_json(Path(tmp) / venue / str(year) / 'papers.json')
            new_candidates = read_json(Path(tmp) / venue / str(year) / 'ai4s.json')
        assert len(new_papers) == len(records), venue
        if venue in merge:
            old_papers = read_json(source_dir / 'papers.json')
            known = {r['id'] for r in old_papers}
            added = [r for r in new_papers if r['id'] not in known]
            known_candidates = {r['id'] for r in old_candidates}
            annual_rows = [json.loads(line.rstrip(',')) for line in
                           (annual / 'ai4s.json').read_text(encoding='utf-8').split('\n')[1:-2]]
            annual_old = [r for r in annual_rows if r['venue'] == venue]
            new_added = [r for r in new_candidates if r['id'] not in known_candidates
                         and r['id'] not in {x['id'] for x in annual_old}]
            new_papers = old_papers + added
            new_candidates = old_candidates + new_added
            candidates_annual = annual_old + new_added
        write_json(source_dir / 'papers.json', new_papers)
        write_json(source_dir / 'ai4s.json', new_candidates)
        papers[venue] = new_papers
        candidates[venue] = candidates_annual if venue in merge else new_candidates
        sources = sorted({str(r.get('source') or '').split('+')[0] for r in new_papers})
        methods[venue] = {'method': 'merge_recrawl' if venue in merge else 'recrawl', 'upstream': sources,
                          'old_candidate_ids_dropped': sorted({r['id'] for r in old_candidates}
                                                              - {r['id'] for r in new_candidates})}
        print(f'{venue}: crawled {len(new_papers)} papers, {len(new_candidates)} candidates', flush=True)
    for venue in sync:
        papers[venue] = read_json(ROOT / 'metadata' / venue / str(year) / 'papers.json')
        methods[venue] = {'method': 'sync_from_source_file'}

    removed_candidates = replace_candidates(annual / 'ai4s.json', candidates) if candidates else {}
    removed_papers = replace_papers(annual / 'papers.json', papers)

    annual_counts = {}
    for line in (annual / 'ai4s.json').read_text(encoding='utf-8').split('\n')[1:-2]:
        venue = json.loads(line.rstrip(','))['venue']
        annual_counts[venue] = annual_counts.get(venue, 0) + 1
    entries = {e['source']: e for e in snapshot['sources']}
    note = {}
    for venue, rows in papers.items():
        entry = entries.get(venue)
        if entry is None:
            entry = {'source': venue, 'state': 'pending', 'missing_files': [], 'papers': 0,
                     'with_abstract': 0, 'ai4s': 0, 'duplicate_ids': 0}
            snapshot['sources'].append(entry)
            entries[venue] = entry
        before[venue] = {k: entry.get(k) for k in ('state', 'papers', 'with_abstract', 'ai4s')}
        with_abstract = sum(bool(str(r.get('abstract') or '').strip()) for r in rows)
        entry.update(papers=len(rows), with_abstract=with_abstract, missing_files=[],
                     ai4s=annual_counts.get(venue, 0),
                     duplicate_ids=len(rows) - len({r['id'] for r in rows}))
        if venue in crawl or venue in merge:
            entry['state'] = 'completed' if with_abstract == len(rows) else 'abstract_incomplete'
        for key in ('papers', 'with_abstract', 'ai4s'):
            snapshot['totals'][key] += (entry[key] or 0) - (before[venue][key] or 0)
        note[venue] = {**methods[venue], 'before': before[venue],
                       'after': {k: entry.get(k) for k in ('state', 'papers', 'with_abstract', 'ai4s')},
                       'annual_papers_records_replaced': removed_papers.get(venue, 0),
                       'annual_candidates_replaced': removed_candidates.get(venue, 0) if venue in crawl or venue in merge else None}
    snapshot['states'] = {}
    for e in snapshot['sources']:
        snapshot['states'][e['state']] = snapshot['states'].get(e['state'], 0) + 1
    snapshot['annual_files']['papers.json'] = digest(annual / 'papers.json')
    snapshot['annual_files']['ai4s.json'] = digest(annual / 'ai4s.json')
    snapshot[f'roman_sources_{year}_{args.tag}_refresh'] = {
        'base_snapshot_at': snapshot['captured_at'],
        'checked_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'script': 'refresh_annual_sources.py', 'sources': note}
    write_json(snapshot_path, snapshot)
    print(json.dumps({v: [n['before']['papers'], n['after']['papers'], n['after']['ai4s']] for v, n in note.items()}))


if __name__ == '__main__':
    main()
