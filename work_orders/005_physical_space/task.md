# WO-005 · 患者空间、裁剪网格与中心线对齐

状态事实源：[ticket.json](ticket.json)。角色：geometry；优先级P0；依赖：WO-003。

## 目标

完整NRRD方向/原点、NIfTI affine、LPS/RAS及MRML父变换对齐。

## 验收

1例真实image/mask/曲线一致；可逆点转换；旋转/反射/非等距/裁剪测试；未处理parent transform不能悄悄忽略。

## 可写路径

- `src/mra/geometry/space.py`
- `src/mra/data/extract.py`
- `tests/test_space.py`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-005/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
