# outcome-v2 模型与实验接口（2026-10-11已实现首模型与实际短训）

## 首个独立实现

原生TOF → 强度规范化/分块 → 轻量3D U-Net共享编码器 → 血管二类头 + 解剖语义头 → 滑窗融合 → 原网格NIfTI与不确定图。
推理入口只接影像及其完整物理坐标；参考mask、参考中心线和人工提示仅用于训练/评价，不能作自动推理输入或由参考mask裁ROI。
首版单影像通道、全分辨率监督、batch1、64³ patch、基础通道16；用实际资源探针决定能否增到96³。8GB GPU目标分配峰值≤6GiB；这是假设预算，不是已测性能。

## 监督与类别

复用已冻结默认曲线版本和image-grid二值参考mask；该mask/曲线仍是未经本轮专家审核的存量参考。
血管头BCE+Dice对可用二值参考训练；解剖头masked CE仅在coverage & !conflict & !excluded且支持类上计算。语义全空batch跳过语义头optimizer影响；若两任务都无有效监督，跳过整个optimizer/scheduler step。
首版代理半径预先取0.6mm，作为折中覆盖的工程起点，不由历史test成绩选取；半径改变只在后续单因素开发消融。
新模型输出类表由WO-020冻结：规范支持类以原legacy ID保持可追溯；train index为新的显式连续表，不能把旧model0=ACOMM误当背景。OTS等不支持类、冲突与排除不参与语义loss。RSAT保留原意义/复核标志，不自主改名。unknown不作为背景负监督。
背景0只在最终导出非预测血管位置使用；语义未确定用独立unknown值（建议uint16 65535，最终由输入合同冻结），同时导出二值mask/confidence。为避免拒绝制造假提升，既报不拒绝argmax成绩，又报拒绝后precision/coverage；参照血管被漏分、拒绝或预测背景均作为端到端命名错误。
初始镜像/弹性/TTA/深监督关闭；强度增强可启用。旋转与左右增强另有空间/类别合同测试后才进入开发消融。

## 数据合同

范围：artifacts/WO-017/20261010-1524-role-freeze/scope_v2/frozen_initial_scope.json。
开发提案：artifacts/WO-007/20261010-1524-grouping/proposal_v3/partition_proposal.json。
策略：configs/splits/engineering_proposal_v1.json；用既有load_partition验证输入绑定。
首轮58 train/15 validation，仅临时约束组工程开发。Fudan82及4关联train别名86资产继续隔离；test10只回归，10 onlytof MRB暂不分配，19无命名NIfTI不加入语义监督。
不因历史路线变参考而把披露样本改称独立测试。患者身份未认证不阻塞该73例工程训练，但限制最终独立结论。
既有scope/partition的training_ready=false是历史提案状态，保持原字节；WO-021另签工程协议，绑定其SHA与WO-020新manifest/classmap，实现工程训练放行，不直接把旧字段改true。
保存输入179份MRB中159份为interp保存体积；不能称全部原始采集DICOM。首轮由本地保存TOF开始，真实原采集网格目标另列来源差异。

## 消费与输出

WO-020输出可消费的training_manifest.json、classmap.json、训练/验证case_id及约束group、image/mask/proxy字段路径与SHA、shape/affine/spacing/coverage、exclude理由、patch采样入口及最小两例探针。
WO-021读取这些合同并生成engineering_protocol.json；指标实现可以在WO-020进行中独立开发，最终绑定在WO-020验收后完成。
WO-022训练/推理API仅认该manifest+protocol；WO-023交付checkpoint、全自动原网格输出、逐case/类/约束组结果、完整run_manifest。
单例归一化只读该影像强度，不读标签；全局类权重/统计仅训练集。采样不能仅围绕真值命名点，须包含有命名血管、无命名血管和随机位置，记录比例及监督有效率。
源缓存按case/version独立目录，只提取所用73例与小试验所需影像；不重跑178例投影或全量alternative。
