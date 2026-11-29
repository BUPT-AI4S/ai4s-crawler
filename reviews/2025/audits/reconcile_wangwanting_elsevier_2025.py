"""Compare official 2025 ScienceDirect volume PII sets with fixed source snapshots."""
import argparse
import json
import re
import subprocess
from datetime import date
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
parser=argparse.ArgumentParser()
parser.add_argument('source')
parser.add_argument('official_json',type=Path)
args=parser.parse_args()
assert re.fullmatch(r'j-[a-f0-9]{10}',args.source)
pages=json.loads(args.official_json.read_text())
assert pages and all('/journal/' in x['url'] and '/vol/' in x['url'] and
                     '2025' in (x['title'] + x.get('issue_date', '')) for x in pages)
official=[pii for x in pages for pii in x['piis']]
assert len(official)==len(set(official)) and all(re.fullmatch(r'S[0-9X]+',x) for x in official)
local=json.loads(subprocess.check_output(['git','show',f'HEAD:metadata/{args.source}/2025/papers.json'],cwd=ROOT))
local_pii={}
for p in local:
    match=re.search(r'/pii/(S[0-9X]+)',p.get('publisher_url') or '')
    assert match, p['id']
    assert match.group(1) not in local_pii
    local_pii[match.group(1)]=p['id']
assert len(local_pii)==len(local)
missing=sorted(set(official)-set(local_pii))
extra=sorted(set(local_pii)-set(official))
snapshot=json.loads((ROOT/'metadata/2025/snapshot.json').read_text())
assert next(x['papers'] for x in snapshot['sources'] if x['source']==args.source)==len(local)
audit={'source_code':args.source,'year':2025,'snapshot_at':snapshot['captured_at'],
       'checked_at':str(date.today()),'official_total':len(official),
       'snapshot_total':len(local),'volume_counts':[{k:x[k] for k in ('title','url','piis')} for x in pages],
       'missing_in_snapshot':missing,'extra_in_snapshot':extra}
dest=ROOT/'reviews/2025/audits'/f'{args.source}-2025-official-issues.json'
dest.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
feedback_path=ROOT/'reviews/2025/feedback/Blueblue1101.json'
feedback=json.loads(feedback_path.read_text())
f=next(x for x in feedback if x['source_code']==args.source)
f['evidence_urls']=sorted(set(f.get('evidence_urls',[])+[x['url'] for x in pages]))
counts='+'.join(str(len(x['piis'])) for x in pages)
f['coverage_note']+=f' 官网 2025 正式卷目录 {counts}={len(official)} 篇；与固定快照 {len(local)} 条按 PII 逐项比对，缺 {len(missing)}、多 {len(extra)}。'
if not missing and not extra:
    f['official_total']=len(official)
    f['official_scope']='ScienceDirect 2025 年正式卷目录的全部文献类型；与固定快照按 PII 同口径逐条核对。'
    f['issues']=[s for s in f['issues'] if '官网同口径年度总量' not in s]
    f['next_actions']=[s for s in f['next_actions'] if '出版社年度目录' not in s]
else:
    f['issues'].append(f'2025 正式卷目录 PII 对账：快照缺 {len(missing)}、额外 {len(extra)}，详见 {dest.name}。')
    f['next_actions'].append('逐项核对正式卷年与在线发表年的差异后处理 PII 缺额。')
f['checked_at']=str(date.today())
feedback_path.write_text(json.dumps(feedback,ensure_ascii=False,indent=2)+'\n')
print({k:audit[k] for k in ('source_code','official_total','snapshot_total','missing_in_snapshot','extra_in_snapshot')})
