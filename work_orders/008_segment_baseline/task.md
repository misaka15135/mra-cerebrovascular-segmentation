# WO-008 · 段级几何GraphSAGE可比基线

状态事实源：[ticket.json](ticket.json)。角色：model；优先级P1；依赖：WO-004, WO-005, WO-007。

## 目标

从自动mask构段图，物理几何特征、患者隔离训练、输出Top-5。

## 验收

polyline/段/junction合同；短训练可跑；候选覆盖与段/长度Top-1；无S0源码时称新段级baseline；统计只用train。

## 可写路径

- `src/mra/models/segment_sage.py`
- `src/mra/geometry/segments.py`
- `configs/segment_baseline/`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-008/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
