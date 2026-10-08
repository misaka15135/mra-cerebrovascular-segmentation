# WO-004 执行记录

## 2026-10-09 · codex-root · 初始化

- 已建立目标、依赖、路径和验收。
- 状态：todo；实际执行结果后续追加。

## 2026-10-09 02:56–03:07 Asia/Shanghai · heartbeat-20261009-0256 · 阶段A

- 已核对Git/锁/进程，无遗留训练/下载或占用；保留原用户未跟踪的项目解读文档，在work/wo-004-labels分支工作。未启用其他Agent。
- 决定：从实际legacy表、alias和checkpoint索引建立独立 `mra-legacy41-compatible-v1`；原41语义类/40输出准确对应，OTS=22无模型输出，grid显示ID42排除，Common-38映射null；RSAT、OT、SSS不凭拼写自动合并。
- 实现：src/mra/data/labels.py、configs/labels/legacy41_v1.json及说明；区分支持/不支持/空/未知/grid；稀疏target=-100，独立coverage/conflict；冲突永久忽略，包括支持类与OTS碰撞。不会把空白或未标注补背景。
- 实际只读审计179个MRB的329份命名/配套VTK（Fudan82:163、train:136、test:20、onlytof MRB:10）。全部曲线数量一致，但不证明逐曲线语义顺序或空间对齐。
- 共71430个命名锚点：可支持59391、grid7472、OTS4554、空1、未知12（SSS11、OT1）；未发现同markup内精确同坐标不同类anchor冲突。全部多版本计数不是独立患者数、mm覆盖或体素精度。onlytof目录的10个MRB实际上含Name数据；19个NIfTI仍无配套命名证据。
- 原始候选点mask逐文件记录；未计算临床体素覆盖，voxel_coverage=null。隐藏/locked点不被错误丢弃，未定义/非有限位置忽略。
- 验证：新增11项标签/稀疏覆盖测试，连同既有7项共18项unittest通过；包含OTS/支持类冲突、unknown/background分离、重复顺序、边界/非整数IJK与版本配对。无测试失败。审计首轮完成后改进不支持类碰撞处理与运行快照，保留旧结果并生成final轮，不覆盖原轮。
- 命令：`$env:PYTHONPATH='src'; .venv/Scripts/python.exe -m mra.data.labels --manifest artifacts/WO-003/initial/manifest.json --schema configs/labels/legacy41_v1.json --output artifacts/WO-004/20261009-0256-label-audit-final`；`.venv/Scripts/python.exe -m unittest discover -s tests -v`。
- 证据：artifacts/WO-004/20261009-0256-label-audit-final/{summary.json,markup_audit.json,run_manifest.json,implementation.py,label_schema.json,software-lock.txt}；tests-20261009-0256-final.log。运行记录含源manifest/schema/实现/版本锁hash；schema含旧checkpoint hash；患者split/seed/临床accuracy均null。
- 未完成：临床空间覆盖必须等待WO-005，故增加该依赖并保留WO-004第二阶段为todo；不结done、不训练、不声称准确率提升。下一就绪项WO-005。
