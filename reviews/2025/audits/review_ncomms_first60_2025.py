"""First 60 Nature Communications 2025 candidates, in fixed review order."""
import concurrent.futures
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import review_small_sources_2025 as base

# Each short explanation is tied to the paper's abstract, not a keyword vote.
INCLUDE = {
 0: ('条件扩散模型按目标性质生成金属有机框架。','AI 用于物质科学'),
 2: ('结构域引导深度网络预测蛋白功能。','AI 用于生命科学'),
 3: ('深度学习分析骨髓脂肪影像与基因组关联。','AI 用于生命科学'),
 4: ('贝叶斯主动学习安排药物组合筛选实验。','AI 用于生命科学'),
 5: ('神经符号模型规划药物分子的逆合成路线。','AI 用于物质科学'),
 6: ('脉冲网络模拟视觉通路方向选择性并在神经形态系统验证。','AI 用于生命科学'),
 7: ('MRI 与机器学习预测儿童胶质瘤预后和疗效。','AI 用于生命科学'),
 8: ('异常检测从蛋白分子动力学轨迹寻找构象转变态。','AI 用于生命科学'),
 9: ('监督去噪网络改善单分子 FRET 实验成像。','AI 用于生命科学'),
 10: ('深度学习绘制全球冰川边界。','AI 用于地球宇宙科学'),
 11: ('机器学习从视网膜影像量化色素表型。','AI 用于生命科学'),
 13: ('多实例学习从肿瘤测序检测微卫星不稳定性。','AI 用于生命科学'),
 16: ('集成机器学习按电子构型预测无机化合物稳定性。','AI 用于物质科学'),
 17: ('非自回归深度模型解析蛋白质组质谱并测序多肽。','AI 用于生命科学'),
 18: ('尺度自适应模型连接单细胞染色质结构和基因表达。','AI 用于生命科学'),
 19: ('递归网络建模猕猴脑电生理中物体轨迹的动态表征。','AI 用于生命科学'),
 21: ('学习填补大规模遗传研究缺失的个体表型。','AI 用于生命科学'),
 22: ('概率模型对单细胞空间蛋白表达进行表型分析。','AI 用于生命科学'),
 23: ('分子多层级结构表征学习预测分子性质。','AI 用于物质科学'),
 24: ('SHAP 随机森林解释儿童营养不良的肠菌、代谢与脑活动联系。','AI 用于生命科学'),
 25: ('统计与机器学习重建末次冰盛期以来东亚季风降水。','AI 用于地球宇宙科学'),
 27: ('生成模型预测细胞扰动后的形态表型。','AI 用于生命科学'),
 28: ('分析小分子机器学习的化学空间覆盖偏差。','AI 用于物质科学'),
 30: ('神经网络以大规模医疗记录预测疾病发病风险。','AI 用于生命科学'),
 31: ('机器学习指导酶的稳定性与活性进化。','AI 用于生命科学'),
 32: ('融合临床和转录组数据预测肺癌免疫疗法响应。','AI 用于生命科学'),
 33: ('物理信息深度模型重建细胞内动作电位。','AI 用于生命科学'),
 34: ('随机森林分析全球婴儿肠道菌群发育轨迹。','AI 用于生命科学'),
 35: ('AI 预测模型辅助识别遗传性皮肤病免疫亚型。','AI 用于生命科学'),
 37: ('模型改善含 RNA 修饰的纳米孔读段碱基识别。','AI 用于生命科学'),
 38: ('机器学习分析西地中海新石器时代农业传播。','AI 用于社会科学'),
 39: ('因果学习筛选 DNA 甲基化疾病生物标志物。','AI 用于生命科学'),
 40: ('图神经网络提取粒子衰变信号以检验基础物理。','AI 用于物质科学'),
 41: ('AI 综合视网膜和代谢组预测全身疾病结局。','AI 用于生命科学'),
 42: ('深度学习从卫星影像追踪斯瓦尔巴冰川退缩。','AI 用于地球宇宙科学'),
 43: ('主动学习安排蛋白定向进化实验。','AI 用于生命科学'),
 44: ('机器学习分析原位 X 射线谱揭示析氧催化剂重构。','AI 用于物质科学'),
 45: ('深度学习辅助病理组织图像表型及区域分析。','AI 用于生命科学'),
 46: ('深度学习从活细胞影像分割线粒体并预测功能。','AI 用于生命科学'),
 47: ('弱物理约束模型改善亚细胞三维显微镜成像。','AI 用于生命科学'),
 49: ('Transformer 从甲基化测序读段识别肿瘤来源。','AI 用于生命科学'),
 50: ('比较语言模型和脑神经网络的上下文积累机制。','AI 用于生命科学'),
 51: ('多任务图表征学习预测逆合成反应。','AI 用于物质科学'),
 52: ('可微分分子模拟校正势能面和动力学性质。','AI 用于物质科学'),
 54: ('AI 变化检测监测火星北极冰盖退缩。','AI 用于地球宇宙科学'),
 55: ('物理驱动 AI 重建阿尔卑斯末次冰期冰川。','AI 用于地球宇宙科学'),
 56: ('机器学习指导无细胞表达体系的酶工程。','AI 用于生命科学'),
 57: ('端到端模型预测 RNA 三维结构。','AI 用于生命科学'),
 58: ('AI 分析蛋白质组质谱质量控制信号。','AI 用于生命科学'),
}
EXCLUDE = {
 1: '忆阻器物理器件性能与硬件神经元实现，未用于科学研究任务。',
 12: '金属有机框架人工视网膜突触材料器件实验，未应用 AI 分析科学问题。',
 14: '引导 RNA 编辑实验，AlphaFold 3 仅辅助结构解释。',
 15: '玩具神经网络的模块化理论分析，未分析真实科学数据。',
 20: '光学神经网络硬件仅以 MNIST 通用识别展示性能。',
 26: '多模态游离 DNA 测序实验与诊断准确性验证，摘要未见实质 AI 模型。',
 29: '通用卷积网络核重整化理论，未求解具体科学任务。',
 36: 'DNA 信息存储的扩增和读取实验，摘要未见 AI 模型。',
 48: '病理医生诊断一致性研究，仅讨论 AI 训练标签的影响。',
 53: '蛋白复合物冷冻电镜结构实验，摘要未见实质 AI 分析。',
 59: '量子机器学习光学硬件协议演示，未求解科学数据分析任务。',
}

