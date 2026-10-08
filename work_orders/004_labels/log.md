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

## 2026-10-09 04:58开始 Asia/Shanghai · heartbeat-20261009-0458 · 阶段B工程试点

- 已读工作区/工单/流程并核对Git、进程、现有下载/训练日志，持heartbeat及coordinator锁，原子认领WO-004。在work/wo-004-coverage独立分支实施；用户原解读文档未改，未创建其他Agent。
- 实现src/mra/data/projection.py与projection_v1.json：真实polyline逐段≤0.1mm采样，组件内每类最近点毫米距离和≤0.1mm连线mask核验；支持完整affine和非等距体素，不跨邻近不连通管道、不通过背景近路。不同类/不确定参考相交永久忽略；grid无证据；未覆盖=-100，无自动背景。
- 输入核验：源MRB/模型/名称/schema/原maskhash，原mask完整解码对齐payload与已验证导出相等；读取几何报告完整affine/shape/mm和命名配对。源7001_TOF.mrb SHA256=f6b963190f72611a27b2148444adcb3fcabf104851813ddfbf3b443754ad49f3；沿用WO-005的7001配对，患者split/模型权重/seed为null，没有训练。
- 真实发现：原13499支持曲线顶点全部在mask，逐段密采样仍发现9条曲线有越出mask的采样；222条支持类中213条保留。不能据此称人工标签错误，可能涉及离散边界或mask间隙，逐曲线记录原因与排除点，保留待复核。
- 迭代负结果：首轮v1直接拒绝问题曲线可能让邻近类接管其区域；v1.1改为有效mask内片段只提供排除。v1.2对同类种子排序去重保证输入顺序/重复不改变结果，并将排除统计明确命名为不确定参考排除。三轮各有独立输出，旧结果未覆盖。
- 最终456795 mask体素、85个6连通组件；输入支持曲线累计5352.856897mm，保留5121.425875mm（会重叠，不是独立血管总长）。0.3/0.6/1.0mm半径分别覆盖52796/175260/305512体素，即11.56%/38.37%/66.88%；冲突110/786/3922，不确定参考排除2181/5903/7481。这是代理覆盖统计，没有Dice或准确率，未选择最优半径。
- 验证：新增10项投影测试，全部37项unittest通过，含邻近不连通、同组件跨背景近路、非等距/刚体旋转、空/未知/OTS冲突、grid、断裂曲线、排除片段及顺序/重复稳定性。9个NIfTI回读核验shape/affine/mm/计数、未覆盖-100、无背景0、无mask外coverage及coverage/conflict互斥；快照hash全部一致。
- 命令：`$env:PYTHONPATH='src'; $env:PYTHONIOENCODING='utf-8'; .venv/Scripts/python.exe -m mra.data.projection --validated-case artifacts/WO-005/20261009-0358-case7001-final --schema configs/labels/legacy41_v1.json --policy configs/labels/projection_v1.json --output artifacts/WO-004/20261009-0458-proxy7001-v1p2`；`.venv/Scripts/python.exe -m unittest discover -s tests -v`。
- 证据：artifacts/WO-004/20261009-0458-proxy7001-v1p2/{report.json,verification.json,run_manifest.json,projection.py,labels.py,space.py,extract.py,policy.json,label_schema.json,software-lock.txt,radius_*mm_*.nii.gz}；测试日志artifacts/WO-004/tests-20261009-0458-v1p2.log。所有本轮进程已结束，无遗留训练。
- 完成范围：阶段A全语料字典/数量审计+阶段B投影后端与单例工程试点，clinical_accuracy=null、primary_radius_mm=null、training_ready=false。新增WO-017承接全语料实际配对/覆盖及曲线复核登记；WO-007增加该前置，防止未就绪监督进入训练。下一优先就绪项为WO-006真实工程基线，WO-017也可有界逐例推进。
- 结单核验：由本owner通过work_orders.py finish提交真实report证据；自动生成看板，check_project.py核验18张工单/12条文献，依赖无环、完成证据均存在、errors=[]，日志artifacts/WO-004/project-check-20261009-0458.log。
