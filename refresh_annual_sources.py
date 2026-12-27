"""Recrawl or resynchronise individual sources inside an already published year.

    python refresh_annual_sources.py --year 2026 --crawl icme,cikm --sync aaai --tag 20261215

--crawl  reruns academic.crawl_metadata_venue for each source into a temporary directory and
         replaces metadata/<source>/<year>/{papers,ai4s}.json and the source's block in both annual
         files (metadata/<year>/papers.json and ai4s.json).
--merge  like --crawl, but keeps the committed records and candidates of the source and only adds
         crawled records whose id is new (used when the existing set was already reviewed).
--sync   keeps the per-source files as they are (they were updated after the annual export) and
         copies their bibliography into the annual papers.json. The annual candidate list is left
         alone, because owners edit it directly during review.
--add    brings sources that the year does not have yet into its snapshot and candidate list, from
         metadata/<source>/<year>/{papers,ai4s}.json collected beforehand.

The annual papers.json of 2018-2023 is not in the repository; without it only the other files change.

The snapshot keeps captured_at, so existing reviews and feedback stay valid. Per-source counts,
totals (by difference) and annual file digests are updated, and a block named
roman_sources_<year>_<tag>_refresh records what changed. Files are written with LF line endings.
Source blocks that do not exist yet are appended at the end of the annual files.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import annual_candidates  # noqa: E402


def write_json(path, value, trailing_newline=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=2) + ('\n' if trailing_newline else ''))


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def committed_json(path, default):
    """The committed version of a per-source file, so an earlier partial run cannot become the base."""
    rel = path.resolve().relative_to(ROOT).as_posix()
    shown = subprocess.run(['git', 'show', f'HEAD:{rel}'], cwd=ROOT, capture_output=True)
    return json.loads(shown.stdout.decode('utf-8-sig')) if shown.returncode == 0 else default


def committed_candidates(annual, venue):
    """A source's committed annual candidates, from its shard or from the single year file."""
    shard = committed_json(annual / annual_candidates.SHARDS / f'{venue}.json', None)
    if shard is not None:
        return shard
    return [r for r in committed_json(annual / annual_candidates.SINGLE, []) if r.get('venue') == venue]


def committed_snapshot_newline(path):
    rel = path.resolve().relative_to(ROOT).as_posix()
    shown = subprocess.run(['git', 'show', f'HEAD:{rel}'], cwd=ROOT, capture_output=True)
    return shown.returncode == 0 and shown.stdout.endswith(b'\n')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return {'sha256': h.hexdigest(), 'bytes': path.stat().st_size}


def load_candidates(path):
    """Annual ai4s.json: 2026 keeps one compact record per line (LF); 2025 is indent=2 with CRLF.
    Returns the rows and a writer that reproduces the original layout exactly."""
    raw = path.read_bytes().decode('utf-8')
    rows = json.loads(raw)
    newline = '\r\n' if '\r\n' in raw[:200] else '\n'
    compact = raw.split(newline, 2)[1].startswith('{')

    def render(items):
        if compact:
            body = (',' + newline).join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in items)
            return '[' + newline + body + newline + ']' + newline
        return json.dumps(items, ensure_ascii=False, indent=2).replace('\n', newline) + newline

    assert render(rows) == raw, f'{path}: unrecognised layout, refusing to rewrite'
    return rows, lambda items: path.write_bytes(render(items).encode('utf-8'))


