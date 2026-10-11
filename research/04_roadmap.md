# 优化路线与阶段门槛

目标是提高最终三维语义准确率。主线采用数据与空间审计、段级结构建模、局部影像证据和可靠回填；并用直接多类体素网络检验图路线是否值得保留。此为2026-10-09初始决策，可依验证证据修订。

## 1. 推进阶段

| 阶段 | 工作 | 交付/门槛 | 工单 |
| --- | --- | --- | --- |
| S0 接手 | 文件/报告/数据审计、环境、研究系统 | 所有历史结论标出处，依赖/GPU核验，工单可认领，每小时任务创建 | 000、001、002 |
| S1 可信数据 | MRB角色解析、重复患者、统一名称、空间转换、逐病例覆盖与排除 | 可重复manifest、label字典、cropped mask对齐、RAS/LPS/transform验证、冻结语料状态清单 | 003、004、005、017 |
| S2 基线与指标 | 六月工程基线；取得十月基线或明确新建段级基线 | 从原始TOF输出语义体积；冻结患者开发/测试协议；不声称缺材料的复现成功 | 006、007、008 |
| S3 高价值优化 | A2对称路线、影像图融合、连接真实性；并行研究多类体素对照 | 相同输入、单因素消融、验证收益/伤害表 | 009、010、011、012 |
| S4 分割接口 | 对比clDice/cbDice、局部拓扑修复 | 假桥/断裂与命名收益联合验证 | 013 |
| S5 独立验证 | 外层CV、来源分层/跨域、资源与复核 | 配对病例CI、密集区域语义指标、全自动输出和失败范围 | 014 |
| 持续调研 | 新论文/代码/官方benchmark，及时改变有证据的优先级 | 文献卡、最小可证伪实验；每周一次完整路线复核 | 015 |

每小时是一轮有界工作，不意味着每小时完成训练或每小时提升准确率。先读取正在运行的实验，以日志/checkpoint推进；不重复启动。

2026-10-09进度：004/005完成7001空间与代理投影工程试点；006通过严格plans架构适配跑完真实MRB影像→分割→图→命名→体素，原trainer等价性和临床精度仍未知。下一优先017承接其余语料逐病例核验。9条密采样越出参考mask曲线被登记并排除正监督，不自动判成人工错误。007须等待017冻结清单再结合患者去重制定评价范围；半径敏感性只能作工程描述，开发集选择与冻结另行记录。不能把单例覆盖或旧全填充预测直接当全量训练标签。

017首轮已登记198资产/329版本并验证2例：7002物理整数crop通过但少量参考点在mask外；PDH5T非整数重采样改变mask计数与曲线采样，两例尚无proxy。下一工程门槛为独立验证原mask网格代理投影与多掩码categorical转换，将几何配对和标注覆盖分开。保留严格拒绝历史与review状态，未选择新阈值。

## 2. 首批实验矩阵

| ID | 对比 | 解答问题 | 前置 |
| --- | --- | --- | --- |
| EXP-001 | 旧M2→M4合成烟雾测试 | 依赖/旧权重/输出接口是否可运行 | 001 |
| EXP-002 | 原始端到端旧基线/可验证推理适配 | 真实数据的工程闭环是否成立 | 005、006（7001适配工程闭环已通过，无精度结论） |
| EXP-003 | spacing坐标/完整affine，voxel NN/组件内mm传播 | 系统误差是否先于换模型 | 005、007 |
| EXP-004 | 段级SAGE局部Top-1/联合路线 | 正确候选在Top-5时能否可靠选择 | 008、009 |
| EXP-005 | 几何图/局部TOF+几何图 | 影像信息能否降低P1/P2/SCA与桥误判 | 010 |
| EXP-006 | 双通道稀疏监督体素baseline/图路线 | 体素直接预测能否改善标签边界和远端 | 012 |
| EXP-007 | 同骨干DiceCE/clDice/cbDice | 拓扑分割收益是否真正传到最终命名 | 013 |
| EXP-008 | 验证胜出方案外层CV与独立域 | 提升是否可推广而非开发过拟合 | 014 |
| EXP-009 | 7001单例0.3/0.6/1.0mm代理覆盖与排除 | 投影合同能否保留未知与冲突；不选择最佳半径 | 004、005（工程试点已完成） |
| EXP-010 | 全语料registry与两种场景严格空间门槛 | 单例假设能否迁移、区分覆盖与重采样问题 | 017（2例负结果已登记，尚无新覆盖） |

## 3. 本机资源策略

