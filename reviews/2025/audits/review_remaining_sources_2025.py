"""Apply explicit decisions to the remaining assigned 2025 journal candidates."""
import concurrent.futures
import json
from datetime import date

import review_small_sources_2025 as base


def apply(source, decisions, abstract_evidence=None):
    rows=json.loads(base.REVIEW.read_text()); feedback=json.loads(base.FEEDBACK.read_text())
    source_rows=[p for p in rows if p['venue']==source]
    assert len(decisions)==len(source_rows), (source,len(decisions),len(source_rows))
    assert all(x and x[0] in ('I','E','P') for x in decisions)
    selected=[(p,decisions[i]) for i,p in enumerate(source_rows) if p['ai4s_review']['decision']=='unreviewed' and decisions[i][0]!='P']
    assert selected
    assert all(p.get('abstract') for p,d in selected if d[0]=='I'), 'An included candidate needs an original abstract'
    tags={x['label']:x for x in json.loads(base.VOCAB.read_text())['tags']}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        verified=dict(pool.map(base.verify,[p for p,d in selected if d[0]=='I']))
    for p,d in selected:
        v=p['ai4s_review']; reason=d[1]
        v.update(decision='include' if d[0]=='I' else 'exclude',rationale=reason,
                 batch_id='wangwanting-2025-journals-20261128')
        if d[0]=='I':
            label=d[2]; t=tags[label];v['verified_metadata']=verified[p['id']]
            v['tags']=[{'axis':t['axis'],'label':label,'label_en':t['label_en'],
                         'evidence_location':'输入摘要','rationale':reason}]
    f=next((x for x in feedback if x['source_code']==source),None)
    if f is None:
        snapshot=json.loads((base.ROOT/'metadata/2025/snapshot.json').read_text())
        count=next(x['papers'] for x in snapshot['sources'] if x['source']==source)
        remaining=[p for p in source_rows if p['ai4s_review']['decision']=='unreviewed']
        f={'year':2025,'source_code':source,'snapshot_at':base.SNAPSHOT,
           'official_total':None,'official_scope':None,
           'coverage_note':f'{count} 篇全量快照；已审核 {len(source_rows)-len(remaining)}/{len(source_rows)} 条候选，纳入论文 DOI、题名和作者经 Crossref 出版登记核验。',
           'evidence_urls':abstract_evidence or [],'issues':['官网同口径年度总量尚未核对。'],
           'next_actions':['按出版社年度目录与固定快照逐项核对全量，处理差异。'],
           'checked_at':str(date.today())}
        if remaining:
            f['issues'].append(f'{len(remaining)} 条 AI4S 候选缺少可核实的原摘要，未完成逐篇精筛。')
            f['next_actions'].append(f'逐篇补充 {len(remaining)} 条候选的出版社摘要后审核。')
        feedback.append(f)
    elif not any(p['ai4s_review']['decision']=='unreviewed' for p in source_rows):
        f['issues']=[x for x in f['issues'] if '未完成逐篇精筛' not in x]
        f['next_actions']=[x for x in f['next_actions'] if '逐篇审核剩余' not in x]
        f['coverage_note']+=' 全部候选逐篇精筛，纳入论文正式元数据经 Crossref 核验。'
    base.REVIEW.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    base.FEEDBACK.write_text(json.dumps(feedback,ensure_ascii=False,indent=2)+'\n')
    print({'source':source,'reviewed':len(selected),'included':len(verified),'remaining':sum(p['ai4s_review']['decision']=='unreviewed' for p in source_rows)})
