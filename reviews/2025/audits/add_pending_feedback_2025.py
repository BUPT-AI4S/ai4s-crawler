"""Make remaining 2025 source follow-ups explicit without claiming verification."""
import json
from datetime import date
import review_small_sources_2025 as base

def main():
    feedback=json.loads(base.FEEDBACK.read_text()); candidates=json.loads(base.REVIEW.read_text())
    snapshot=json.loads((base.ROOT/'metadata/2025/snapshot.json').read_text())
    bysource={x['source']:x['papers'] for x in snapshot['sources']}
    known={x['source_code'] for x in feedback}
    for source in ('j-66226e45c5','j-b906b6f81f'):
        assert source not in known
        pending=[p for p in candidates if p['venue']==source and p['ai4s_review']['decision']=='unreviewed']
        assert all(not p.get('abstract') for p in pending)
        issues=['官网同口径年度总量尚未核对。']
        actions=['按出版社 2025 全年目录与固定快照逐项对账。']
        if pending:
            issues.append(f'{len(pending)} 条 AI4S 候选缺少原摘要，未完成逐篇精筛。')
            actions.append(f'从出版社页面补齐 {len(pending)} 条候选原摘要，并逐篇审核。')
        feedback.append({'year':2025,'source_code':source,'snapshot_at':base.SNAPSHOT,
                         'official_total':None,'official_scope':None,
                         'coverage_note':f'固定快照 {bysource[source]} 篇；官网目录与出版社原摘要尚未核实。',
                         'evidence_urls':[],'issues':issues,'next_actions':actions,
                         'checked_at':str(date.today())})
    base.FEEDBACK.write_text(json.dumps(feedback,ensure_ascii=False,indent=2)+'\n')
    print({'added':2,'pending':5})

if __name__=='__main__':main()