def replace_candidates(path, blocks):
    """Swap each source's candidate block in place; new sources go to the end.
    In a year split into per-source files only those sources' files are rewritten."""
    if annual_candidates.is_split(path.parent):
        removed = {venue: len(json.loads(annual_candidates.shard_path(path.parent, venue).read_text(encoding='utf-8')))
                   for venue in blocks if annual_candidates.shard_path(path.parent, venue).exists()}
        annual_candidates.write_shards(path.parent, blocks)
        return removed
    rows, save = load_candidates(path)
    out, done, removed = [], set(), {}
    for row in rows:
        venue = row['venue']
        if venue in blocks:
            removed[venue] = removed.get(venue, 0) + 1
            if venue not in done:
                out += blocks[venue]
                done.add(venue)
            continue
        out.append(row)
    out += [r for venue, items in blocks.items() if venue not in done for r in items]
    save(out)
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
    ap.add_argument('--add', default='', help='new sources whose files are already in metadata/<source>/<year>')
    ap.add_argument('--tag', required=True, help='date tag for the snapshot note, e.g. 20261215')
    args = ap.parse_args()
    crawl = [v for v in args.crawl.split(',') if v]
    sync = [v for v in args.sync.split(',') if v]
    merge = [v for v in args.merge.split(',') if v]
    add = [v for v in args.add.split(',') if v]
    year = args.year
    annual = ROOT / 'metadata' / str(year)
    snapshot_path = annual / 'snapshot.json'
    snapshot = read_json(snapshot_path)

    present = {entry['source'] for entry in snapshot['sources']}
    if set(add) & present:
        ap.error(f'already in {year}, use --crawl or --merge: {", ".join(sorted(set(add) & present))}')

    import academic
    papers, candidates, methods, before = {}, {}, {}, {}
    for venue in crawl + merge:
        source_dir = ROOT / 'metadata' / venue / str(year)
        old_candidates = committed_json(source_dir / 'ai4s.json', [])
        with tempfile.TemporaryDirectory() as tmp:
            # 用现有来源文件打底：采集器把它当断点缓存，已补到的摘要（及其来源）会被沿用。
            if (source_dir / 'papers.json').exists():
                seed = Path(tmp) / academic._folder_name(venue) / str(year)
                seed.mkdir(parents=True)
                (seed / 'papers.json').write_bytes((source_dir / 'papers.json').read_bytes())
            records = academic.crawl_metadata_venue(venue, year, None, Path(tmp))
            # 直接用返回的记录（与 papers.json 相同），不回读临时文件。
            new_papers = json.loads(json.dumps(records, ensure_ascii=False))
            from ai4s_filter import select_ai4s
            new_candidates = json.loads(json.dumps(select_ai4s(new_papers), ensure_ascii=False))
        assert len(new_papers) == len(records), venue
        if venue in merge:
            old_papers = committed_json(source_dir / 'papers.json', [])
            known = {r['id'] for r in old_papers}
            added = [r for r in new_papers if r['id'] not in known]
            known_candidates = {r['id'] for r in old_candidates}
            annual_rows = committed_candidates(annual, venue)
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

    for venue in add:
        source_dir = ROOT / 'metadata' / venue / str(year)
        papers[venue], candidates[venue] = (read_json(source_dir / name) for name in ('papers.json', 'ai4s.json'))
        methods[venue] = {'method': 'add_source'}

    removed_candidates = replace_candidates(annual / 'ai4s.json', candidates) if candidates else {}
    annual_papers = annual / 'papers.json'
    has_annual = annual_papers.exists() and annual_papers.stat().st_size > 1000  # smaller: an LFS pointer
    removed_papers = replace_papers(annual_papers, papers) if has_annual else {}

    annual_counts = {}
    for row in annual_candidates.load(annual):
        venue = row['venue']
        annual_counts[venue] = annual_counts.get(venue, 0) + 1
    entries = {e['source']: e for e in snapshot['sources']}
    note_key = f'roman_sources_{year}_{args.tag}_refresh'
    previous_note = (snapshot.get(note_key) or {}).get('sources', {})
    note = dict(previous_note)
    for venue, rows in papers.items():
        entry = entries.get(venue)
        if entry is None:
            entry = {'source': venue, 'state': 'pending', 'missing_files': [], 'papers': 0,
                     'with_abstract': 0, 'ai4s': 0, 'duplicate_ids': 0}
            snapshot['sources'].append(entry)
            entries[venue] = entry
        current = {k: entry.get(k) for k in ('state', 'papers', 'with_abstract', 'ai4s')}
        # 同一标签重跑时，保留第一次运行前的数字作为“补采前”。
        before[venue] = previous_note.get(venue, {}).get('before', current)
        with_abstract = sum(bool(str(r.get('abstract') or '').strip()) for r in rows)
        entry.update(papers=len(rows), with_abstract=with_abstract, missing_files=[],
                     ai4s=annual_counts.get(venue, 0),
                     duplicate_ids=len(rows) - len({r['id'] for r in rows}))
        if venue in crawl or venue in merge or venue in add:
            entry['state'] = 'completed' if with_abstract == len(rows) else 'abstract_incomplete'
        for key in ('papers', 'with_abstract', 'ai4s'):
            snapshot['totals'][key] += (entry[key] or 0) - (current[key] or 0)
        note[venue] = {**methods[venue], 'before': before[venue],
                       'after': {k: entry.get(k) for k in ('state', 'papers', 'with_abstract', 'ai4s')},
                       'annual_papers_records_replaced': removed_papers.get(venue, 0),
                       'annual_candidates_replaced': removed_candidates.get(venue, 0) if venue in crawl or venue in merge else None}
    snapshot['states'] = {}
    for e in snapshot['sources']:
        snapshot['states'][e['state']] = snapshot['states'].get(e['state'], 0) + 1
    if has_annual:
        snapshot['annual_files']['papers.json'] = digest(annual_papers)
    else:
        snapshot['annual_files'].pop('papers.json', None)  # it no longer matches this snapshot
    if annual_candidates.is_split(annual):
        snapshot['annual_files'].pop('ai4s.json', None)
        snapshot['annual_files']['ai4s/'] = annual_candidates.digest(annual)
    else:
        snapshot['annual_files']['ai4s.json'] = digest(annual / 'ai4s.json')
    snapshot[note_key] = {
        'base_snapshot_at': snapshot['captured_at'],
        'checked_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'script': 'refresh_annual_sources.py', 'sources': note}
    write_json(snapshot_path, snapshot, trailing_newline=committed_snapshot_newline(snapshot_path))
    print(json.dumps({v: [n['before']['papers'], n['after']['papers'], n['after']['ai4s']] for v, n in note.items()}))


if __name__ == '__main__':
    main()
