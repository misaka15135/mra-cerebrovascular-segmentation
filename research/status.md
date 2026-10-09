# 当前状态 · 2026-10-09

- 用户目标/授权：准确率优先、模型不限；离开期间自主选择并记录。
- 已完成：两代方案与代码审计，六份文档本地提取，完整198资产manifest（179 MRB/19 NIfTI）、NRRD/语义候选角色与4组同名包SHA256核对；研究协议/路线/12条文献记录、18工单及独占协作工具。Slicer5.12.4安装与7001场景隐藏解析通过。
- 环境已完成：Python3.10.20、torch2.3.1+cu121、nnunetv2 2.6.2，118个包兼容性检查与完整版本快照；4070 CUDA张量/PyG SAGE前向、旧GNN/分割权重加载、原M2→M3→M4合成流程通过。原M1 trainer入口仍缺失，但独立plans架构适配已完成真实单例推理，不等于原trainer复现。
- 数据可用性澄清：现有Fudan82、train77、test10及onlytof中的10个命名MRB已经在本地；pending仅指新格式转换/空间核验未完成，不是没有标注。缺十月源码/权重影响WO-002复现，不阻止利用既有标注建立新模型。语义中心线监督可直接服务图/段模型，覆盖代理可用于按WO-007冻结的弱监督体素训练；无需先补齐全部人工密集多类体素真值。独立精度宣称仍需合适参考与隔离评价。
- 真实缺口：十月S0/E019、Dataset117 epoch596、Common-38、冻结split和原ThreeLoss训练器未见；旧源仓库公开访问失败。WO-002仅此项blocked。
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
- 下一步：在冻结v2输入/实现hash一致时直接接续pending，每批最多2例；不重复生成或新建同内容registry，不覆盖已有attempt。待主候选完成再推进alternative与两例角色歧义，冻结逐版本清单供WO-007；患者去重/专家review仍待核验，训练门槛未解除。
- 准确率状态：只有历史报告数值，没有本轮新模型或新准确率提升。
- 调度状态：已创建并启用当前对话每小时heartbeat，automation_id=mra；实际工具结果见automation/registration.json。
