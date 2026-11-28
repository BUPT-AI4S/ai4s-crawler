#!/usr/bin/env python3
"""Validate IOS Press ECAI 2025 volume 413 TOC against 696 source papers."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOC = ROOT / 'reviews/2025/audits/wangwanting-ecai-2025-official-toc.json'
FEEDBACK = ROOT / 'reviews/2025/feedback/Blueblue1101.json'
HEADINGS = {
    'Front Matter', 'Frontiers in AI', 'Journal Track', 'Main Track Papers',
    'Computer Vision', 'Constraints and Satisfiability', 'Fairness, Ethics, and Trust',
    'Game Theory and Economic Paradigms', 'Humans and AI',
    'Knowledge Representation and Reasoning', 'Machine Learning',
    'Multiagent Systems', 'Multidisciplinary Topics', 'Natural Language Processing',
    'Planning and Search', 'Uncertainty in AI', 'Demo Track',
    'Prestigious Applications of Intelligent Systems', 'Author Index',
}


def norm(title):
    return re.sub(r'[^a-z0-9]', '', title.lower())


def main():
    audit = json.loads(TOC.read_text())
    snapshot = json.loads((ROOT / 'metadata/2025/snapshot.json').read_text())
    source = json.loads((ROOT / 'metadata/ecai/2025/papers.json').read_text())
    review = json.loads((ROOT / 'reviews/2025/Blueblue1101.json').read_text())
    feedback = json.loads(FEEDBACK.read_text())
    if set(audit['pages']) != {str(x) for x in range(1, 30)} or sum(audit['pages'].values()) != 715:
        raise RuntimeError('IOS Press 29-page TOC is incomplete')
    if len(source) != 696 or len({(p['venue'], p['year'], p['id'].lower()) for p in source}) != 696:
        raise RuntimeError('ECAI source identity count differs from 696')
    if next(x['papers'] for x in snapshot['sources'] if x['source'] == 'ecai') != 696:
        raise RuntimeError('Annual ECAI snapshot differs from 696')
    local = {norm(x['title']) for x in source}
    official = {norm(x['title']) for x in audit['toc']}
    if len(official) != 715 or official - local != {norm(x) for x in HEADINGS} or local - official:
        raise RuntimeError('ECAI paper title set differs from IOS Press volume 413 TOC')
    if audit['missing_local'] or {x['title'] for x in audit['extra_official']} != HEADINGS:
        raise RuntimeError('Original publisher reconciliation audit differs')
    if any(p['venue'] != 'ecai' or p['year'] != 2025 for p in source):
        raise RuntimeError('Wrong venue/year in ECAI source records')
    remaining = sum(p['ai4s_review']['decision'] in ('unreviewed', 'pending') for p in review if p['venue'] == 'ecai')
    if not any(x['source_code'] == 'ecai' for x in feedback):
        feedback.append({
            'year': 2025, 'source_code': 'ecai', 'snapshot_at': snapshot['captured_at'],
            'official_total': 696,
            'official_scope': 'IOS Press Frontiers in Artificial Intelligence and Applications 413 (ECAI/PAIS 2025) 正式卷目录；排除 19 个前言、分节标题和作者索引',
            'coverage_note': '官网卷目录 29 页共 715 个条目，排除 19 个非论文分节项目后 696 篇；逐源 696 篇与年度快照 696 篇，规范化题名集合逐项完全一致。',
            'evidence_urls': ['https://www.iospress.com/catalog/books/ecai-2025',
                              'https://ebooks.iospress.nl/ISBN/978-1-64368-631-8',
                              'https://ebooks.iospress.nl/Publication/Descendants/75711?page=29'],
            'issues': [f'尚有 {remaining} 条 AI4S 候选未完成逐篇精筛。'] if remaining else [],
            'next_actions': [f'逐篇审核剩余 {remaining} 条候选，补充纳入项的正式元数据。'] if remaining else [],
            'checked_at': '2026-11-28',
        })
    FEEDBACK.write_text(json.dumps(feedback, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'official_toc': 715, 'excluded_nonpaper': 19,
                      'official_papers': 696, 'source_papers': len(source),
                      'candidate_unreviewed': remaining}))


if __name__ == '__main__':
    main()
