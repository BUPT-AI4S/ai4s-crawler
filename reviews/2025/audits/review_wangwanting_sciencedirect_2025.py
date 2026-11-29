"""Explicit per-paper decisions for 93 publisher-abstract-backed 2025 candidates."""
import concurrent.futures
import json
from datetime import date

import review_small_sources_2025 as base

EVIDENCE = __import__('pathlib').Path(__file__).with_name('wangwanting-sciencedirect-2025-abstracts.json')
M='AI 用于物质科学'
G='AI 用于工程科学'
L='AI 用于生命科学'
E='AI 用于地球宇宙科学'
S='科学数据'

# Array order is locked to PII and DOI in the evidence file. Every reason
# describes the work actually reported by that article's publisher abstract.
D = [
('I',M,'机器人 AI 化学家用物理约束和贝叶斯优化发现高性能高熵合金纳米酶。'),
('I',M,'Perspective 系统讨论 AI 在催化剂设计、合成与自动化中的具体方法。'),
('I',M,'可迁移机器学习力场筛选直接空气捕集 CO2 的金属有机框架。'),
('E',None,'Preview 介绍同期抗菌肽机器学习论文，非研究或实质综述正文。'),
('I',M,'晶体图 Transformer 建模长程原子关系以预测材料性质。'),
('I',M,'综述 X 射线衍射数据的机器学习相识别及材料表征。'),
('I',M,'决策树回归分析海水离子浓度与光催化制氢产率的相互作用。'),
('I',M,'物理启发机器学习设计液态有机储氢载体脱氢纳米团簇催化剂。'),
('I',M,'主动学习联合密度泛函计算筛选生物质转化的双金属催化剂。'),
('I',M,'机器学习与密度泛函计算解析污染物和过硫酸盐活化反应。'),
('I',M,'ResNet-CBAM 识别抗生素荧光响应，并与材料催化降解实验结合。'),
('I',G,'轻量卷积注意力网络估计电池容量并降低计算开销。'),
('I',G,'超声信号与分层深度学习联合估计磷酸铁锂电池状态。'),
('I',G,'AI 算法优化浸没沸腾传热策略以缓解电池热失控。'),
('I',G,'实质综述物理模型与机器学习结合的锂电池状态估计方法。'),
('I',G,'贝叶斯优化设计并实验验证防锂析出的快速充电协议。'),
('I',G,'综述机器学习估计电池健康状态及实际车辆应用难题。'),
('I',G,'物理约束图神经网络预测氢气喷射和扩散。'),
('I',G,'比较机器学习模型对圆柱锂电池模组热故障的预测。'),
('I',G,'高斯过程动力模型预测锂电池健康状态。'),
('I',M,'机器学习和进化算法预测并优化生物质催化热解产物。'),
('I',M,'综述深共熔体系储能研究中的分子动力学和机器学习方法。'),
('I',G,'物理约束可解释深度模型预测建筑碳排放。'),
('I',E,'机器学习预测不同城市的通用热气候指数。'),
('I',L,'计量经济与机器学习分析能源贫困对新生儿死亡率的影响。'),
('I',G,'综述多相热化学流动的计算流体力学与 AI 融合建模。'),
('I',G,'综述机器学习估计锂电池健康状态的数据、特征和算法。'),
('I',L,'综述 AI 筛选食品来源生物活性肽的具体计算方法。'),
('I',L,'综述机器学习与蛋白质组学结合的食品真伪鉴别。'),
('I',L,'综述深度学习预测和模拟食品蛋白肽相互作用。'),
('I',M,'相场高通量模拟结合机器学习预测锂金属电池循环表现。'),
('I',M,'晶体图迁移学习预测固态电池固体电解质界面材料性能。'),
('E',None,'针对已有电池特征重要性工作的统计方法 Perspective，非原创研究或实质 AI 方法综述。'),
('I',G,'双尺度可解释 AI 评估锂金属电池内部短路风险。'),
('I',M,'机器学习与启发式优化发现高电压锂金属电池电解液并实验验证。'),
('I',M,'神经网络原子势模拟硬碳钠化过程和结构性质。'),
('I',G,'物理约束模型利用实际充电片段诊断电池退化模式。'),
('I',M,'跨离子迁移学习预测钠离子电池正极电压并加速材料发现。'),
('I',G,'Transformer 从短时域充电数据预测宽频电池阻抗谱。'),
('I',G,'堆叠自编码器跨实验室与工业电芯估计健康状态。'),
('I',M,'可解释梯度提升模型预测 CO 等吸附能并迁移到催化剂筛选。'),
('I',M,'密度泛函计算与机器学习协同设计抗生素降解光催化剂。'),
('I',M,'机器学习预测钙钛矿能隙并分析应变下太阳能材料性质。'),
('I',M,'主动学习神经网络势与进化搜索发现亚稳态镓晶体结构。'),
('I',M,'深度学习原子势模拟镁合金熔体动力学并对比实验。'),
('I',M,'随机森林预测有机太阳能电池效率并制作器件验证。'),
('I',M,'量子模拟与可解释机器学习揭示氟醚溶剂的电解液设计规律。'),
('I',G,'物理约束神经网络凭单循环数据预测电池退化充电曲线。'),
('I',G,'综述 Transformer 估计电池充电、健康、寿命和安全状态。'),
('I',M,'机器学习搜索甲醇合成催化剂组成并实验验证活性。'),
('I',G,'物理约束神经网络重建电极开路电压和衰老参数。'),
('I',M,'机器学习分析甲烷催化分解的碳纳米管产率与直径。'),
('I',G,'两阶段物理约束神经网络跨电池化学体系估计健康状态。'),
('I',M,'拓扑数据分析与图网络预测单原子催化剂曲率相关吸附能。'),
('I',G,'量子卷积网络融合特征估计锂电池健康状态。'),
('I',M,'综述机器学习加速锂电池材料设计的具体研究路线。'),
('I',M,'综述机器学习力场模拟电池材料及界面原子过程。'),
('I',M,'AI 辅助异质界面结构搜索用于锂电池界面研究。'),
('I',G,'深度学习与压缩技术预测真实车辆电池包容量。'),
('I',G,'深度学习从形成和分容数据检测电池制造中的析锂缺陷。'),
('I',G,'深度学习分析阻抗谱诊断镍锰钴电池退化模式。'),
('I',M,'综述机器学习用于钙钛矿太阳能电池材料和工艺。'),
('I',M,'高通量 AI 预测数据集与模型解析杂化卤化物钙钛矿能隙。'),
('I',G,'综述机器学习辅助电池寿命预测和安全管理。'),
('I',M,'在线机器学习分子动力学模拟锂金属电池界面副反应。'),
('I',G,'归一化流增强小样本锂电池剩余寿命预测。'),
('I',G,'深度学习从道路车辆数据跨车型估计电池健康状态。'),
('I',M,'先验知识机器学习建模固态电解质电化学机械失效。'),
('I',M,'贝叶斯机器学习优化低毒溶剂钙钛矿电池制备工艺。'),
('I',G,'模糊物理约束模型由频域信号推断电池内部温度。'),
('I',L,'脑功能连接异质图网络识别精神障碍。'),
('I',G,'雷达与摄像头融合检测道路环境目标，支持智能交通感知。'),
('I',E,'多源时空深度网络预测热带气旋强度与灾害演变。'),
('I',G,'物理约束网络融合振动和电流信号诊断滚动轴承故障。'),
('I',L,'多模态图 Transformer 预训练学习分子表示用于药物任务。'),
('I',L,'CNN 与 MLP 融合分类乳腺、肺部及皮肤医学影像。'),
('I',G,'条件扩散模型检测多类工业设备异常，并在环氧乙烷生产过程验证。'),
('E',None,'遥感图像融合与视觉重建方法，未展示地理科学分析任务。'),
('E',None,'通用多变量时序异常检测对比学习，未针对具体科学任务。'),
('I',L,'多尺度注意力网络分割临床医学影像。'),
('I',L,'Mamba 与脉冲网络融合多模态医学影像供临床诊断。'),
('I',L,'多模态潜在扩散生成抗菌肽用于药物发现。'),
('E',None,'通用多变量时序预训练与异常检测，未显示具体科学任务。'),
('E',None,'水下显著目标检测的通用视觉方法，未呈现海洋科学分析任务。'),
('I',L,'强化学习引导分子图对比学习预测分子性质。'),
('I',L,'实质综述量子计算与可解释 AI 用于医疗诊断的具体技术。'),
('I',L,'知识融合语言模型预测蛋白互作的小分子调节剂。'),
('I',L,'轻量卷积和 Mamba 融合三维医学影像以辅助诊疗。'),
('E',None,'RGB-D 通用显著目标检测与语义分割方法，未解决科学研究任务。'),
('I',M,'回归模型预测压电光催化染料降解行为并对照实验。'),
('I',E,'深度学习识别多模态海浪信号，支持海洋状态监测。'),
('I',M,'机器学习与第一性原理计算筛选电催化尿素合成双原子催化剂。'),
('I',G,'机器学习多目标优化减振超材料与自供能传感器结构。'),
]

