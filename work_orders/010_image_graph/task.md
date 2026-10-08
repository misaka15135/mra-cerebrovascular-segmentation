# WO-010 · 局部TOF与段级几何图融合

状态事实源：[ticket.json](ticket.json)。角色：model；优先级P1；依赖：WO-008。

## 目标

沿真实polyline采样局部patch，融合影像与几何用于候选分类。

## 验收

同自动mask/段/split，单因素比较；采样物理一致；显存实测；P1/P2/SCA及A2逐类；不用reference影像通道泄漏。

## 可写路径

- `src/mra/models/image_graph.py`
- `src/mra/data/patches.py`
- `configs/image_graph/`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-010/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
