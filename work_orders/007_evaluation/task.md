# WO-007 · 冻结患者划分与分层评价实现

状态事实源：[ticket.json](ticket.json)。角色：evaluation；优先级P0；依赖：WO-004, WO-005, WO-017。

## 目标

落实患者隔离、长度/类/体素/拓扑/校准指标，记录真值层级。

WO-004的7001投影仅工程试点；先取得WO-017逐病例几何/覆盖/排除版本，再结合患者去重冻结评价输入。未复核曲线须保留状态，允许的弱监督范围在协议明确登记；投影半径只可由患者隔离开发集选择，不以test10/已披露held-out17的覆盖或成绩优化。

## 验收

split检查阻止泄漏；已披露17例作回归；病例bootstrap；unknown与background分离；数值合成例验证加权与空类；协议冻结hash。

## 可写路径

- `src/mra/evaluation/`
- `configs/splits/`
- `tests/test_evaluation.py`
- `research/03_evaluation_protocol.md`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-007/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
