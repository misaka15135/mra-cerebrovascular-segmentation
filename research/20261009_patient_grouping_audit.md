# 患者分组证据与同内容约束审计 · 2026-10-09

已有训练标注存在；本次审计解决的是如何避免划分泄漏，而不是宣布缺训练数据。179份MRB的场景XML和选定保存TOF头中，没有检出所识别的患者/影像身份结构字段。独立患者数仍为null，不能把198资产、179场景、194约束组件写成患者数。

## 范围与证据

`artifacts/WO-017/20261009-1736-cohort/identity_metadata_review_v2.json`逐条绑定上一轮179场景SHA；读取179选定TOF的NRRD头，不重读完整影像payload。Fudan82、train77、test10、onlytof10四来源均为0份候选身份字段。SubjectHierarchy只有Level、VirtualBranch、segmentID属性，UID map为空；TOF头只有9种规范几何/编码键。普通MRML node attributes也按其独立序列化分隔符检查。

这不覆盖19个独立NIfTI的身份元数据、外部对应表、原始DICOM、所有文字材料或其他未选定影像；不证明所有地方都没有身份信息，也不证明不同内容是不同患者。保存时只登记字段名称、类别、非空性及长度，没有输出字段值或将身份值用于网络查询。

首版脚本将属性dict直接交给Counter.update，导致string/int计数错误并以exit1结束；旧脚本、失败report及15.265秒阶段记录保留，不采信首版的负面结论。v2明确只数keys，并区分IssuerOfPatientID和PatientID；18项解析/元数据/hash/不晋级检查通过。成功阶段启动PID44900、脚本PID68964及直接采样parent44900，28.156秒，采样RSS峰75,378,688字节。环境/源/config合同不变。

## 原始来源阅读

以下公开来源于2026-10-09 09:46 UTC保存，五份快照路径、完整SHA、时间及阅读层级见成功report的public_sources，不将下载全文件当全文阅读。

- [DICOM PS3.3 Patient Module](https://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_C.7.html)：2026d患者标识/姓名及临床试验主体范围节选；未读整章。PatientID需要分配方/上下文，临床试验主体编号不能脱离Sponsor/Protocol/Site等作用域直接跨库分组。
- [DICOM Issuer Macro](https://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_10.15.html)：2026d表格节选，说明分配机构/作用域应单独核实。
- [DICOM PS3.5 UID](https://dicom.nema.org/medical/dicom/current/output/chtml/part05/chapter_9.html)：2026d对象标识与不透明语义节选；不能从UID后缀猜患者编号，Study/Series/SOP UID不直接等于PatientID。
- [Slicer v5.12.4 SubjectHierarchy constants](https://raw.githubusercontent.com/Slicer/Slicer/v5.12.4/Libs/MRML/Core/vtkMRMLSubjectHierarchyConstants.h)：完整144行小header；DICOM字段/UID命名空间与层级定义。
- [Slicer v5.12.4 SubjectHierarchy node](https://raw.githubusercontent.com/Slicer/Slicer/v5.12.4/Libs/MRML/Core/vtkMRMLSubjectHierarchyNode.cxx)：constants/item-ID注释及ReadXMLAttributes/WriteXML约385–570行节选，未读整个3551行文件。层级map用`|`分记录、首个`^`分key/value；普通node属性用`;`和首个`:`。value内的姓名分量分隔符须保留；递增scene item ID是场景引用，不是临床身份。

这五份来源用于解析与身份口径，没有医学模型、类别精度或显存基准。最新标准快照不认证历史导出时的软件/标准版本。本轮没有完整周度查新；周度安排仍按既定日期执行。

## 划分的最小安全增量

既有四对同影像内容来源7126/7127/7128/7142继续共组，微小affine差异不解除约束。`constraint_components.py`仅在artifact内构建must-link无向图的传递闭包；198资产得到194个暂定约束组件，四个双资产组件和190个单资产组件。稳定组件key只对排序source_paths取SHA，不是患者ID，也不是影像内容hash。

19项检查覆盖A–B–C传递关系、边方向/次序、重复边、未知key、无效划分及A在train而C在test且B未分配的泄漏。所有患者group及实际split仍为null；四对标注版本保留，不合并标签。诊断guard尚未接入生产划分工具。

WO-007后续应绑定179场景审计、198来源索引、四对原内容指纹证据和传递约束组件；扩展全语料内容去重，并核实原始采集/匿名对应表的患者作用域。缺对应表时可明确登记临时工程分组用于可行性验证，但不得声称患者独立测试；不能将不同组件自动赋为不同患者。所有标签、中心线、patch、增强版本继承最终冻结组；既有test10/held-out17用途不变。

WO-017继续登记已有标注，之后按WO-007释放冻结的语义中心线/有覆盖代理训练输入。本次没有选择半径、改损失或训练模型，不能据此宣称最终准确率提升。
