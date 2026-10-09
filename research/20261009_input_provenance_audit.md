# 保存TOF版本与原始采集来源审计 · 2026-10-09

本轮确认带标注影像已经提供；需要补强的是保存影像的预处理来源与采集链路。逐个只读解析179个MRB的ZIP目录、影像NRRD头和MRML场景，补充198资产的输入来源索引。未读取全影像payload、重建原始采集或训练模型，不修改冻结corpus-v2及其历史attempt。

| 来源 | 已存影像观察 | 原始采集/处理来源的证据边界 |
| --- | --- | --- |
| Fudan82_usable · 82 MRB | 全为float `interpTOF`、方向向量长度约0.3mm；81份733×733×327、1份800×800×328 | 69场景有指向已存影像节点的CLI参数，69均含缺失输入节点；参数不是执行日志 |
| 旧train · 77 MRB | 全为float `interpTOF`、约0.3mm；76份733×733×327、1份800×800×328 | 没有发现指向已存TOF节点的重采样CLI参数；不能从Fudan参数外推全部train配方 |
| 旧test · 10 MRB | `TOF.nrrd`：6 short/4 unsigned short；面内约0.34375–0.4688mm、层间约0.50333–0.8mm，六种shape | 名称、类型与各向异性本身不能认证采集原始性；保持test隔离，不按其网格调参 |
| onlytof · 10 MRB | `TOF_isotropic`、unsigned short、668×768×301，约0.29944mm | 2场景有linear保存参数且输入节点缺失；不能据此认定所有10份相同配方 |
| onlytof · 19 NIfTI | 本轮只登记standalone来源未追溯 | 不重复已有几何审核或读取payload；无新增命名参考/原始采集声明 |

这些是资产计数和头部观察，不是159个独立训练患者或已验证扫描仪域。上述179影像场景均未观察到附着parent transform；本轮头部affine仍显式标为local RAS、未应用父变换，实际配对继续由既有完整空间后端验收。

7001 MRML中143个节点记录 `hamming`、0.3/0.3/0.3及输出interpTOF节点，输入 `vtkMRMLScalarVolumeNode1` 已不在场景中。143是保存参数节点数，不能写成143次执行或确定当前float payload的生成过程。7011场景没有相应重采样记录，当前ScalarVolumeNode1为T1W；不同场景重复ID也不能补接历史输入。全Fudan保存的6906条hamming/24条linear、onlytof保存的6条linear只是参数计数；实际执行状态、采集输入、转换顺序、verified_kernel仍为null/false。

独立公开证据读自[官方v5.12.4参数XML](https://raw.githubusercontent.com/Slicer/Slicer/v5.12.4/Modules/CLI/ResampleScalarVolume/ResampleScalarVolume.xml)全文及[同版本C++实现](https://raw.githubusercontent.com/Slicer/Slicer/v5.12.4/Modules/CLI/ResampleScalarVolume/ResampleScalarVolume.cxx)63–181行选段：该模块在物理空间按identity transform采样；hamming分支使用radius3的windowed sinc，保留输入origin/direction并按spacing计算size；模板输入输出PixelType相同。当前版本说明可帮助解释参数名称，不能认证历史Slicer版本、成功运行、float转换来源或恢复缺失采集图像。没有编译或运行此模块、复制其实现到src。

[官方Volumes说明](https://slicer.readthedocs.io/en/latest/user_guide/modules/volumes.html)的概览及信息/显示控件选段区分空间网格与显示插值；勾选显示Interpolate不能证明已存影像的生成kernel。[短重采样说明](https://slicer.readthedocs.io/en/latest/user_guide/modules/resamplescalarvolume.html)说明强度插值与标签最近邻的用途。两个文档web工具读取成功、本地urllib快照403，失败及阅读层级保留；固定v5.12.4 XML/C++两快照SHA已存，最新网页不冒称同版本历史行为。没有新增全量论文查新或阅读全文声明。

证据为`artifacts/WO-017/20261009-1544-cohort/provenance_review.json`及`input_provenance_index.json`：179场景/头、四个包完整SHA样本、5解析防误判合成用例，共9审计检查及4索引检查通过。`provenance_geometry_review.json`另外184项检查绑定179头的shape/完整local affine/方向长度，四份场景与细节快照、两个公开源码快照及脚本hash。初始textual header检查仅覆盖type/space/encoding，补充复核没有把它冒称全部几何字段比较。阶段启动PID72788、脚本自报PID66776，12.453秒、采样RSS峰约74MiB、600秒/8GiB预算；未重新对已处理病例投影或扫描全影像指纹。

Fudan82_usable与Data0713_116两个输入树共198个文件，按后缀为179 MRB/19 NIfTI；未识别单独`.dcm`/`.ima`/DICOMDIR，也未在所审ZIP发现这些名称。此范围不能排除其他文件夹、无扩展名DICOM或其他命名的原始采集资料。正确结论是“本次已审核输入尚未建立原始采集到interp的可复现关系”，不是“没有训练数据”或“全项目确定缺所有原始图像”。

自主决定DEC-024：既有训练主线仍使用已审核保存网格和明确监督范围；WO-007冻结清单同时绑定本来源补充，WO-006的7001实测继续称interp输入工程闭环。任何新模型预处理另记输入/输出affine、spacing、插值、强度归一化、逆映射及hash，避免隐含双重重采样或把“native”误写成采集原始。不能依据test的spacing选计划；WO-007按患者/内容绑组后在开发数据选配置并报告来源分层限制。

最小后续对照：WO-012用同一已存输入、监督/患者划分/骨干/seed，比较保留保存网格与开发集决定的model-grid处理，记录细支支持、unknown/冲突/排除、资源及病例语义指标；这属于保存影像的重采样策略消融。原采集/已插值的配对对照另需实际配对原文件、可靠对应关系和完整处理日志后才开展，不通过降采样interp制造所谓raw。采集追溯缺口限制原始输入端到端迁移与WO-014的独立宣称，不把它扩大成所有既有曲线/弱监督训练都不可推进。
