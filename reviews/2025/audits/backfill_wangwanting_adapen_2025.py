"""Backfill the one excluded candidate with a publisher abstract; document three abstractless types."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DOI = '10.1016/j.adapen.2025.100243'
URL = 'https://www.sciencedirect.com/science/article/abs/pii/S266679242500037X'
ABSTRACT = """The rapid growth of artificial intelligence (AI) infrastructure deployment presents significant challenges for global energy systems and climate goals. While previous reviews address the sustainability of traditional data centers, Green AI approaches centered on model-level improvements or the application of AI in advancing sustainability across sectors, the energy and climate consequences of deploying AI infrastructure itself remain underexplored in prior literature. This paper reviews existing analyses on AI infrastructure’s energy and climate implications and proposes quantitative scenario-based frameworks, highlighting key research challenges at the intersection of AI-driven energy demand, region-specific clean energy strategies and their economic competitiveness, strategic levers in energy sourcing decisions, and policy dynamics. Additionally, this work identifies future research directions for aligning AI infrastructure growth with clean energy transitions through targeted mitigation opportunities across spatial and temporal horizons. First, the ambitious investment pathways for AI infrastructure development in the US underscore the need for spatially resolved scenario frameworks that reflect regional differences in deployment patterns and clean energy integration, along with the associated cost trajectories, to guide federal and state regulators. Second, the global expansion of AI infrastructure emphasizes the need for comprehensive frameworks that assess country-specific electricity demand shares, renewable transition pathways, and the influence of geopolitical restrictions, offering actionable insights for climate-conscious strategies. Finally, to prevent reinforcing fossil fuel dependency, particularly under disruptive growth scenarios, energy pathways incorporating nuclear power, renewables, energy storage, and varying grid reliance are explored as part of broader clean energy transitions, especially in regions facing energy security challenges."""

for rel in ['metadata/2025/ai4s.json','reviews/2025/Blueblue1101.json']:
    path=ROOT/rel
    rows=json.loads(path.read_text())
    matches=[p for p in rows if (p.get('doi') or p['id'])==DOI]
    assert len(matches)==1 and not matches[0].get('abstract')
    matches[0]['abstract']=ABSTRACT
    if matches[0].get('screening_status')=='needs_abstract':
        matches[0]['screening_status']='ready'
    path.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')

feedback_path=ROOT/'reviews/2025/feedback/Blueblue1101.json'
feedback=json.loads(feedback_path.read_text())
f=next(x for x in feedback if x['source_code']=='j-5be82edc26')
f['evidence_urls']=sorted(set(f.get('evidence_urls',[])+[URL]))
f['coverage_note']+=' 已补录出版社正式摘要；该文研究 AI 基础设施的能耗与气候影响，非 AI 用于科学任务。'
matter=next(x for x in feedback if x['source_code']=='j-0a94e1dd0b')
matter['coverage_note']+=' 另三条无摘要的候选经官网核实为两封 Letter 和一篇 Editorial，已按文献类型排除，官网未提供文字摘要。'
matter['evidence_urls']=sorted(set(matter['evidence_urls']+[
 'https://www.sciencedirect.com/science/article/abs/pii/S2590238525002139',
 'https://www.sciencedirect.com/science/article/abs/pii/S2590238525002140',
 'https://www.sciencedirect.com/science/article/abs/pii/S2590238525005570']))
feedback_path.write_text(json.dumps(feedback,ensure_ascii=False,indent=2)+'\n')
