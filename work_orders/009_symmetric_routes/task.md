# WO-009 · A2双侧联合路线与置信度保护

状态事实源：[ticket.json](ticket.json)。角色：decoding；优先级P1；依赖：WO-008。

## 目标

共享左右评分，保留入口候选与KEEP/ABSENT/UNCONNECTED，避免整片单向翻转。

## 验收

镜像一致性；开发集双侧A2/伤害/修正/risk-coverage；与同候选SAGE比较；先验证后冻结，不用测试调阈值。

## 可写路径

- `src/mra/decoding/routes.py`
- `configs/routes/`
- `tests/test_routes.py`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-009/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
