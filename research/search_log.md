# 检索记录

## 2026-10-09 · 首轮

查询方向：MRA/cerebral artery anatomical labeling 2025 2026；TopCoW/TopBrain 2024–2026；topology-aware multiclass CoW segmentation；nnU-Net residual encoder presets；clDice/cbDice/NexToU；SAM-Med3D；官方PyTorch安装；官方Slicer下载；Codex小时调度。

已实际打开：Chen2020 arXiv摘要；nnU-Net官方仓库及ResEnc说明；clDice CVF摘要；cbDice/NexToU官方仓库；CoW2026论文出版页检索内容及官方仓库；AC2RUNet arXiv摘要；不确定性命名arXiv摘要；TopCoW v5摘要；TopBrain2.0组织方Zenodo提案；SAM-Med3D仓库；PyTorch/Slicer/自动任务官方文档。

访问限制：TopBrain2025/2026 Grand-Challenge页面、medRxiv总结直接打开403。搜索能够返回组织方摘要，但不能声称已阅读全文或下载训练集；下一轮优先读Zenodo数据卡/官方评价代码，并核验许可证、模态类别与患者重叠。旧MRA_MajorProject公开git查询Repository not found。

下一轮WO-015：先深读2026拓扑多类CoW代码和AC2RUNet实验设置；核查TopBrain2.0实际数据/评测发布；提取输入是否人工、类别对应、训练预算、对照骨干、患者划分和空间处理。后续按发现新建最小消融工单，避免仅重复论文列表。

调研回看周期：每7天完整查新一次；小时推进仅在当前工单需要来源核查或主线阻塞时增量检索。新发表资料只作候选，未复現不当成本项目效果。

## 2026-10-09 06时 · WO-006定向接口核查