8GB显存先跑单例推理与段图模型；新3D网络先缩小patch和batch、混合精度、单GPU、Windows workers=0/受控小值，做显存实测。建议规划约6GB目标，为系统显示留余量。官方ResEncM的9～11GB标准配置需要重新规划；不把缩小后的实验冒充同预算标准结果。

全体MRB带模板、变换和重复颜色表，全部解压会浪费百GB。先只列目录/读小头和命名，按病例懒提取必要影像、血管分割和曲线；已存在派生缓存必须以源hash命名。D盘需始终保留至少30GiB工作余量；不足时选择减少缓存，不能删除原数据。

不自动购置云GPU或开展重型基础模型预训练。若本机计划调整仍不可运行，记录具体OOM和可行替代：更小网络/patch、CPU预处理、冻结encoder；大规模训练留下可迁移配置与工单。

## 4. 协作边界

数据角色维护 `src/mra/data/`、manifest和标签；几何角色维护 `src/mra/geometry/`；模型角色维护 `src/mra/models/`；解码角色维护 `src/mra/decoding/`；评价角色维护 `src/mra/evaluation/` 与统计协议；研究角色维护literature和路线决策。角色是将来多人/Agent的分工，不是已经创建的代理。

共享输入输出合同先于模型：患者LPS/RAS坐标、polyline、段与junction关系、标签覆盖、Top-K候选及校准信息、体素mask+affine、run_manifest。每个工单只写自己的输出路径，通过测试/审核再进入主线；由协调者持锁更新状态。

2026-10-09第二增量：017原mask投影/四字段nearest转换通过54项测试与7002/PDH5T实际试点，48个代理字段已回读；PDH5T完整mask与SimpleITK一致。此为工程数据处理，未复核、未选半径、未训练。下一门槛是新版本接入corpus registry、导出binary mask及逐版本全量登记，不能以2例代替198资产/329版本冻结清单。

2026-10-09第三增量：017已接入冻结corpus-v2与native-grid-v1.1二值mask输出。已有2例按原执行版本引用、新增7003/7011各26文件，4主候选unreviewed，173待处理；61测试、12项登记/溯源/二值mask核验通过。下一步直接接续v2待处理，再登记alternative和歧义资产，尚不满足007冻结门槛。

2026-10-09第五增量：017累计20主候选proxy未复核、157待处理；四组同名影像审计得4对同影像内容候选（2对物理矩阵精确相同），作为007泄漏绑组证据，不认定患者独立数。已有训练标注可用；弱监督训练范围验收见05_data_readiness.md，无需先补齐全部人工密集多类真值。017仍需完成剩余状态清单，未提前解除训练依赖。

2026-10-09第六增量：WO-017第六增量：冻结v2接续16主候选，selected={'proxy_generated_unreviewed': 16}，新增416个NIfTI；累计36主候选unreviewed、141 pending；74项最终核验通过，保留2角色歧义/19无语义参考及原4组同内容泄漏约束。14项命名左右镜像合成检查通过，默认关闭镜像增强/TTA，研究依据见research/20261009_mirror_augmentation_audit.md；没有生产增强、训练或新准确率。证据artifacts/WO-017/20261009-1243-cohort/completion_evidence.json。

2026-10-09第七增量：WO-017第七增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计56主候选unreviewed、121 pending；90项最终核验通过，保留2角色歧义/19无语义参考与4组原同内容泄漏约束。21项masked标签/梯度/空输入检查、3项空optimizer检查通过，旧model0=ACOMM及全空batch跳过更新要求已记录DEC-022，尚未接入生产。研究依据research/20261009_masked_loss_audit.md，证据artifacts/WO-017/20261009-1344-cohort/completion_evidence.json；未训练或产生新准确率。

2026-10-09第八增量：WO-017第八增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计76主候选unreviewed、101 pending；90项最终核验通过，保留2角色歧义/19无语义参考与4组原同内容泄漏约束。22项深监督/代表点/排除/多head合同合成检查通过，首个弱监督体素baseline拟只用全分辨率loss，深监督另作有预算记录的消融；DEC-023、research/20261009_deep_supervision_audit.md。证据artifacts/WO-017/20261009-1444-cohort/completion_evidence.json；未接入生产增强/损失或训练，无新准确率。

