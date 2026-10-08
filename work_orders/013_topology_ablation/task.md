# WO-013 · 同骨干拓扑分割与接口消融

状态事实源：[ticket.json](ticket.json)。角色：model；优先级P2；依赖：WO-007, WO-008。

## 目标

比较DiceCE/clDice/cbDice，必要时局部迭代修复而非全模型堆叠。

## 验收

同骨干/预算/数据；分割+假桥/断裂+下游命名；改进Dice但不改善命名如实负结果；不自动删除非Willis环。

## 可写路径

- `src/mra/models/topology_losses.py`
- `configs/topology/`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-013/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
