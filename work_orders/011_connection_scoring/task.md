# WO-011 · keep/add/cut连接真实性离线评分

状态事实源：[ticket.json](ticket.json)。角色：model；优先级P1；依赖：WO-008。

## 目标

先构合成桥/裂诊断，再以局部TOF验证真实连接候选。

## 验收

7056/7070仅回归；真实专家审核另登记；先只评分无自动cut；保护变异；修改覆盖与伤害可核对。

## 可写路径

- `src/mra/models/connections.py`
- `configs/connections/`
- `research/connection_review.md`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-011/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
