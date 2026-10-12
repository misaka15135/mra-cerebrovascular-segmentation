# 当前状态 · 2026-10-12

## 最新阶段 · 2026-10-12 工程交付已完成

- WO-020～025均已完成真实工程里程碑；TOF-only单命令及本机Slicer输出可用。真实首例19项、最终189项冻结/历史回归核验通过，报告artifacts/WO-025/20261012-closeout/report.md，说明configs/outcome_v2/release/README.md。
- 开发15例确认轮曲线Top1 72.20%；一次历史test10已完成10例推理，9例可评价条件Top1 46.61%、二值Dice44.56%，参考池化漏分33.41%。1例参考需复核，10例总均值null；不混用域/分母或称独立临床改善。首例Slicer32命名段/213.297s，批次321.141s，GPU已分配峰值0.1638GiB。负结果保留。
- 最终独立三维精度尚未认证。WO-026 blocked仅等待可核实身份/版本关联、专家参考与空间复核证据；已有训练标注存在，缺口不再反向阻塞工程交付。无自动GPU任务，不重复历史test10/调阈值或权重。
- WO-015下一完整查新2026-10-16。到期或新外部证据前，小时任务只检查状态变化并保持安静，不重做旧审计或启动无限实验。

以下是各阶段保留证据，旧“下一步/PID/当前运行”均由以上最新状态替代。

## 当前活动计划 · outcome-v2（2026-10-11用户重新授权）

- 用户明确历史源码/十月技术路线仅参考，无须复现。旧计划快照已保存；真实完成和负结果继续保留。
- 主线：TOF→轻量双头3D U-Net→血管mask/三维解剖标签/unknown图。新网络从零独立实现，不依赖旧权重或旧trainer。
- 新工单WO-020～025：训练输入、最小评价、可运行模型、首轮真实训练、证据驱动单因素消融、工程交付与最终认证分栏。
- WO-002退出活动调度；WO-007～014/018改为superseded。WO-007现有split_guard/proposal_v3直接复用，不清空其已完成进度。
- 现有数据足以启动58train/15validation工程可行性；patient独立未认证/密集专家GT缺失不作首跑前置。178默认代理、4同内容约束、披露样本隔离与完整物理网格保持。
- WO-020/021已验收：58/15可消费训练manifest、显式40类表、2训练+1验证cache、最小数值指标与工程训练release已实施；原scope/proposal未修改。
- WO-022新模型已实际训练：两例200步完成，权重/optimizer/RNG/source快照保存，恢复续训5步成功；同8patch平均loss5.076→2.516，GPU峰值0.382GiB。整幅733×733×327开发影像输出与affine回读通过。
- 初步单开发例Top1约2.20%、二值Dice约4.89%，短跑泛化很差，不是精度提升。下一步WO-023扩大58/15训练，依据完整开发集评价选epoch，不调历史测试。
- WO-023已验收：20033步、5轮完整15例验证，best14912；开发病例等权曲线Top1 29.0146%、二值Dice64.5977%、Recall88.1591%，37支持类macroTop1 13.0488%。池化曲线漏分2.7830%、同名对侧错误27.0584%；40类/逐曲线归因及12项证据核验通过。报告artifacts/WO-023/20261011-best14912-errors/report.md。原worker均结束，下一WO-024检验物理位置单因素假设，无独立临床精度或技术收益。
- WO-024首seed完整配对核验：匹配18640优化步/5窗口，开发Top1 29.0146%→73.4879%，固定37类macro13.0488%→40.6521%，15/0获益/受损，条件性组bootstrap差值CI [42.9345,46.0641]pp。二值Dice70.1029%；同名对侧错27.0584%→6.2766%，但参考曲线漏分2.7830%→6.0853%。补评125.078s/原训练wall超15.406s，严格原2h主条件仍false；首seed13项核验通过，报告artifacts/WO-024/20261012-position-comparison/comparison.md。
- WO-024第二seed配对遇WinError5状态发布共享冲突：control9552步保存完整interrupted，原controller止步。已增加有限≤2s Windows原子发布重试（实锁验证），冻结数据代码字节不变；14项检查通过。从9552续到11184，controller53400/worker69352健康，首新步9553、0重放；原已消耗2737s扣除后control剩6263s，位置仍9000s，原campaign预算不扩大。旧两验证只读合并、原失败保留，入口ticket.progress。
- WO-024已验收：第二seed完成同18640步/五完整15例验证/双方9000s，Top1 28.98%→72.20%、固定macro12.81%→41.34%，15例命名均改善；但Dice71.92%→67.11%、漏分4.50%→6.06%退步。68项核验通过，首seed预算失败/恢复保留，全campaign保守5.91h<8h。冻结seed20261012 best14912 SHA057cb7e...作工程候选，不追加训练；报告artifacts/WO-024/20261012-closeout/report.md。下一025单命令/Slicer交付，独立精度未认证。
- WO-025已开始：冻结确认轮权重，单命令TOF NIfTI→原网格labels/mask/confidence/uncertainty/unknown；5项针对性测试通过，Slicer5.12.4合成payload/affine/命名seg/自包含scene成功（前两次接口负结果保留）。真实开发TOF首例转换+推理+Slicer整体1200s已后台启动，入口ticket.progress，工程验收未完成；禁止据此称新独立精度。使用说明configs/outcome_v2/release/README.md。
- WO-025首例已通过19项实际核验：733×733×327 native TOF，整流程213.297s、推理123.172s、GPU分配峰值0.1638GiB，32个命名分段/完整payload-affine/自包含scene.mrb成功。权重阈值冻结；一次历史test10回归已登记并后台启动（7200s），其中1例既有标注需空间复核：全部10影像推理，精度只在9可评价例上条件报告、10例总均值null并保留范围/分母。入口ticket.progress；这不是独立临床认证。
- WO-019已验收：旧计划及状态快照保存，8项协作测试通过，126项计划/输入绑定/实际调度读回检查通过。小时任务mra保持ACTIVE和原周期/线程，已改按新工单推进；当时next为WO-020/021，当前接续WO-024位置候选。

