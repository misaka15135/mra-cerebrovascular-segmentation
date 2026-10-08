# WO-005 执行记录

## 2026-10-09 · codex-root · 初始化

- 已建立目标、依赖、路径和验收。
- 状态：todo；实际执行结果后续追加。

## 2026-10-09 03:58启动 Asia/Shanghai · heartbeat-20261009-0358 · 空间后端与真实病例核验

- 检查锁/Git/进程，无遗留占用；保留用户未跟踪文件，在work/wo-005-space分支认领。无其他Agent、无GPU训练。
- 新增space.py：NRRD方向向量作affine列，RAS/LPS转换、完整origin/方向/spacing、Grid可逆转换、整数crop精确放置、一般网格order0标签重采样；NIfTI要求mm和coded affine。未标单位仅在明确Slicer MRB约定调用下接受，记录假设。
- 新增extract.py：MRML storage到具体节点映射、inline线性父变换按方向和链顺序组合；外部H5/非线性/旧兼容模式、循环/缺失parent、重复节点和不安全ZIP成员路径拒绝。interactionHandle矩阵不当患者transform。只按指定member懒提取mask，保留原包。
- 初轮179 MRB元数据解析1008候选资产；完善19 NIfTI检查、源码/标签模块快照及严格curve-in-mask校验后生成final轮，旧轮保留。最终179 MRB+19 NIfTI，共1027候选资产均metadata_resolved，无错误；MRB候选均无附着parent，场景其他MNI transform不因此误算成已使用/已验证。
- 7001实测：原图733×733×327，mask518×610×327；crop相对原图offset=(105,27,0)。456795血管体素无损对齐，原/对齐mask采样完全一致。
- 326锚点与同序polyline最大距离4.622e-6mm，支持类222曲线/13499唯一点全部在mask；roundtrip最大5.17e-14mm。NRRD构造affine与已有Slicer5.12.4实际加载报告最大差0。只验证这一病例的配对空间，不证明标注名称医学正确或其他病例相同。
- 验证：新增9项空间/存储安全测试，合计27项unittest通过；包含非等距旋转/反射、负crop、最近邻标签、单位/奇异矩阵、多层seg拒绝、嵌套/未知parent和archive防护。无测试失败。NIfTI写回后shape/mm/sform/456795体素及两轮源码快照hash再读取验证通过。
- 命令：`$env:PYTHONPATH='src'; .venv/Scripts/python.exe -m mra.data.extract inventory --manifest artifacts/WO-003/initial/manifest.json --output artifacts/WO-005/20261009-0358-inventory-final`。
- 病例命令：`.venv/Scripts/python.exe -m mra.data.extract validate --bundle Fudan82_usable/7001_TOF.mrb --image-member 7001_TOF/Data/interpTOF.nrrd --mask-member 7001_TOF/Data/TOFSeg.seg.nrrd --model-member 7001_TOF/Data/newVesNet.vtk --markup-member 7001_TOF/Data/newVesNet_Name.mrk.json --schema configs/labels/legacy41_v1.json --slicer-report artifacts/WO-016/probe/report.json --output artifacts/WO-005/20261009-0358-case7001-final`。
- 证据：final inventory/summary；case7001-final/report.json、verification.json、aligned_mask.nii.gz、paired_centerlines.npz、run_manifest与源码/版本锁快照；tests-20261009-0358-final.log。病例bundle/scene/model/mask/markup/schema与实现均留hash；患者split/seed/临床accuracy=null，无模型权重使用。
- 核查依据：[Slicer坐标说明](https://slicer.readthedocs.io/en/latest/user_guide/coordinate_systems.html)、[NRRD格式](https://teem.sourceforge.net/nrrd/format.html)、[Slicer线性transform官方实现](https://raw.githubusercontent.com/Slicer/Slicer/main/Libs/MRML/Core/vtkMRMLLinearTransformNode.cxx)；读取坐标约定、方向定义和XML矩阵读写相关部分。无新增方法论文查新（未到7天周期）。
- 下一步：返回WO-004阶段B做有coverage/冲突/半径敏感性的临床代理投影；先逐例配对验证，患者独立性仍待WO-007，禁止把单例/元数据成功说成全体真值或准确率提升。
