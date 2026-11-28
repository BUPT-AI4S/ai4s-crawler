"""Screen Nature Communications candidate indices 60 through 119."""
import json
from pathlib import Path

import review_small_sources_2025 as base

INCLUDE = {
 61: ('多组学聚类和轨迹分析解析乳腺癌耐药机制。','AI 用于生命科学'),
 62: ('机器学习结合晶体学与分子动力学解释 P450 酶催化。','AI 用于生命科学'),
 63: ('机器学习与基因组数据改良地方作物。','AI 用于生命科学'),
 65: ('机器学习整合实验数据分析地幔相变边界。','AI 用于地球宇宙科学'),
 66: ('深度学习势模拟固态电解质的锂离子输运。','AI 用于物质科学'),
 67: ('生成模型逆向设计二氧化碳还原催化剂。','AI 用于物质科学'),
 68: ('语音识别模型从连续地震波预测断层位移。','AI 用于地球宇宙科学'),
 69: ('图对比学习分析并整合空间转录组。','AI 用于生命科学'),
 70: ('表征学习寻找细胞谱系相关基因表达规律。','AI 用于生命科学'),
 71: ('机器学习分析果蝇幼虫防御行为及神经回路。','AI 用于生命科学'),
 72: ('多模态模型利用电动车数据估计电池健康。','AI 用于工程科学'),
 73: ('综述 AI 设计智能超材料及电磁响应。','AI 用于物质科学'),
 74: ('机器学习解析并五苯晶体的单线态裂分动力学。','AI 用于物质科学'),
 75: ('单细胞量化算法推断大规模元细胞。','AI 用于生命科学'),
 76: ('机器学习估计超细颗粒物环境暴露。','AI 用于地球宇宙科学'),
 77: ('Transformer 原子嵌入预测晶体物性。','AI 用于物质科学'),
 78: ('NLP 与分类模型分析各国气候行动政策关联。','AI 用于社会科学'),
 79: ('Transformer 填补基因型测序缺失位点。','AI 用于生命科学'),
 80: ('实证评测肿瘤视觉语言模型受提示注入攻击的风险。','AI 用于生命科学'),
 82: ('随机域转换模型整合空间染色质可及性数据。','AI 用于生命科学'),
 83: ('机器学习辅助高熵无铅弛豫材料成分设计。','AI 用于物质科学'),
 85: ('深度学习定位正常与癌组织的 RNA 翻译位点。','AI 用于生命科学'),
 86: ('递归网络解释恒河猴感觉运动映射的神经动力学。','AI 用于生命科学'),
 87: ('机制约束深度网络寻找细胞状态转换调控因子。','AI 用于生命科学'),
 88: ('语言模型与生物特征对比学习预测细菌效应蛋白。','AI 用于生命科学'),
 89: ('AI 视网膜厚度指标关联多组学遗传效应。','AI 用于生命科学'),
 90: ('数据驱动学习人口迁移流动规律。','AI 用于社会科学'),
 91: ('物理与经验模型融合深度网络重建散射介质光学相位。','AI 用于物质科学'),
 93: ('机器学习设计提高光合作用效率的光子薄膜。','AI 用于物质科学'),
 94: ('深度强化学习控制湍流分离气泡。','AI 用于工程科学'),
 95: ('AI 从 CT 预测肾肿块病理特征与生存结局。','AI 用于生命科学'),
 96: ('可解释 CT 模型预测心代谢生物年龄与寿命。','AI 用于生命科学'),
 97: ('融合致癌蛋白语言模型学习蛋白特征。','AI 用于生命科学'),
 98: ('自主实验室优化等离激元纳米颗粒光化学合成。','AI 用于物质科学'),
 99: ('深度学习量化转录因子结合单元并设计增强子。','AI 用于生命科学'),
 100: ('结合深度分割与细胞影像分析量化细胞极性。','AI 用于生命科学'),
 101: ('机器学习解析单细胞 DNA 复制时间与肿瘤异质性。','AI 用于生命科学'),
 102: ('基准评测从组织切片预测空间基因表达的方法。','AI 用于生命科学'),
 104: ('蛋白语言模型与自动化生物工厂共同优化蛋白。','AI 用于生命科学'),
 105: ('自动分割细胞术数据并识别细胞群。','AI 用于生命科学'),
 106: ('机器学习按全脑细胞影像分类精神活性药物。','AI 用于生命科学'),
 107: ('DeepCellMap 分析人类发育脑的小胶质细胞空间分布。','AI 用于生命科学'),
 108: ('图神经网络粗粒化生物与社会复杂网络信息流。','AI 用于社会科学'),
 109: ('生成模型从脑影像学习规范表征并检出异常。','AI 用于生命科学'),
 110: ('AlphaFold 约束分子动力学预测无序蛋白构象集合。','AI 用于生命科学'),
 111: ('模型约束深度学习诊断锂离子电池故障。','AI 用于工程科学'),
 112: ('学习癌细胞药物敏感性并预测治疗响应。','AI 用于生命科学'),
 113: ('强化学习模型推导海马回放对探索行为的预测。','AI 用于生命科学'),
 115: ('单细胞表观遗传数据的拓扑学习识别调控模式。','AI 用于生命科学'),
 116: ('贝叶斯优化自主探索电子聚合物薄膜加工条件。','AI 用于物质科学'),
 117: ('深度生成模型设计跨菌种基因调控序列。','AI 用于生命科学'),
 118: ('可解释机器学习分析 DNA 甲基化脑肿瘤诊断。','AI 用于生命科学'),
 119: ('无监督去噪改善稀有纳米颗粒高通量表征。','AI 用于物质科学'),
}
EXCLUDE = {
 60: '忆阻器硬件特征学习以通用图案分类评测，未解科学任务。',
 64: 'RCD-1 成孔机制实验，AlphaFold 仅辅助复合物结构推断。',
 81: '生物质原料综述仅展望机器学习指导编辑，未实质应用 AI。',
 84: '相变存储器上的通用学习硬件与图像任务演示。',
 92: '基于行为实验建立的参数化记忆模型，神经网络仅作比较基线。',
 103: '神经形态计算算法及硬件通用基准，未聚焦科学任务。',
 114: '有机发光二极管心血管传感硬件实验，摘要未见实质 AI。',
}

