"""Reconcile the 2026 Nature Computational Science publisher catalogue.

Input /tmp/natcomputsci-official-2026.json is produced by the Nature monthly
article sitemaps and the seven publisher article pages (with Crossref metadata).
This script checks the DOI sets before changing the source and annual files.
"""

import copy
import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
INPUT = Path('/tmp/natcomputsci-official-2026.json')
SOURCE = ROOT / 'metadata/natcomputsci/2026/papers.json'
CANDIDATES = ROOT / 'metadata/natcomputsci/2026/ai4s.json'
ANNUAL = ROOT / 'metadata/2026/papers.json'
ANNUAL_CANDIDATES = ROOT / 'metadata/2026/ai4s.json'
REVIEWS = ROOT / 'reviews/2026/Blueblue1101.json'
FEEDBACK = ROOT / 'reviews/2026/feedback/Blueblue1101.json'
SNAPSHOT = ROOT / 'metadata/2026/snapshot.json'
AUDIT = ROOT / 'reviews/2026/audits/natcomputsci-2026-official-reconciliation.json'
INCLUDE = '10.1038/s43588-026-01058-x'
RATIONALES = {
    '10.1038/s43588-026-01041-6': '官网正式类型为 Perspective，讨论聚合物降解的物理建模和 AI 潜力，属观点与展望，未报告原创研究或有系统证据的实质综述。',
    INCLUDE: '提出 MOFGen 科学智能体，结合大语言模型、晶体结构扩散生成、量子计算筛选与合成可行性判断，且通过高通量实验成功合成四种金属有机框架，属于 AI 驱动材料发现。',
    '10.1038/s43588-026-01082-x': '官网正式类型为 Comment，讨论生成分子设计中的实验验证理念，未交付原创研究或实质综述。',
    '10.1038/s43588-026-01084-9': '官网正式类型为 Comment，讨论非洲 AI 基础设施治理，非 AI 用于科学研究的论文。',
    '10.1038/s43588-026-01099-2': '官网正式类型为 Research Highlight，属于对他人蛋白质设计工作的短评，无独立研究摘要。',
    '10.1038/s43588-026-01103-9': '官网正式类型为 Research Highlight，属于对他人数学发现工作的短评，无独立研究摘要。',
    '10.1038/s43588-026-01109-3': '官网正式类型为 Research Briefing，介绍 Hi-TPH 已发表研究，非独立的原创研究或系统综述；相应 Resource 10.1038/s43588-026-01073-y 已单独审核。',
}

def read(path):
    return json.loads(path.read_text())

def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return {'sha256': h.hexdigest(), 'bytes': path.stat().st_size}

def append_json_array(path, values, compact=False):
    """Append objects while streaming the 827 MB LFS JSON file."""
    with path.open('rb') as f:
        f.seek(-3, os.SEEK_END)
        assert f.read() == b'\n]\n', path
    temporary = path.with_name(path.name + '.reconciled')
    with path.open('rb') as src, temporary.open('wb') as dst:
        remaining = path.stat().st_size - 3
        while remaining:
            chunk = src.read(min(8 * 1024 * 1024, remaining))
            assert chunk
            dst.write(chunk)
            remaining -= len(chunk)
        for obj in values:
            encoded = json.dumps(obj, ensure_ascii=False, separators=(',', ':') if compact else None, indent=None if compact else 2)
            if compact:
                dst.write(b',\n' + encoded.encode())
            else:
                # Previous annual records use two-space indentation at top level.
                dst.write(b',\n' + '\n'.join('  ' + line for line in encoded.splitlines()).encode())
        dst.write(b'\n]\n')
    os.replace(temporary, path)

official = read(INPUT)
source = read(SOURCE)
candidates = read(CANDIDATES)
reviews = read(REVIEWS)
feedback = read(FEEDBACK)
snapshot = read(SNAPSHOT)
existing = {p['doi'].lower() for p in source}
official_dois = set(official['official_dois'])
missing = official_dois - existing
assert len(existing) == len(source) == 142
assert len(official_dois) == official['official_unique_doi_count'] == 149
assert not existing - official_dois
assert missing == set(RATIONALES)
assert {a['doi'] for a in official['new_articles']} == missing
assert len(candidates) == 60
assert not any(x['id'] in missing for x in reviews)
assert snapshot['captured_at'] == '2026-11-08T21:38:12.854071+08:00'
entry = next(x for x in snapshot['sources'] if x['source'] == 'natcomputsci')
assert entry['papers'] == 142

