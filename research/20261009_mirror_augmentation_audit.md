# 命名血管的左右镜像合同核查 · 2026-10-09

本轮为后续WO-009对称路线、WO-010影像融合、WO-012体素基线准备增强合同；没有训练、转换临床影像或修改冻结数据实现。默认训练镜像与推理mirror TTA关闭，是否引入正确镜像由同预算消融决定。

## 实际阅读与来源

完整读取[官方固定提交NoMirroring变体](https://raw.githubusercontent.com/NIC-VICOROB/CoW-multiclass-segmentation-TopCoW24/e47cc66e9211d3dab8400ffac599c3523d0f08d9/nnUNet/nnunetv2/training/nnUNetTrainer/variants/data_augmentation/nnUNetTrainerNoMirroring.py)这一小文件，并读取本机batchgeneratorsv2 0.3.6 MirrorTransform的image/segmentation方法。官方代码设置mirror_axes及inference_allowed_mirroring_axes为None；OnlyMirror01变体给出数组轴编号，不能凭编号认定为患者左右轴。该证据不证明挑战中所有实验实际采用这些变体。

本机MirrorTransform直接torch.flip影像和分割，不交换解剖类别数字。它不带本项目左右类别或RAS患者轴知识。阅读层级为选定官方代码及本机方法，不是论文全文或训练复现；本次没有升级依赖、下载模型、复制实现进src或重复每周完整查新。

源快照与SHA：artifacts/WO-017/20261009-1243-cohort/research/source_manifest.json。官方commit e47cc66e9211d3dab8400ffac599c3523d0f08d9，NoMirroring文件SHA 163573ea729e451b2e7b070c07e6170802f67c43a5ecdad39a456a1622fc6b6a；本机transform SHA 9e9ee0858302f1973cb4eb7e841957fd7f9d99264c6e2dbf5f2be8989bd3330d。自定义源码许可缺口仍保留，未据nnUNet子目录许可外推。

## 14项合成检查及含义

使用现有legacy41字典，枚举17组明确L/R名称对应，验证legacy数字置换及40模型通道置换各自两次复原、0/-100不变；RA1的legacy23与模型index21分开。RSAT、OTS、grid及未知999进入明确拒绝，不能当合法积极镜像监督。7个未配对名字仅保留字典名（ACOMM/BA/ICV/ISS/OTS/RSAT/SS），不宣称它们均为中线或推断临床含义。

实际调用本机MirrorTransform证明普通flip保留数字而不换左右；合成LA1积极镜像后明确置为RA1，两次flip+swap还原全部体素。被动数组重排使用A'=A F后完整患者坐标与解剖名不变，不能同时交换左右名。积极RAS镜像定义x'=2c-x，需要改变物理结构及左右语义；c=12mm只为合成fixture，不是患者阈值。30度斜切及0.3/0.6/1.2mm非等距例验证数组轴flip与患者RAS左右反射不同。

14检查全部通过，进程40284，9.109秒、采样RSS峰361361408字节；600秒/8GiB预算。脚本、命令、源码SHA、schema/sourceManifest SHA及结果在同一artifact：mirror_contract_probe.py、mirror_process.json、mirror_stage/process.json、mirror_contract_review.json。该探针没有成为生产resampler，通道置换可逆也不证明罕见/未配对类别具有可镜像的临床语义。

## 下一最小消融与验收

依赖WO-007冻结后，先在同一split/backbone/seed/预算建立无镜像基线。第二配置只在完整RAS积极镜像、物理重采样、明确类别置换、target/coverage/conflict/excluded同步及未知哨兵验证后启用。所有概率TTA还需逆空间映射和逆通道置换；普通空间unflip不足。候选评价包括左右混淆、少见类、分支命名与覆盖，不按训练loss或代理Dice直接断言临床提升。

WO-009的对称几何路线不能自行视为数据增强已验证；WO-010/012必须共享同一合同。被动重排与积极增强需在run_manifest分开命名，parent/affine记录完整。现有冻结registry、半径和历史负结果不改，mirror_augmentation_ready=false，training_ready=false，clinical_accuracy=null。
