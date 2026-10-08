# WO-002 · 十月正式基线与ThreeLoss材料登记

状态事实源：[ticket.json](ticket.json)。角色：coordinator；优先级P0；依赖：WO-000。

## 目标

补齐S0/E019、epoch596、Common-38、冻结split、逐病例表和原ThreeLoss训练器。

## 验收

逐项有来源/哈希/许可/版本；缺失项可独立阻塞，不妨碍新基线。不得伪造权重或声称已复现。

## 可写路径

- `research/baseline_materials.md`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-002/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