2026-10-09第九增量：WO-017第九增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计96主候选unreviewed、81 pending；90项最终核验通过，保留2角色歧义/19无语义参考与4组同内容拆分约束。179 MRB场景/TOF头来源审计、198资产补充索引完成：159份interp保存影像，采集原始性/实际kernel仍未认证；9审计/4索引/184头及hash补充检查通过。DEC-024、research/20261009_input_provenance_audit.md；证据artifacts/WO-017/20261009-1544-cohort/completion_evidence.json。既有训练数据存在，未训练或产生新准确率。
原采集与保存网格分开验收：WO-006已有实测为interp输入工程闭环。WO-007须绑定198来源索引并冻结内容/患者组；WO-012的保存网格/model-grid处理对照使用同一已存影像、同监督/划分/骨干/seed，配置只由开发数据决定。真实raw/interp对照另需可对应采集原文件，不能降采样interp冒称raw；这不统一阻塞已有曲线/弱监督训练，具体消融见来源审计与DEC-024。

2026-10-09第十增量：WO-017第十增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计116主候选unreviewed、61 pending；90项最终核验通过，保留2角色歧义/19无语义参考与4组同内容拆分约束。179 MRB场景/TOF头身份元数据审计未检出所识别的身份字段，独立患者数仍null；18项元数据合同及19项传递约束检查通过。198资产形成194暂定约束组件，不是194患者，未赋split或合并标注；DEC-025、research/20261009_patient_grouping_audit.md。证据artifacts/WO-017/20261009-1736-cohort/completion_evidence.json；已有训练数据存在，未训练或产生新准确率。
WO-007接入must-link传递闭包守卫并扩展全语料影像内容去重；临床患者作用域/匿名对应关系未核实前，不同文件或约束组件不自动成为不同患者。元数据审计只覆盖所选179场景/TOF头，不是所有材料全局身份缺失证明。保留test10/held-out17回归用途、版本独立与已有监督可用性。

2026-10-09第十一增量：WO-017第十一增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计136主候选unreviewed、41 pending，90项最终核验通过。完整体素指纹索引20/179（8旧缓存经包SHA重验、12新流式解码，四来源各3）；159 MRB pending、19 NIfTI内容后端未实现。CRC+size筛查只找回4对既有同内容中的2对，不能据CRC不同放行独立划分。内容审计19项/复核19项通过，3种真实标量type全数组SHA一致；4组同内容，患者数/split仍null。DEC-026、research/20261009_content_identity_audit.md；证据artifacts/WO-017/20261009-1836-cohort/completion_evidence.json。未训练或产生新准确率。
WO-007的同内容筛查不能以CRC/包hash不同为独立患者证据；完整decoded-byte/type/endian/shape指纹与患者作用域分开。内容索引可交接后续实现新版本接续：按pending选择小批量、重验缓存source/member/decoder依赖，不原样重跑本轮一次性runner。保留原四约束，NIfTI身份后端缺口不抹去既有MRB标注数据或统一阻塞其弱监督可行性。

2026-10-09第十二增量：WO-017第十二增量：冻结v2接续4份主候选，104个新增NIfTI及8个mask完整回读通过，累计140主候选unreviewed、37 pending；26项最终检查通过。内容索引从20接续到44/179份（20旧结果重验源SHA且未重解码、24新解码），135 MRB pending、19 NIfTI后端未实现；11项迁移保护和16项增量核验通过，4个同内容组保留同split约束。实际118包/冻结源未变；未训练、未选半径或拆分、无新准确率。证据artifacts/WO-017/20261009-1936-cohort/completion_evidence.json。
内容索引正常完成后以新目录/prior SHA接续；异常或预算停止保留部分索引和attempt，须人工式证据核验后显式迁移，不自动重试failed/running。研究交接见research/20261009_content_resume_audit.md。

2026-10-09第十三增量：WO-017第十三增量：冻结v2接续20主候选，520个NIfTI/40个mask完整回读及90项检查通过；累计160主候选unreviewed、17 pending（test8/onlytof9），Fudan和旧train主候选工程转换完成。内容索引86/179（44旧重验、42新解码），93 MRB pending、19 NIfTI后端未实现；17项增量核验通过，4个同内容约束组。两歧义scene四mask已完整比较，2对二值整数裁剪alias；8实际检查与9项保护测试通过，冻结选择器未改。329版本/198资产输入绑定清单完成，alternative保持未核验。无新训练或准确率。证据artifacts/WO-017/20261009-2036-cohort/completion_evidence.json。
继续17份非歧义主候选及93份内容指纹；variant输入绑定不等于全部geometry通过。两掩码角色依据见research/20261009_mask_role_audit.md，下一版本仅可在证据绑定合同中显式选择/排除，不能改冻结v2历史状态。

