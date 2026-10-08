# WO-016 · 3D Slicer安装与场景核验

状态事实源：[ticket.json](ticket.json)。角色：engineering；优先级P1；依赖：WO-000。

## 目标

安装官方稳定Slicer，核验MRB、命名与空间；初次下载中断后断点续传。

## 验收

SHA512与官方值一致；Slicer.exe存在、版本/无GUI脚本成功；仅把自动软件核验称作核验，不冒称专家判读。

## 可写路径

- `tools/install_slicer.ps1`
- `tools/slicer_probe.py`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-016/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
