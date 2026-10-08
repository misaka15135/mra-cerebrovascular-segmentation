# WO-006 · 六月端到端推理复现及限制

状态事实源：[ticket.json](ticket.json)。角色：engineering；优先级P0；依赖：WO-001, WO-005。

## 目标

原始TOF到mask/graph/命名/体素，保留原权重/配置。

## 验收

单例所有产物shape/affine/label验证、命令与权重哈希；自定义trainer缺失则验证架构推理适配或标明M1阻塞，不使用阈值mask冒充正式分割。

2026-10-09交付范围为7001 MRB interpTOF原网格的plans推理适配→原M2/M3/M4工程闭环；原trainer加载仍阻塞、等价性null，单例训练成员关系未知，无独立准确率。29种实际正输出标签不是全40类覆盖。参考mask/曲线不输入预测，不把auto_complete全填充当正确率或监督。

## 可写路径

- `tools/run_legacy.py`
- `configs/legacy/`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-006/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。