def main():
    assert set(INCLUDE) | set(EXCLUDE) == set(range(60))
    assert set(INCLUDE).isdisjoint(EXCLUDE)
    rows = json.loads(base.REVIEW.read_text())
    source = [p for p in rows if p['venue'] == 'ncomms']
    assert len(source) == 865 and all(p['ai4s_review']['decision'] == 'unreviewed' for p in source[:60])
    assert all(p.get('abstract') for p in source[:60])
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        verified = dict(pool.map(base.verify, [source[i] for i in sorted(INCLUDE)]))
    tags = {t['label']: t for t in json.loads(base.VOCAB.read_text())['tags']}
    for i,p in enumerate(source[:60]):
        state = p['ai4s_review']
        state['batch_id'] = 'wangwanting-2025-ncomms-first60-20261128'
        if i in INCLUDE:
            rationale,label = INCLUDE[i]
            t=tags[label]
            state.update(decision='include',rationale=rationale,verified_metadata=verified[p['id']],
                         tags=[{'axis':t['axis'],'label':label,'label_en':t['label_en'],
                                'evidence_location':'输入摘要','rationale':rationale}])
        else:
            state.update(decision='exclude',rationale=EXCLUDE[i])
    feedback = json.loads(base.FEEDBACK.read_text())
    f=next(x for x in feedback if x['source_code']=='ncomms')
    remaining=sum(p['ai4s_review']['decision']=='unreviewed' for p in source)
    f['issues']=[x.replace('865 条 AI4S 候选','%s 条 AI4S 候选'%remaining) for x in f['issues']]
    f['next_actions']=[x.replace('865 条','%s 条'%remaining) for x in f['next_actions']]
    f['coverage_note'] += ' 逐篇完成首 60 条候选，纳入论文 DOI、题名和作者核对 Crossref 出版登记。'
    base.REVIEW.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    base.FEEDBACK.write_text(json.dumps(feedback,ensure_ascii=False,indent=2)+'\n')
    print({'reviewed':60,'included':len(INCLUDE),'excluded':len(EXCLUDE),'remaining':remaining})

if __name__=='__main__':main()