def main():
    evidence=json.loads(EVIDENCE.read_text())
    assert len(evidence)==len(D)==93
    rows=json.loads(base.REVIEW.read_text())
    feedback=json.loads(base.FEEDBACK.read_text())
    byid={p['id']:p for p in rows}
    tags={x['label']:x for x in json.loads(base.VOCAB.read_text())['tags']}
    selected=[]
    for x,d in zip(evidence,D):
        p=byid[x['doi']]
        assert p['ai4s_review']['decision']=='unreviewed'
        assert p['abstract'] and x['pii'] in p['publisher_url']
        assert d[0] in ('I','E') and len(d[2])>12
        selected.append((p,d))
    include=[p for p,d in selected if d[0]=='I']
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        verified=dict(pool.map(base.verify,include))
    for p,(state,label,reason) in selected:
        v=p['ai4s_review']
        v.update(decision='include' if state=='I' else 'exclude', rationale=reason,
                 batch_id='wangwanting-2025-sciencedirect-20261129')
        if state=='I':
            t=tags[label]
            v['verified_metadata']=verified[p['id']]
            v['tags']=[{'axis':t['axis'],'label':label,'label_en':t['label_en'],
                        'evidence_location':'出版社正式摘要','rationale':reason}]
    for source in {p['venue'] for p,_ in selected}:
        f=next(x for x in feedback if x['source_code']==source)
        total=sum(p['venue']==source for p in rows)
        assert all(p['ai4s_review']['decision'] in ('include','exclude')
                   for p in rows if p['venue']==source)
        f['issues']=[s for s in f['issues'] if '缺少可核实的原摘要' not in s and '未完成逐篇精筛' not in s]
        f['next_actions']=[s for s in f['next_actions'] if '逐篇补充' not in s and '逐篇审核剩余' not in s]
        f['coverage_note'] += f' 本轮从 ScienceDirect 正式论文页补齐摘要并核对 DOI/PII；{total} 条候选逐篇精筛完成，纳入论文 DOI、题名及作者经 Crossref 出版登记核对。'
        f['evidence_urls']=sorted(set(f.get('evidence_urls',[]))|
            {'https://www.sciencedirect.com/science/article/abs/pii/'+x['pii']
             for x in evidence if byid[x['doi']]['venue']==source})
        f['checked_at']=str(date.today())
    base.REVIEW.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    base.FEEDBACK.write_text(json.dumps(feedback,ensure_ascii=False,indent=2)+'\n')
    print({'reviewed':len(selected),'include':len(include),'exclude':len(selected)-len(include),
           'sources':len({p['venue'] for p,_ in selected})})

if __name__=='__main__':
    main()
