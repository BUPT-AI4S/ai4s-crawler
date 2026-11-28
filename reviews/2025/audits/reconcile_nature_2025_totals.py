#!/usr/bin/env python3
"""Reconcile assigned 2025 Nature journal All-year totals against official pages."""

import concurrent.futures
import json
import re
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCES = {
    'ngeo': 'ngeo',
    'natcomputsci': 'natcomputsci',
    'neuro': 'neuro',
    'nathumbehav': 'nathumbehav',
    'nmicrobiol': 'nmicrobiol',
    'nprot': 'nprot',
    'ncomms': 'ncomms',
    'nphys': 'nphys',
    'natecolevol': 'natecolevol',
    'nature-celldisc': 'celldisc',
    'nchembio': 'nchembio',
    'npjscilearn': 'npjscilearn',
}


def official(item):
    code, slug = item
    url = f'https://www.nature.com/{slug}/articles?year=2025'
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(request, timeout=45) as response:
        body = response.read().decode('utf-8')
    match = re.search(r'2025\s*\((\d[\d,]*)\)', body)
    if not match or 'Articles in 2025' not in body:
        raise RuntimeError(f'Official yearly All count absent: {url}')
    return code, {'official_total': int(match.group(1).replace(',', '')),
                  'url': url, 'scope': '2025 online publication year; All article types'}


def main():
    snapshot = json.loads((ROOT / 'metadata/2025/snapshot.json').read_text())
    review_path = ROOT / 'reviews/2025/Blueblue1101.json'
    feedback_path = ROOT / 'reviews/2025/feedback/Blueblue1101.json'
    audit_path = ROOT / 'reviews/2025/audits/wangwanting-nature-2025-official-totals.json'
    review = json.loads(review_path.read_text())
    feedback = json.loads(feedback_path.read_text())
    source_snapshots = {x['source']: x for x in snapshot['sources']}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        totals = dict(pool.map(official, SOURCES.items()))
    audit = []
    known = {x['source_code']: x for x in feedback}
    for code, proof in totals.items():
        rows = json.loads((ROOT / 'metadata' / code / '2025/papers.json').read_text())
        keys = {(p['venue'], p['year'], p['id'].lower()) for p in rows}
        expected = source_snapshots[code]['papers']
        if len(rows) != len(keys) or len(rows) != expected or expected != proof['official_total']:
            raise RuntimeError(f'{code}: official, source, and annual snapshot counts disagree')
        if any(p['venue'] != code or p['year'] != 2025 for p in rows):
            raise RuntimeError(f'{code}: source file contains wrong venue/year')
        selected = [p for p in review if p['venue'] == code]
        pending = sum(p['ai4s_review']['decision'] in ('unreviewed', 'pending') for p in selected)
        row = known.get(code)
        if row is None:
            row = {'year': 2025, 'source_code': code, 'snapshot_at': snapshot['captured_at'],
                   'official_total': None, 'official_scope': None,
                   'coverage_note': '', 'evidence_urls': [], 'issues': [],
                   'next_actions': [], 'checked_at': str(date.today())}
            feedback.append(row)
        if row['snapshot_at'] != snapshot['captured_at']:
            raise RuntimeError(f'{code}: feedback snapshot mismatch')
        row['official_total'] = expected
        row['official_scope'] = 'Nature.com 2025 年在线发表年份 All 类型目录（含研究、综述、评论、新闻及勘误等全部文献类型）'
        row['evidence_urls'] = list(dict.fromkeys(row.get('evidence_urls', []) + [proof['url']]))
        row['issues'] = [x for x in row.get('issues', []) if '官网同口径年度总量尚未核对' not in x and '官网同口径总数尚未确认' not in x]
        row['next_actions'] = [x for x in row.get('next_actions', []) if '官网全年目录' not in x and '出版社年度目录' not in x]
        note = f'Nature 官网 2025 All 目录 {expected} 篇；逐源书目 {len(keys)} 个唯一 (venue,year,id)，年度快照 {expected} 篇，同口径总数一致；本轮为总数核对。'
        if note not in row['coverage_note']:
            row['coverage_note'] = (row['coverage_note'] + ' ' + note).strip()
        if pending:
            issue = f'尚有 {pending} 条 AI4S 候选未完成逐篇精筛。'
            action = f'逐篇审核剩余 {pending} 条候选，补充纳入项的正式元数据。'
            if issue not in row['issues']:
                row['issues'].append(issue)
            if action not in row['next_actions']:
                row['next_actions'].append(action)
        row['checked_at'] = str(date.today())
        audit.append({'source_code': code, **proof, 'source_unique': len(keys),
                      'snapshot_papers': expected, 'candidate_unreviewed': pending})
    audit_path.write_text(json.dumps({'checked_at': str(date.today()), 'method': 'Nature.com year=2025 All filter and unique source identity count', 'sources': audit}, ensure_ascii=False, indent=2) + '\n')
    feedback_path.write_text(json.dumps(feedback, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'sources': len(audit), 'matched': sum(x['official_total'] == x['snapshot_papers'] == x['source_unique'] for x in audit)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
