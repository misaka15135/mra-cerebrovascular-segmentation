# WO-012 · 直接多类三维体素网络对照

状态事实源：[ticket.json](ticket.json)。角色：model；优先级P1；依赖：WO-004, WO-005, WO-007。

## 目标

建立TOF+自动mask两通道小预算nnU-Net/ResEnc，稀疏监督ignore未标注。

## 验收

显存预算适配、监督覆盖与输入全自动；与图路线同split和数据；代理指标与密集审核分开；训练标签与教师无跨split泄漏。

## 可写路径

- `src/mra/models/voxel.py`
- `configs/voxel/`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-012/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