- 每小时调度已按用户要求重建：旧mra已不存在，工具create/update成功，当前对话每小时ACTIVE；健康训练仅轻量检查，结束后补完整评价、误差报告、单因素消融和交付。注册/prompt7项读回通过，证据artifacts/WO-019/20261011-hourly-background/verification.json。

以下保留历史阶段事实；其中旧“下一步/主线/训练依赖”已由当前计划替代。

- 用户目标/授权：准确率优先、模型不限；离开期间自主选择并记录。
- 已完成：两代方案与代码审计，六份文档本地提取，完整198资产manifest（179 MRB/19 NIfTI）、NRRD/语义候选角色与4组同名包SHA256核对；研究协议/路线/14条文献记录、19工单及独占协作工具。Slicer5.12.4安装与7001场景隐藏解析通过。
- 环境已完成：Python3.10.20、torch2.3.1+cu121、nnunetv2 2.6.2，118个包兼容性检查与完整版本快照；4070 CUDA张量/PyG SAGE前向、旧GNN/分割权重加载、原M2→M3→M4合成流程通过。原M1 trainer入口仍缺失，但独立plans架构适配已完成真实单例推理，不等于原trainer复现。
- 数据可用性澄清：现有Fudan82、train77、test10及onlytof中的10个命名MRB已经在本地；pending仅指新格式转换/空间核验未完成，不是没有标注。缺十月源码/权重影响WO-002复现，不阻止利用既有标注建立新模型。语义中心线监督可直接服务图/段模型，覆盖代理可用于按WO-007冻结的弱监督体素训练；无需先补齐全部人工密集多类体素真值。独立精度宣称仍需合适参考与隔离评价。
- 历史复现缺口（仅参考，不阻塞outcome-v2）：十月S0/E019、Dataset117 epoch596、Common-38、冻结split和原ThreeLoss训练器未见；旧源仓库公开访问失败。WO-002保留blocked事实、lifecycle=reference，不再进入活动队列。
- 标签阶段A完成：独立41类/40输出字典、179 MRB的329份Name/VTK数量及标签点审计；7472个grid、4554个OTS、12个未知标签独立记录。onlytof目录10个MRB含命名，不能按目录当无标注；19个NIfTI仍无配套命名证据。
- 空间后端完成：完整affine/RAS-LPS/裁剪、父变换拒绝与最近邻标签后端；179 MRB+19 NIfTI共1027候选资产元数据可解析，候选MRB无附着parent。7001单例456795 mask体素无损对齐、13499支持类中心线点全在mask、affine与Slicer一致。27项测试通过；未验证其余病例实际曲线/mask关系，不等于全体配对通过。
- 标签阶段B完成范围：组件内毫米投影、连线mask保护、未知/冲突/问题曲线排除后端及7001单例试点；37项测试与9个NIfTI回读通过。0.3/0.6/1.0mm代理覆盖11.56%/38.37%/66.88%，冲突110/786/3922；9条密采样越出mask曲线不作正监督、有效片段仍作排除。半径没有选定，training_ready=false，不是精度评价。证据artifacts/WO-004/20261009-0458-proxy7001-v1p2/。
- 真实工程闭环完成：7001 MRB interpTOF原网格→plans-adapted M1→未修改旧M2/M3/M4，463324预测血管体素、24183节点、29种正标签；9项空间/标签检查、8项溯源/回读检查通过。M1分配显存峰值约3.12GiB，四阶段约4.54分钟；原trainer等价性/训练成员关系/准确率仍未知。旧auto_complete全填充使未知=0，需要作为风险保留，不代表100%正确。证据artifacts/WO-006/20261009-0558-native7001-v2/。
- WO-017首轮增量：198资产/329版本可接续registry，新增8项测试、全部45项通过。7002仅3/12819支持顶点不在mask；PDH5T为非整数网格重采样且27/18618顶点不在原mask，两例均被严格门槛保留为需复核，未生成新proxy。9项产物/溯源核验通过；175主候选pending、2角色歧义、19无语义参考，患者数未知。证据artifacts/WO-017/20261009-0659-pilot/pilot_review.json。
- WO-017第二增量：独立mra-native-mask-grid-proxy-v1在原mask网格投影，target/coverage/conflict/excluded共享nearest源索引转到影像网格；54项测试通过。7002保留207/219条支持曲线、12条密采样越界继续排除；PDH5T保留300条非grid曲线、61条问题曲线排除。两例48个字段回读/哈希验证通过；旧registry与严格拒绝未改，training_ready=false。PDH5T新影像mask330807与SimpleITK全体积逐体素一致，旧329316差异1491源于采样边界与微小浮点求值；失败诊断和最终复核均保留。证据artifacts/WO-017/20261009-0838-grid-native/final_review.json。
- WO-017第三增量：mra-corpus-projection-v2接入native-mask-grid v1.1并默认输出两个binary mask。61项测试通过；显式核验/引用7002、PDH5T旧48字段并补4个mask，7003/原train 7011新生成各26文件，共新存56个NIfTI、引用48旧字段。四例均为unreviewed；旧strict requires_review与执行版本快照保留。12项登记/源hash/8个mask grid-payload核验通过。当前4主候选proxy_generated_unreviewed、173 pending、2角色歧义、19无语义参考；329版本还有大量alternative未处理。代码906d0aa；证据artifacts/WO-017/20261009-0940-native-registry/final_review.json。
- WO-017第四增量：冻结v2接续7001/7004/原train7012/7013，四例新增104个NIfTI，8个mask完整payload/坐标回读和源/字段hash核验通过；7001全半径统计与旧试点一致，只作工程回归。累计8主候选unreviewed、169 pending、2角色歧义、19无语义参考；本registry160本地文件+48旧字段引用。25项最终检查通过；首次复核包装参数/完成状态写错，失败证据保留，未重跑投影。官方TopCoW选定代码/配置核查发现稀疏ignore损失合同与体素距离修复迁移缺口，已转为WO-012/013分阶段消融计划（research/20261009_topcow_code_audit.md）；训练依赖未解除。证据artifacts/WO-017/20261009-1041-cohort/final_review.json。
- WO-017第五增量：冻结v2十二主候选接续，selected={'proxy_generated_unreviewed': 12}，新增312个NIfTI；累计20主候选unreviewed、157 pending；60项最终核验通过，保留2角色歧义/19无语义参考。四组跨来源同名影像完整解压指纹核查得4对同影像内容候选（2对物理矩阵精确同），文件/标注版本保留，不推断患者独立数或直接合并。7项指纹检查通过，case/ref/source旧行及快照不变。数据可用/弱监督就绪口径见research/05_data_readiness.md；证据artifacts/WO-017/20261009-1142-cohort/final_review.json。
- WO-017第六增量：冻结v2接续16主候选，selected={'proxy_generated_unreviewed': 16}，新增416个NIfTI；累计36主候选unreviewed、141 pending；74项最终核验通过，保留2角色歧义/19无语义参考及原4组同内容泄漏约束。14项命名左右镜像合成检查通过，默认关闭镜像增强/TTA，研究依据见research/20261009_mirror_augmentation_audit.md；没有生产增强、训练或新准确率。证据artifacts/WO-017/20261009-1243-cohort/completion_evidence.json。
- WO-017第七增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计56主候选unreviewed、121 pending；90项最终核验通过，保留2角色歧义/19无语义参考与4组原同内容泄漏约束。21项masked标签/梯度/空输入检查、3项空optimizer检查通过，旧model0=ACOMM及全空batch跳过更新要求已记录DEC-022，尚未接入生产。研究依据research/20261009_masked_loss_audit.md，证据artifacts/WO-017/20261009-1344-cohort/completion_evidence.json；未训练或产生新准确率。
- WO-017第八增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计76主候选unreviewed、101 pending；90项最终核验通过，保留2角色歧义/19无语义参考与4组原同内容泄漏约束。22项深监督/代表点/排除/多head合同合成检查通过，首个弱监督体素baseline拟只用全分辨率loss，深监督另作有预算记录的消融；DEC-023、research/20261009_deep_supervision_audit.md。证据artifacts/WO-017/20261009-1444-cohort/completion_evidence.json；未接入生产增强/损失或训练，无新准确率。
- WO-017第九增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计96主候选unreviewed、81 pending；90项最终核验通过，保留2角色歧义/19无语义参考与4组同内容拆分约束。179 MRB场景/TOF头来源审计、198资产补充索引完成：159份interp保存影像，采集原始性/实际kernel仍未认证；9审计/4索引/184头及hash补充检查通过。DEC-024、research/20261009_input_provenance_audit.md；证据artifacts/WO-017/20261009-1544-cohort/completion_evidence.json。既有训练数据存在，未训练或产生新准确率。
- WO-017第十增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计116主候选unreviewed、61 pending；90项最终核验通过，保留2角色歧义/19无语义参考与4组同内容拆分约束。179 MRB场景/TOF头身份元数据审计未检出所识别的身份字段，独立患者数仍null；18项元数据合同及19项传递约束检查通过。198资产形成194暂定约束组件，不是194患者，未赋split或合并标注；DEC-025、research/20261009_patient_grouping_audit.md。证据artifacts/WO-017/20261009-1736-cohort/completion_evidence.json；已有训练数据存在，未训练或产生新准确率。
- WO-017第十一增量：冻结v2接续20主候选，selected={'proxy_generated_unreviewed': 20}，新增520个NIfTI；累计136主候选unreviewed、41 pending，90项最终核验通过。完整体素指纹索引20/179（8旧缓存经包SHA重验、12新流式解码，四来源各3）；159 MRB pending、19 NIfTI内容后端未实现。CRC+size筛查只找回4对既有同内容中的2对，不能据CRC不同放行独立划分。内容审计19项/复核19项通过，3种真实标量type全数组SHA一致；4组同内容，患者数/split仍null。DEC-026、research/20261009_content_identity_audit.md；证据artifacts/WO-017/20261009-1836-cohort/completion_evidence.json。未训练或产生新准确率。
- WO-017第十二增量：冻结v2接续4份主候选，104个新增NIfTI及8个mask完整回读通过，累计140主候选unreviewed、37 pending；26项最终检查通过。内容索引从20接续到44/179份（20旧结果重验源SHA且未重解码、24新解码），135 MRB pending、19 NIfTI后端未实现；11项迁移保护和16项增量核验通过，4个同内容组保留同split约束。实际118包/冻结源未变；未训练、未选半径或拆分、无新准确率。证据artifacts/WO-017/20261009-1936-cohort/completion_evidence.json。
- WO-017第十三增量：冻结v2接续20主候选，520个NIfTI/40个mask完整回读及90项检查通过；累计160主候选unreviewed、17 pending（test8/onlytof9），Fudan和旧train主候选工程转换完成。内容索引86/179（44旧重验、42新解码），93 MRB pending、19 NIfTI后端未实现；17项增量核验通过，4个同内容约束组。两歧义scene四mask已完整比较，2对二值整数裁剪alias；8实际检查与9项保护测试通过，冻结选择器未改。329版本/198资产输入绑定清单完成，alternative保持未核验。无新训练或准确率。证据artifacts/WO-017/20261009-2036-cohort/completion_evidence.json。
- WO-017第十四增量：剩余17份非歧义主候选全部登记，其中16份新proxy；416个新增NIfTI及32个binary mask完整回读，77项最终核验通过。冻结v2累计176份主候选unreviewed、0 pending，保留2掩码歧义/19无语义参考。MRB内容指纹179/179完成（86旧缓存重验未重解码、93新流式解码），17项增量核验通过，4个同内容约束组；19独立NIfTI身份后端仍未实现。两歧义场景显式角色合同提案与15项拒绝保护已核验，未应用到旧registry。329版本输入清单更新，148 alternative geometry仍未核验；未训练、未选半径或split、无新准确率。证据artifacts/WO-017/20261010-1428-cohort/completion_evidence.json。 1000036398保留native_processing_requires_review：366/254996个源前景中心超出TOF视野，未重试/松门槛或生成不完整proxy；7项只读失败诊断通过。
- 本轮定向查新：vesselFM官方源码/模型卡及权重来源补充LIT-014；6项合成writer检查确认输出丢失origin/direction，中文路径写入失败与ASCII恢复留证；WO-018设计固定base权重/完整空间回写/8GB探针及分割到命名对照。未下载权重、未安装其依赖或运行模型，首个段级主线不变。
- WO-017工程验收完成：两例源绑定正式Segmentation在独立新版本生成52个NIfTI并全字段回读；共178份主候选代理未复核，1份视野拒绝、19份无语义参考，198资产/329版本均有状态。150份非默认曲线版本明确排除初始监督、待几何复核；179 MRB内容指纹和4个同内容must-link约束保留。供WO-007的范围及排除清单已冻结SHA，50项最终检查通过；仍未冻结患者split、半径或训练协议，没有新模型精度。
- WO-007第一增量：生产划分守卫接入已冻结198资产/329版本与4个同内容must-link，194约束组件；23项单元测试、16项实际清单/消费校验通过。58/15临时开发分配共73份train来源；Fudan82及4份同影像train别名共86资产隔离，test10仅回归，10份onlytof MRB暂不分配、19无语义NIfTI排除。组件不是患者，训练协议和数值评价仍待完成。
- 提交后消费恢复：新源码/config换行导致v2提案SHA拒绝；保留失败，新proposal_v3按实际字节绑定，16项消费检查通过，原58/15与隔离分配不变。
- 执行权限恢复（2026-10-11）：此前read-only策略中断WO-007，期间没有新指标实现或训练；当前写权限已恢复，已有scope/partition绑定不变，原owner遗留锁经进程核验后显式清理，工单恢复ready。
- 下一步：健康时只检查配对controller及真实child/log，待新seed的两个串行run和配对审计；冻结前核实宏类、逐例伤害、漏分及预算偏差，不把条件性开发CI当临床证据。
- 准确率状态：首seed开发命名73.49%/macro40.65%，匹配优化窗口收益已核验且有漏分代价；正进行另1个配对seed确认，没有独立临床精度或严格同2h成本收益结论。
- 调度状态：已创建并启用当前对话每小时heartbeat，automation_id=mra；实际工具结果见automation/registration.json。
