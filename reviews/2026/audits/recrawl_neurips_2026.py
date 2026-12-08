"""Recrawl NeurIPS 2026 from the official virtual-site data and update the 2026 files.

Run from the repository root:  python reviews/2026/audits/recrawl_neurips_2026.py

OpenReview's anonymous API now answers with a challenge, which openreview_api raises as
RuntimeError rather than OpenReviewBlocked, so academic.py never reaches its own
public-page fallback. This script makes the OpenReview step report "blocked" and lets the
crawler's normal path run (virtual_meta.crawl_virtual, annotate_ccf_record, select_ai4s).
It then replaces the NeurIPS block in the annual files and updates snapshot.json the same
way earlier source refreshes did, keeping captured_at so existing feedback stays valid.
"""
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import academic  # noqa: E402

SOURCE = ROOT / 'metadata/neurips/2026'
ANNUAL = ROOT / 'metadata/2026/papers.json'
ANNUAL_CANDIDATES = ROOT / 'metadata/2026/ai4s.json'
SNAPSHOT = ROOT / 'metadata/2026/snapshot.json'
OFFICIAL = ['https://neurips.cc/static/virtual/data/neurips-2026-orals-posters.json',
            'https://neurips.cc/static/virtual/data/neurips-2026-abstracts.json']


def write_json(path, value):
    with path.open('w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=2))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return {'sha256': h.hexdigest(), 'bytes': path.stat().st_size}


def blocked(*args, **kwargs):
    raise academic.OpenReviewBlocked('OpenReview anonymous API requires a challenge')


def replace_candidates(path, rows):
    """Annual ai4s.json keeps one compact record per line; swap the contiguous NeurIPS lines."""
    lines = path.read_text(encoding='utf-8').split('\n')
    assert lines[0] == '[' and lines[-2] == ']' and lines[-1] == '', path
    body = lines[1:-2]
    flags = [json.loads(line.rstrip(','))['venue'] == 'neurips' for line in body]
    first, last = flags.index(True), len(flags) - 1 - flags[::-1].index(True)
    assert all(flags[first:last + 1]), 'NeurIPS records are not contiguous'
    removed = last - first + 1
    new = [json.dumps(row, ensure_ascii=False, separators=(',', ':')) for row in rows]
    body = body[:first] + new + body[last + 1:]
    body = [line.rstrip(',') for line in body]
    with path.open('w', encoding='utf-8', newline='\n') as f:
        f.write('[\n' + ',\n'.join(body) + '\n]\n')
    return removed


def replace_papers(path, rows):
    """Stream the LFS annual papers.json (indent=2) and swap the contiguous NeurIPS records."""
    encoded = [json.dumps(row, ensure_ascii=False, indent=2) for row in rows]
    block = ',\n'.join('\n'.join('  ' + line for line in text.splitlines()) for text in encoded)
    temporary = path.with_name(path.name + '.recrawl')
    removed, state = 0, 'before'
    with path.open('r', encoding='utf-8', newline='\n') as src, \
            temporary.open('w', encoding='utf-8', newline='\n') as dst:
        record, records_out = [], 0

        def emit(text):
            nonlocal records_out
            dst.write((',\n' if records_out else '') + text)
            records_out += 1

        assert src.readline() == '[\n'
        dst.write('[\n')
        for line in src:
            if line in (']\n', ']'):
                break
            record.append(line.rstrip('\n'))
            if line.startswith('  }'):
                text = '\n'.join(record).rstrip(',')
                record = []
                venue = json.loads(text)['venue']
                if venue == 'neurips':
                    assert state in ('before', 'inside'), 'NeurIPS records are not contiguous'
                    if state == 'before':
                        emit(block)
                        state = 'inside'
                    removed += 1
                    continue
                if state == 'inside':
                    state = 'after'
                emit(text)
        assert not record and state != 'before'
        dst.write('\n]\n')
    temporary.replace(path)
    return removed


def main():
    academic.fetch_openreview_records = blocked
    with tempfile.TemporaryDirectory() as tmp:
        records = academic.crawl_metadata_venue('neurips', 2026, None, Path(tmp))
        papers = json.loads((Path(tmp) / 'neurips/2026/papers.json').read_text(encoding='utf-8'))
        candidates = json.loads((Path(tmp) / 'neurips/2026/ai4s.json').read_text(encoding='utf-8'))
    assert len(papers) == len(records)

    old_papers = json.loads((SOURCE / 'papers.json').read_text(encoding='utf-8-sig'))
    old_candidates = json.loads((SOURCE / 'ai4s.json').read_text(encoding='utf-8-sig'))
    write_json(SOURCE / 'papers.json', papers)
    write_json(SOURCE / 'ai4s.json', candidates)

    removed_candidates = replace_candidates(ANNUAL_CANDIDATES, candidates)
    removed_papers = replace_papers(ANNUAL, papers)
    assert removed_candidates == len(old_candidates), (removed_candidates, len(old_candidates))
    assert removed_papers == len(old_papers), (removed_papers, len(old_papers))

    snapshot = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    entry = next(x for x in snapshot['sources'] if x['source'] == 'neurips')
    with_abstract = sum(bool(str(x.get('abstract') or '').strip()) for x in papers)
    before = dict(entry)
    entry.update(state='completed', missing_files=[], papers=len(papers),
                 with_abstract=with_abstract, ai4s=len(candidates),
                 duplicate_ids=len(papers) - len({x['id'] for x in papers}))
    snapshot['totals']['papers'] += entry['papers'] - before['papers']
    snapshot['totals']['with_abstract'] += entry['with_abstract'] - before['with_abstract']
    snapshot['totals']['ai4s'] += entry['ai4s'] - before['ai4s']
    snapshot['annual_files']['papers.json'] = digest(ANNUAL)
    snapshot['annual_files']['ai4s.json'] = digest(ANNUAL_CANDIDATES)
    old_ids, new_ids = {x['id'] for x in old_candidates}, {x['id'] for x in candidates}
    snapshot['roman_neurips_2026_20261208_recrawl'] = {
        'base_snapshot_at': snapshot['captured_at'],
        'checked_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'method': 'neurips.cc virtual-site orals/posters and abstracts JSON via academic.crawl_virtual; '
                  'OpenReview anonymous API returned ChallengeRequired',
        'official_urls': OFFICIAL,
        'source_before': before['papers'], 'source_after': len(papers),
        'candidates_before': before['ai4s'], 'candidates_after': len(candidates),
        'candidates_kept': len(old_ids & new_ids),
        'candidates_added': len(new_ids - old_ids),
        'candidates_dropped': sorted(old_ids - new_ids),
        'script': 'reviews/2026/audits/recrawl_neurips_2026.py'}
    write_json(SNAPSHOT, snapshot)
    print(f"NeurIPS 2026: papers {before['papers']} -> {len(papers)}, "
          f"candidates {before['ai4s']} -> {len(candidates)} "
          f"(kept {len(old_ids & new_ids)}, added {len(new_ids - old_ids)}, dropped {len(old_ids - new_ids)})")


if __name__ == '__main__':
    main()