2026-10-10第十四增量：WO-017第十四增量：剩余17份非歧义主候选全部登记，其中16份新proxy；416个新增NIfTI及32个binary mask完整回读，77项最终核验通过。冻结v2累计176份主候选unreviewed、0 pending，保留2掩码歧义/19无语义参考。MRB内容指纹179/179完成（86旧缓存重验未重解码、93新流式解码），17项增量核验通过，4个同内容约束组；19独立NIfTI身份后端仍未实现。两歧义场景显式角色合同提案与15项拒绝保护已核验，未应用到旧registry。329版本输入清单更新，148 alternative geometry仍未核验；未训练、未选半径或split、无新准确率。证据artifacts/WO-017/20261010-1428-cohort/completion_evidence.json。 1000036398保留native_processing_requires_review：366/254996个源前景中心超出TOF视野，未重试/松门槛或生成不完整proxy；7项只读失败诊断通过。
全MRB精确内容指纹已完成。下一步落实两场景源绑定角色执行版本，处理alternative状态/排除依据并冻结交接清单；不依赖补齐全部密集专家GT才能研究弱监督，也不据不同hash认证患者独立。

LIT-014/WO-018预留vesselFM二类分割接口对照：原官方writer合成探针丢失origin/direction，默认all权重含作者评价集；先固定base/revision及上游来源、独立环境和空间回写，再在首个段级基线后测固定命名器收益。官方128³/batch8不是8GB实测，未下载权重或替换当前主线。

## 2026-10-10 · WO-017工程交接完成

WO-017工程验收完成：两例源绑定正式Segmentation在独立新版本生成52个NIfTI并全字段回读；共178份主候选代理未复核，1份视野拒绝、19份无语义参考，198资产/329版本均有状态。150份非默认曲线版本明确排除初始监督、待几何复核；179 MRB内容指纹和4个同内容must-link约束保留。供WO-007的范围及排除清单已冻结SHA，50项最终检查通过；仍未冻结患者split、半径或训练协议，没有新模型精度。
唯一交接清单：artifacts/WO-017/20261010-1524-role-freeze/scope_v2/frozen_initial_scope.json，SHA256 28ff65349dbe96b63390e6b054e7341129be9c30fcb6007e7aa721700c3c3554；completion_evidence.json及scope_v2/scope_verification.json为完成依据。旧v2歧义/拒绝记录不改；新版2例执行独立。按DEC-029无需为未选alternative重复生成全体积，但其状态、成员绑定、排除原因必须保留。下一就绪WO-007；unknown/未标注/排除不可当背景。

## 2026-10-10 · WO-007划分守卫

WO-007第一增量：生产划分守卫接入已冻结198资产/329版本与4个同内容must-link，194约束组件；23项单元测试、16项实际清单/消费校验通过。58/15临时开发分配共73份train来源；Fudan82及4份同影像train别名共86资产隔离，test10仅回归，10份onlytof MRB暂不分配、19无语义NIfTI排除。组件不是患者，训练协议和数值评价仍待完成。
生产实现src/mra/evaluation/split_guard.py，固定配置configs/splits/engineering_proposal_v1.json；唯一当前提案proposal_v2/partition_proposal.json和verification.json。首版提案在源码最终绑定与Git换行物化之前形成，保留历史，不供消费；v2使用实际Windows字节冻结。严格患者独立接口拒绝、training_ready=false。下一步数值评价与明确弱监督训练合同，工单尚未满足完整验收，不结done。

2026-10-10本轮提交后合同核验与恢复：提交f4262b4后Git将新split_guard.py/config换行为CRLF，load_partition按合同拒绝旧v2提案。SHA和LF归一字节证明仅换行变化；保留拒绝记录，按最终实际字节重新生成proposal_v3，16项核验通过，分配逐字段与v2相同。23项测试代码语义经换行等价SHA绑定，不重复已通过单元测试。当前唯一提案为artifacts/WO-007/20261010-1524-grouping/proposal_v3/partition_proposal.json，完成增量依据binding_recovery/completion_evidence.json。 未重投影/重解码临床数据，WO-017范围不变；WO-007仍ready，数值指标/协议下一增量。

2026-10-11写权限恢复：16:31已认领轮次遭read-only策略中断，后续唤醒仅只读；未产出新的评价实现/训练。恢复过程显式核对原owner及无活动训练/下载进程、输入绑定哈希，记录后返回WO-007 ready并释放遗留锁。研究优先级不变，下一步完成数值评价与工程训练协议；不称已验证患者隔离或精度提升。
