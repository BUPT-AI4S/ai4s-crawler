"""Apply an individually reasoned, contiguous Nature Communications review batch."""
import json
import re
from pathlib import Path

import review_small_sources_2025 as base

def apply(start, end, include, exclude):
    assert set(include).isdisjoint(exclude)
    assert set(include)|set(exclude)==set(range(start,end))
    rows=json.loads(base.REVIEW.read_text())
    source=[p for p in rows if p['venue']=='ncomms']
    assert len(source)==865
    assert all(p['ai4s_review']['decision']=='unreviewed' and p.get('abstract') for p in source[start:end])
    cache=json.loads(Path('/tmp/wangwanting-ncomms-crossref-2025.json').read_text())
    assert all(p['id'] in cache for p in source[start:end])
    assert all(cache[source[i]['id']]['authors'] for i in include), 'Nonpaper or incomplete publisher record in includes'
    tags={t['label']:t for t in json.loads(base.VOCAB.read_text())['tags']}
    for i in range(start,end):
        p=source[i]; v=p['ai4s_review']
        v['batch_id']=f'wangwanting-2025-ncomms-{start}-{end-1}-20261128'
        if i in include:
            reason,label=include[i]; t=tags[label]
            v.update(decision='include',rationale=reason,verified_metadata=cache[p['id']],
                     tags=[{'axis':t['axis'],'label':label,'label_en':t['label_en'],
                            'evidence_location':'输入摘要','rationale':reason}])
        else: v.update(decision='exclude',rationale=exclude[i])
    feedback=json.loads(base.FEEDBACK.read_text())
    f=next(x for x in feedback if x['source_code']=='ncomms')
    remaining=sum(p['ai4s_review']['decision']=='unreviewed' for p in source)
    if remaining:
        f['issues']=[re.sub(r'\d+ 条 AI4S 候选',f'{remaining} 条 AI4S 候选',x) for x in f['issues']]
        f['next_actions']=[re.sub(r'\d+ 条候选',f'{remaining} 条候选',x) for x in f['next_actions']]
    else:
        f['issues']=[x for x in f['issues'] if '未完成逐篇精筛' not in x]
        f['next_actions']=[x for x in f['next_actions'] if '逐篇审核剩余' not in x]
    f['coverage_note']+=f' 候选 {start}–{end-1} 逐篇精筛；纳入项 DOI、题名和作者与 Crossref 出版登记核对。'
    base.REVIEW.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    base.FEEDBACK.write_text(json.dumps(feedback,ensure_ascii=False,indent=2)+'\n')
    print({'range':(start,end),'included':len(include),'excluded':len(exclude),'remaining':remaining})
