"""Append the 116 CVF-audited CVPR papers to the 2025 LFS annual bibliography.

Run only after fetching the complete annual LFS object. Other sources stay as is.
"""

import copy
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCE = 'cvpr'
OLD = 2755
OFFICIAL = 2871


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(block)
    return {'sha256': sha.hexdigest(), 'bytes': path.stat().st_size}


def key(p):
    return p['venue'], p['year'], p['id'].lower()


def main():
    annual_path = Path(os.environ.get('ANNUAL_LFS_INPUT', ROOT / 'metadata/2025/papers.json'))
    annual_output = Path(os.environ.get('ANNUAL_LFS_OUTPUT', annual_path))
    snapshot_path = ROOT / 'metadata/2025/snapshot.json'
    feedback_path = ROOT / 'reviews/2025/feedback/Blueblue1101.json'
    source = read(ROOT / 'metadata/cvpr/2025/papers.json')
    audit = read(ROOT / 'reviews/2025/audits/wangwanting-cvpr-2025-official-diff.json')
    annual = read(annual_path)
    snapshot = read(snapshot_path)
    feedback = read(feedback_path)
    if len(annual) < 300000 or len(source) != OFFICIAL or snapshot['year'] != 2025:
        raise RuntimeError('2025 complete LFS bibliography or CVPR source count not available')
    if audit['official_count'] != OFFICIAL or audit['local_count'] != OLD or audit['missing_count'] != OFFICIAL - OLD or audit['extra_count'] or audit['unresolved']:
        raise RuntimeError('Official CVF discrepancy audit has changed')
    source_keys = {key(p) for p in source}
    if len(source_keys) != OFFICIAL or any(k[0] != SOURCE or k[1] != 2025 for k in source_keys):
        raise RuntimeError('CVPR source has duplicate or wrong-year records')
    annual_keys = {key(p) for p in annual if p.get('venue') == SOURCE and p.get('year') == 2025}
    if len(annual_keys) not in (OLD, OFFICIAL) or not annual_keys.issubset(source_keys):
        raise RuntimeError('Annual CVPR records conflict with audited source')
    entries = [x for x in snapshot['sources'] if x['source'] == SOURCE]
    rows = [x for x in feedback if x['source_code'] == SOURCE]
    if len(entries) != 1 or len(rows) != 1 or entries[0]['papers'] != len(annual_keys):
        raise RuntimeError('Snapshot or owner feedback does not match annual CVPR keys')
    missing = source_keys - annual_keys
    audited_missing = {(SOURCE, 2025, x['id'].lower()) for x in audit['official_missing_in_snapshot']}
    if missing not in (audited_missing, set()):
        raise RuntimeError('Missing papers differ from original official CVF audit')
    for p in source:
        if key(p) in missing:
            annual.append(copy.deepcopy(p))
    if missing:
        write(annual_output, annual)
    elif annual_output != annual_path:
        raise RuntimeError('Output file must not replace complete annual data on idempotent rerun')
    entry = entries[0]
    old_with = entry['with_abstract']
    entry['papers'] = OFFICIAL
    entry['with_abstract'] = sum(bool(x.get('abstract')) for x in source)
    snapshot['totals']['papers'] += len(missing)
    snapshot['totals']['with_abstract'] += entry['with_abstract'] - old_with
    snapshot['annual_files']['papers.json'] = digest(annual_output)
    snapshot['wangwanting_cvpr_2025_annual_reconciliation'] = {
        'checked_at': '2026-11-28', 'source': SOURCE, 'official_count': OFFICIAL,
        'annual_added': len(missing), 'official_directory': audit['directory'],
    }
    row = rows[0]
    row['snapshot_papers'] = OFFICIAL
    row['issues'] = [x for x in row.get('issues', []) if '年度快照仍为 2755' not in x]
    row['next_actions'] = [x for x in row.get('next_actions', []) if '年度 LFS 全量' not in x]
    row['coverage_note'] = row['coverage_note'].replace('年度 LFS 全量与快照尚需重建，不能将 116 篇差额视为已核销。', '年度 LFS 全量与快照已按官网 ID 对账，116 篇差额已核销。')
    write(snapshot_path, snapshot)
    write(feedback_path, feedback)
    print(json.dumps({'annual_added': len(missing), 'cvpr_total': OFFICIAL}))


if __name__ == '__main__':
    main()
