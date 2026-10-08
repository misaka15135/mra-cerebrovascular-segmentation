# WO-001 · Python与CUDA环境安装及工程烟雾测试

状态事实源：[ticket.json](ticket.json)。角色：engineering；优先级P0；依赖：WO-000。

## 目标

隔离安装旧包实际依赖，核验GPU、权重加载及M2至M4接口。

## 验收

uv pip check通过；CUDA计算、关键导入和合成M2/M3/M4通过；完整M1限制记录；冻结版本。

## 可写路径

- `environment/`
- `tools/environment_check.py`
- `tools/smoke_legacy.py`
- `tools/bootstrap.ps1`
- `tools/freeze_environment.py`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-001/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
