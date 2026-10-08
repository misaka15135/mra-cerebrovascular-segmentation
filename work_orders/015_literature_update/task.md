# WO-015 · 2026方法深读与持续查新

状态事实源：[ticket.json](ticket.json)。角色：research；优先级P3；依赖：WO-000。

## 目标

优先深读CoW2026、AC2RUNet及TopBrain2.0，把新证据转成最小实验。

## 验收

至少两份可复核文献卡，含任务/输入/类别/划分/代码/预算/局限；403不冒充读取；完成后建下一轮带日期工单，不空转重复。

## 可写路径

- `research/literature.json`
- `research/search_log.md`
- `research/literature_notes/`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-015/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
