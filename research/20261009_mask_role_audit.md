# 掩码角色与裁剪表示核查 · 2026-10-09

WO-017第十三增量：冻结v2接续20主候选，520个NIfTI/40个mask完整回读及90项检查通过；累计160主候选unreviewed、17 pending（test8/onlytof9），Fudan和旧train主候选工程转换完成。内容索引86/179（44旧重验、42新解码），93 MRB pending、19 NIfTI后端未实现；17项增量核验通过，4个同内容约束组。两歧义scene四mask已完整比较，2对二值整数裁剪alias；8实际检查与9项保护测试通过，冻结选择器未改。329版本/198资产输入绑定清单完成，alternative保持未核验。无新训练或准确率。证据artifacts/WO-017/20261009-2036-cohort/completion_evidence.json。

本轮在冻结主候选/内容复核之后串行完整读取两份歧义scene的四个掩码。一个是Segmentation节点的单层LabelValue1，另一个是Volume节点TOFSegScalar；整数裁剪关系由完整RAS affine计算，与保存ExtentOffset一致。这个offset相对所比ScalarVolume网格，不自动是非等距原存TOF影像索引；不在已有affine origin上重复加偏移。

比较采用Segmentation声明LabelValue1，分别记录ScalarVolume是否仅0/1、正支持是否一致、裁剪内部差异及裁剪外额外前景；相同正支持而非二值强度不被认作categorical alias。9项合成检查覆盖该区别、丢失单体素、额外前景、非法crop、多层和浮点输入拒绝。实际检查不意味着专家真值或新精度。

- Data0713_116/label_data4tst/1000002772_TOF_TOF.mrb：{"segmentation_positive_voxels": 261952, "scalar_positive_voxels": 261952, "mismatch_inside_crop": 0, "scalar_positive_outside_crop": 0, "scalar_values_binary_0_1": true, "binary_masks_exact_physical_alias": true, "positive_support_exact_alias": true, "scalar_distinct_values": [0, 1], "meaning": "Stored-mask equivalence diagnostic only; not anatomical or segmentation accuracy"}；crop=[52, 50, 2]。
- Data0713_116/label_data4tst/640034504_TOF_TOF.mrb：{"segmentation_positive_voxels": 414626, "scalar_positive_voxels": 414626, "mismatch_inside_crop": 0, "scalar_positive_outside_crop": 0, "scalar_values_binary_0_1": true, "binary_masks_exact_physical_alias": true, "positive_support_exact_alias": true, "scalar_distinct_values": [0, 1], "meaning": "Stored-mask equivalence diagnostic only; not anatomical or segmentation accuracy"}；crop=[53, 15, 0]。

两例仍保留冻结v2角色歧义。未靠文件名或通用Tissue术语指定临床真值，也未选择最佳强度阈值。后续若选择单个表示，须新证据绑定角色合同/输出版本，旧registry历史不重写；不能因此统一阻塞其他主候选监督登记。

官方格式说明把空间维度与重叠分层分开，Segment的Layer和LabelValue联合确定存储位置，ExtentOffset是文件extent信息；官方提取说明提醒名称不足以稳定识别语义。这里只读上述格式字段与术语提取节选，不把完整页面下载当阅读全文。两个当前掩码的默认名称1/通用Tissue没有提供专家血管解剖认证。

329版本输入清单绑定198资产、179 MRB当前包SHA和live成员信息；主候选按冻结规则登记，未选alternative仍未进行geometry/anchor/projection核验。输入绑定清单不是完成验收，不改变WO-017/007依赖或training_ready。

原始来源：
- [NRRD Image data/Common fields/Segment custom fields paragraphs; not entire surface-file section](https://slicer.readthedocs.io/en/latest/developer_guide/modules/segmentations.html)；直接文档下载403，官方仓库快照SHA 67b75a8dd5acffd1598fb613f47eeedd870fc6c1671ec850bbd85fa16b288ab5。在线latest/main与安装5.12.4分别登记，未升级环境。
- [Use segmentation files outside Slicer/extract standard terminology excerpts; not full script repository](https://slicer.readthedocs.io/en/latest/developer_guide/script_repository/segmentations.html)；直接文档下载403，官方仓库快照SHA 96ff2c11fbd985a7ad679671bb0e56b9d832f41c193530de058138d30c433ab6。在线latest/main与安装5.12.4分别登记，未升级环境。

两个实际保存头使用旧字段Segmentation_MasterRepresentation=Binary labelmap，当前SourceRepresentation字段未给出。role_format_metadata.json显式登记旧/新字段及源SHA，不把字段改名差异当无分割数据；若未来两字段同时存在而冲突，应拒绝猜测。头证据不重复读取完整像素，已与实际比较的sourceSHA绑定。

下一合同的角色选择在实际payload比较之前已登记role_policy_precommit.json：这两份歧义输入优先唯一的单层Binary Segmentation表示，ScalarVolume作为保留对照；须再绑定源SHA/成员/parent与配对排除规则，遇多层、非二值或多候选拒绝猜测。旧QC的find_vessel_segmentation/scan_case只提供格式优先的来源证据，其first-hit文件查找不能直接照搬，也不是专家真值/训练器复现。源码SHA 365a3cc3ff1e174c2db460180b5ae048bf634c66886a6d578ae02c7177fa45bf，选段读取层级见legacy_role_source_review.json。该设计没有在test覆盖率或差异结果中挑阈值，没有实施到冻结v2。
