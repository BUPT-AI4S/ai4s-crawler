"""Screen eTransportation 2025 candidates with original abstracts."""
from review_remaining_sources_2025 import apply

E='AI 用于工程科学'
DECISIONS=[
('P',),('P',),('P',),
('E','光伏车网充电的混合整数规划优化，未使用机器学习。'),
('I','GAN 与 Transformer 检测实车动力电池异常。',E),
('P',),
('I','物理信息循环神经网络预测退役动力电池容量衰退。',E),
('I','机器学习光伏余量预测与模型预测控制协同调度公交充电。',E),
('I','时序卷积网络根据实车驾驶数据预警电池温度异常。',E),
('P',),
('I','长短期记忆网络建模磷酸铁锂电池回滞和荷电状态。',E),
('I','人工神经网络结合电化学实验优化燃料电池涂层。','AI 用于物质科学'),
('P',),
]
if __name__=='__main__':apply('j-23d3f85df7',DECISIONS)
