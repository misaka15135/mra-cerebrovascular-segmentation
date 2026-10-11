# WO-020 工作日志

2026-10-11由WO-019创建outcome-v2工单；尚未执行，未训练、未产生成绩。后续每轮追加时间/owner/命令/证据/失败/下一步。

## 2026-10-11 · train-20261011 · 实际训练输入完成

用户要求立即开始训练，本轮不再新增规划门槛。已核对Git仅用户未跟踪文档、claims空、无既有python/GPU任务，持heartbeat/coordinator并原子认领020；实现training_inputs、patches及prepare CLI。源保存TOF与既有0.6mm字段直接消费，未重投影。初次rg错写data/space.py（实际geometry/space.py）以及只读探查source_group猜错出现StopIteration，已用冻结source_path选行，无输入改动。

命令PYTHONPATH=src、PYTHONIOENCODING=utf-8；.venv/Scripts/python.exe -m unittest discover -s tests -p test_training_inputs.py -v：4项通过（unknown/冲突/排除/类别0、空标签、pad validity、旋转非等距affine/hash拒绝）。prepare_training_inputs.py --output artifacts/WO-020/20261011-first-inputs --pilot-train 2 实際launcher PID27500/worker38064，串行缓存两训练例与一验证例，exit0；观察worker内存约1.86GB。

产出58/15训练manifest、40支持类显式新index/legacy表（background独立、unknown65535、ignore-100），源/监督hash及affine绑定。两训练例命名patch分别4362/596个有效语义体素；未命名血管patch可同时含覆盖参考；随机patch有效背景未强行语义标0。验证例仅探针，禁止进optimizer。源内容去重与隔离提案消费成功；真实逐case五字段hash、网格/units/二值/语义不越mask验证通过；原生cache memmap、padding validity、patch完整world affine留证。

所有73行含可定位监督字段与输入绑定，缓存按需只作三例；未缓存行仍按prepare_case逐case校验再读取，不宣称已重复核验73新影像payload。artifact verification.json列counts/实际patch和缓存证据。无新proxy、无模型训练，下一步021签最小协议→022立即短训。首次启动链共用codex/outcome-first-training分支，按工单分别提交，路径及认领保持独立。
