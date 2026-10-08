# WO-014 · 胜出方案跨折与独立域验证

状态事实源：[ticket.json](ticket.json)。角色：evaluation；优先级P2；依赖：WO-008, WO-009, WO-012。

## 目标

在新冻结患者划分上做配对统计和来源分层，保留失败案例。

## 验收

外层fold训练/统计/阈值隔离；CI、每类/病例、覆盖/成本；独立域身份及标签核对；无提升不宣称成功。

## 可写路径

- `configs/validation/`
- `research/final_validation.md`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-014/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