为缺失自定义trainer的推理适配，读取已安装nnunetv2 2.6.2中官方模型加载、manual_initialization、单例numpy预测及SimpleITKIO相关源码段；并打开[官方v2.6.2推理源码](https://raw.githubusercontent.com/MIC-DKFZ/nnUNet/v2.6.2/nnunetv2/inference/predict_from_raw_data.py)、[官方使用说明](https://raw.githubusercontent.com/MIC-DKFZ/nnUNet/master/documentation/how_to_use_nnunet.md)。阅读层级为推理接口/配置约束的源代码段与说明，未读新论文。版本执行以本机锁定2.6.2为准。猜测旧manual_training_and_inference.md链接404，没有将该链接作证据。工程动作是严格架构适配和原reader轴顺序核验，性能效果仍未知，未开展全量查新或将master文档变化当成本机升级。

## 2026-10-09 · WO-017数据格式核查

定向阅读[官方Slicer .seg.nrrd规格](https://slicer.readthedocs.io/en/latest/developer_guide/modules/segmentations.html)Image data/Metadata段，核对层轴、空单体素、reference extent offset和LabelValue。用于约束mask/影像网格解析；实际两例重采样差异仍须工程验证，不从文档推断其临床标签正确性。未阅读新论文，没有重复全量查新。

## 2026-10-09 08时 · WO-017最近邻网格合同

定向读取[SimpleITK ResampleImageFilter官方说明](https://simpleitk.org/doxygen/latest/html/classitk_1_1simple_1_1ResampleImageFilter.html)Detailed Description段：离散类别适用nearest neighbor，默认域外值与输出spacing/origin/direction需明确。阅读层级是官方接口说明而非论文全文；工程推断是四个代理字段必须使用同一源索引，并保留域外未知。新增独立物理坐标枚举与SimpleITK交叉验证，包含非整数origin、非等距spacing和半体素边界。该资料不证明病例标签正确性，也不保证重采样拓扑保持；未重复每周完整查新。

## 2026-10-09 09时 · WO-017缓存与NIfTI回读

定向读取[NiBabel官方NIfTI说明](https://nipy.org/nibabel/nifti_images.html)affines/sform章节：完整affine映射至RAS+、sform需非零code；未将网站开发版当本机包升级。本轮继续用既有毫米单位/coded sform保存函数，并对新增native/image binary mask完整payload回读。缓存复用绑定历史执行快照、源/geometry/schema/投影规则和所有字段SHA，不把新输出快照冒称旧投影的执行版本。阅读层级为官方格式/API说明段，未阅读新论文，未重复全量查新；不推断专家真值。

## 2026-10-09 10时 · WO-017期间TopCoW实现定向核查

实际读取[官方代码固定提交](https://github.com/NIC-VICOROB/CoW-multiclass-segmentation-TopCoW24/tree/e47cc66e9211d3dab8400ffac599c3523d0f08d9)选定11文件与静态AST，commit/tree另用官方API核对；网页目录抓取受限，raw/API读取成功。未阅读全文/复现/读完整容器，没有模型下载或临床上传。证据source_manifest.json在artifacts/WO-017/20261009-1041-cohort/research，研究卡见20261009_topcow_code_audit.md。提交dataset/plans声明13CoW类+背景、单MRA、numTraining125、patch64×192×160/batch2；不等于验证125独立患者或本机显存预算。compound forward没接ignore/loss_mask、骨架从seg>0生成、后处理体素距离填充/桥接/删支及入口静态接口不一致，构成稀疏代理迁移的验证需求。WO-012 masked DiceCE先行，WO-013同预算拓扑/局部修复消融；依赖未解除，不报告新精度。nnUNet子目录Apache许可不自动外推自定义src或数据；实际许可缺口保留。没有重复每周全量查新。

## 2026-10-09 11时 · WO-017完整影像指纹与泄漏候选

定向读取[NRRD官方规格](https://teem.sourceforge.net/nrrd/format.html)的axis ordering、encoding/endian及[官方pynrrd读取API](https://pynrrd.readthedocs.io/en/stable/reference/reading.html)的header、attached data与F-order说明；本机pynrrd1.1.3，未升级。阅读层级为格式/API段，不是新模型论文/全文，未重复每周查新。流式解压完整payload SHA同时检查type/endian/shape与MRML parent完整affine，7项合成检查与8真实影像byte数审计；精确同影像用于防泄漏，非匹配不证明患者独立，标注版本差异不自动选真值。来源资料不证明临床标签准确率；结果与SHA见artifacts/WO-017/20261009-1142-cohort/duplicate_images/report.json。

## 2026-10-09 12时 · 命名类别镜像核查

完整读取官方固定提交NoMirroring小文件与本机batchgeneratorsv2 0.3.6镜像方法；原始来源链接/SHA/范围见research/20261009_mirror_augmentation_audit.md。14项合成合同检查通过：普通flip不换类，被动重排与积极RAS镜像不同，斜切数组轴不是患者左右轴。该选段阅读不证明官方所有训练设置，也不是论文全文；未升级环境或重复每周查新。默认为关闭镜像及mirror TTA，后续WO-009/010/012同预算消融须完整物理和类别逆映射。未进行临床影像增强或训练。

## 2026-10-09 13时 · 稀疏loss与空batch核查

读取PyTorch2.3官方CE整数/ignore公式及本机nnunet2.6.2 loss选段，21项合成映射/零梯度/空输入/Dice分母核验通过。AdamW文档网页访问Internal Error，改读官方v2.3.1源码算法和single-tensor选段及本机源码，3标量optimizer检查通过；阅读层级/SHA/出处更正在research/20261009_masked_loss_audit.md及source_review。空batch不能只返回0后继续optimizer.step；旧model0为ACOMM，不按背景忽略。未训练、升级依赖或重复每周查新，生产AMP/DDP/deep-supervision待验收。

## 2026-10-09 14时 · 深监督稀疏标签合同

本机batchgenerators0.3.6 transform/nnunet2.6.2 wrapper小文件全读，trainer权重/scale选段；PyTorch2.3 interpolate网页Internal Error，改读官方v2.3.1 functional interpolate说明及本机说明。22项合成检查包含nearest-exact细支相位、排除标记遗漏、分类线性插值、保守整数块合同和zip不等长；来源/SHA/范围见20261009_deep_supervision_audit.md。第一弱监督体素baseline规划全分辨率loss，深监督同骨干并记录aux成本后独立消融。未阅读全文或训练、未升级/重复周查新，不由合成结果断言临床提升。

## 2026-10-09 · 输入来源与重采样模块定向核查

只读179 MRB场景/TOF头、四包SHA样本及198来源补充；固定Slicer v5.12.4参数XML全文、C++63–181行选段，官方Volumes概览/信息/显示选段及短Resample文档，未编译/运行模块、未全文论文或重复周查新。两网页web工具可读、urllib下载403；固定XML/C++下载成功并存SHA，失败/阅读层级见artifacts/WO-017/20261009-1544-cohort/provenance_review.json。采集输入与kernel不因场景参数而认证；DEC-024对应WO-007来源冻结及WO-012同已存输入的model-grid消融，真实raw对照等待可对应采集来源。


## 2026-10-11 · outcome-v2定向核查

查询3D U-Net learning dense volumetric segmentation sparse annotation arxiv；打开原作者arXiv:1606.06650摘要（https://arxiv.org/abs/1606.06650），仅摘要阅读。新双头路线为自主假设，不借肾脏实验分数论证MRA命名。补LIT-015。不是全量每周查新，完整查新仍2026-10-16。
调度核查官方https://developers.openai.com/codex/app/automations（重定向https://learn.chatgpt.com/docs/automations?surface=app），用于更新现有mra任务，不创建重复调度。无研究数据上传。