def main():
    assert set(INCLUDE)|set(EXCLUDE)==set(range(60,120))
    rows=json.loads(base.REVIEW.read_text())
    source=[x for x in rows if x['venue']=='ncomms']
    assert len(source)==865 and all(x['ai4s_review']['decision']=='unreviewed' for x in source[60:120])
    cache=json.loads(Path('/tmp/wangwanting-ncomms-crossref-2025.json').read_text())
    assert all(x['id'] in cache and x.get('abstract') for x in source[60:120])
    assert all(cache[source[i]['id']]['authors'] for i in INCLUDE)
    tags={t['label']:t for t in json.loads(base.VOCAB.read_text())['tags']}
    for i in range(60,120):
        p=source[i];v=p['ai4s_review'];v['batch_id']='wangwanting-2025-ncomms-60-119-20261128'
        if i in INCLUDE:
            rationale,label=INCLUDE[i];t=tags[label]
            v.update(decision='include',rationale=rationale,verified_metadata=cache[p['id']],
                tags=[{'axis':t['axis'],'label':label,'label_en':t['label_en'],
                       'evidence_location':'输入摘要','rationale':rationale}])
        else:v.update(decision='exclude',rationale=EXCLUDE[i])
    feedback=json.loads(base.FEEDBACK.read_text())
    f=next(x for x in feedback if x['source_code']=='ncomms')
    remaining=sum(p['ai4s_review']['decision']=='unreviewed' for p in source)
    assert remaining==745
    f['issues']=[x.replace('805 条 AI4S 候选',f'{remaining} 条 AI4S 候选') for x in f['issues']]
    f['next_actions']=[x.replace('805 条',f'{remaining} 条') for x in f['next_actions']]
    f['coverage_note']+= ' 候选 60–119 逐篇精筛，并与 Crossref 出版社登记整批核对 DOI、题名和作者。'
    base.REVIEW.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    base.FEEDBACK.write_text(json.dumps(feedback,ensure_ascii=False,indent=2)+'\n')
    print({'reviewed':60,'included':len(INCLUDE),'excluded':len(EXCLUDE),'remaining':remaining})

if __name__=='__main__':main()