template = {k: None for k in source[0]}
new = []
for a in official['new_articles']:
    row = copy.deepcopy(template)
    doi = a['doi']
    row.update(id=doi, venue='natcomputsci', year=2026, title=a['title'],
               authors=a['authors'], author_ids=[x.replace('http:', 'https:') for x in a['orcid']],
               abstract=a['abstract'] or None, keywords=a['keywords'], doi=doi,
               pages=a['pages'], url=a['url'], pdf_url=a['url'] + '.pdf',
               published=a['published'], source='crossref.org+nature.com' if a['crossref_url'] else 'nature.com',
               venue_type='journal', journal_title='Nature Computational Science',
               issn='2662-8457', article_type=a['article_type'], screening_status='ready')
    new.append(row)
    verified = {'title': a['title'], 'doi': doi, 'authors': a['authors'],
                'year': 2026, 'article_type': a['article_type'], 'url': a['url'],
                'pdf_url': a['url'] + '.pdf', 'abstract': a['abstract'] or None,
                'checked_at': official['checked_at'][:10],
                'evidence_urls': [a['url']] + ([a['crossref_url']] if a['crossref_url'] else [])}
    tags = []
    if doi == INCLUDE:
        for axis, label, label_en in (
            ('task', '金属有机框架设计', 'Metal-organic framework design'),
            ('contribution', '科学智能体', 'Scientific agent'),
            ('method', '扩散模型', 'Diffusion model')):
            tags.append({'axis': axis, 'label': label, 'label_en': label_en,
                         'evidence_location': a['url'] + ' 正式摘要',
                         'rationale': RATIONALES[doi]})
        candidate = copy.deepcopy(row)
        candidate.update(ai4s_hits=[], ai4s_reason='official_catalog_gap_review',
                         ai4s_vocabulary_hits=[], ai4s_tags=[], ai4s_keywords=[])
        candidates.append(candidate)
    reviewed = copy.deepcopy(row)
    reviewed['ai4s_review'] = {
        'schema_version': 2, 'batch_id': 'wangwanting-natcomputsci-2026-official-20261129',
        'owner': '王婉婷', 'snapshot_at': snapshot['captured_at'],
        'decision': 'include' if doi == INCLUDE else 'exclude',
        'rationale': RATIONALES[doi], 'verified_metadata': verified, 'tags': tags}
    reviews.append(reviewed)

write(SOURCE, source + new)
write(CANDIDATES, candidates)
write(REVIEWS, reviews)
append_json_array(ANNUAL, new)
append_json_array(ANNUAL_CANDIDATES, [candidate], compact=True)

entry.update(papers=149, with_abstract=entry['with_abstract'] + sum(bool(x['abstract']) for x in new),
             ai4s=61, duplicate_ids=0)
snapshot['totals']['papers'] += 7
snapshot['totals']['with_abstract'] += sum(bool(x['abstract']) for x in new)
snapshot['totals']['ai4s'] += 1
snapshot['annual_files']['papers.json'] = sha(ANNUAL)
snapshot['annual_files']['ai4s.json'] = sha(ANNUAL_CANDIDATES)
snapshot['wangwanting_natcomputsci_2026_refresh'] = {
    'base_snapshot_at': snapshot['captured_at'], 'checked_at': official['checked_at'],
    'source_before': 142, 'source_after': 149, 'new_candidates': 1,
    'publisher_sitemap_unique_dois': 149, 'audit_file': str(AUDIT.relative_to(ROOT))}
write(SNAPSHOT, snapshot)

item = next(x for x in feedback if x['source_code'] == 'natcomputsci')
item.update(snapshot_at=snapshot['captured_at'], snapshot_papers=149,
            official_total=149,
            official_scope='Nature Computational Science 官网2026在线发表的全部文章类型；2026年1月至11月逐月 sitemap 唯一 DOI，含 Research Briefing、Comment、Research Highlight 等，截至 ' + official['checked_at'][:10] + '。',
            candidate_total=61, candidate_missing_abstract=0,
            review_counts={'include': 57, 'exclude': 14},
            coverage_note='官网 All 目录显示149条；逐月官方 sitemap 共149个唯一 DOI，与年度及逐源全量149条逐 DOI 一致。原有142条均在官网，补齐7条（其中1篇原创 AI4S 研究纳入候选和精筛，6篇按类型与内容排除）。此前142条分页计数含重复及遗漏 Research Briefing 的问题，现通过全部类型月度 sitemap 逐 DOI 核销。年度全量、候选和审核同步。',
            issues=[], next_actions=[], checked_at=official['checked_at'][:10])
item['evidence_urls'] = list(dict.fromkeys(item.get('evidence_urls', []) +
    [official['official_directory']] + [m['url'] for m in official['monthly_sitemaps']] +
    [a['url'] for a in official['new_articles']]))
write(FEEDBACK, feedback)

audit = {k:v for k,v in official.items() if k != 'official_dois'}
audit.update(base_main_commit='b118341d', previous_source_count=142,
             publisher_unique_dois=149, publisher_dois=official['official_dois'],
             local_only_before=[], newly_added_dois=sorted(missing),
             final_source_count=149, final_annual_count_for_source=149,
             candidate_before=60, candidate_after=61,
             review_decisions={a['doi']: {'decision': 'include' if a['doi'] == INCLUDE else 'exclude',
                'rationale': RATIONALES[a['doi']]} for a in official['new_articles']},
             annual_papers_sha256=snapshot['annual_files']['papers.json']['sha256'],
             annual_ai4s_sha256=snapshot['annual_files']['ai4s.json']['sha256'])
write(AUDIT, audit)
print('Reconciled 142 -> 149 official DOIs; 1 include, 6 exclude; 61 candidates')
