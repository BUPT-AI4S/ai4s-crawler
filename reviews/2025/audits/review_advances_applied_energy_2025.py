"""Individual candidate decisions in Advances in Applied Energy (2025)."""
from review_remaining_sources_2025 import apply

I='AI 用于工程科学'
DECISIONS=[
('I','自适应强化学习控制气候极端情景下城市街区能源系统。',I),
('I','视觉基础模型及 GIS 气象数据评估建筑立面太阳能潜力。',I),
('I','系统综述 AI 在能源与气候变化模型中的预测和优化方法。',I),
('E','生物质发酵纳米材料综述仅在未来方向提及 AI。'),
('I','系统综述物理信息机器学习在建筑性能模拟中的具体方法。',I),
('E','电池电化学热模型的全局敏感性和参数可识别性分析，AI 仅为背景。'),
('I','条件生成模型预测燃料性质并逆向设计可持续柴油。','AI 用于物质科学'),
('I','物理信息网络与深度强化学习控制建筑暖通能源。',I),
('E','官网摘要综述 AI 基础设施本身的能耗与气候影响，非 AI 用于科学研究。'),
('I','可解释机器学习识别德国社区绿色技术扩散的影响因素。','AI 用于社会科学'),
('I','综述传感融合与 AI 在锂电池故障检测中的具体方法。','AI 用于物质科学'),
('I','生成视频模型与 Transformer 预测短时太阳能发电概率分布。',I),
]
if __name__=='__main__':apply('j-5be82edc26',DECISIONS,['https://www.sciencedirect.com/science/article/pii/S266679242500037X'])
