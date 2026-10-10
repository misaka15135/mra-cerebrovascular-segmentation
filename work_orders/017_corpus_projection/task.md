# WO-017 · 全语料空间配对、代理覆盖与曲线排除登记

状态事实源：[ticket.json](ticket.json)。角色：data_geometry；优先级P0；依赖：WO-004、WO-005。

## 目标与证据

将7001单例已验证的空间/投影后端推进到语料，形成按病例与源版本登记的可核查几何状态、覆盖、冲突和排除清单。依据WO-004试点中9条密采样越出mask曲线，不能把329份名称/模型数量一致当全体监督就绪。非目标：调参、训练、创造专家真值或把覆盖率当准确率。

## 输入输出合同

输入为WO-003资产manifest、WO-004标签schema/投影规则、WO-005几何后端和保留的原MRB。输出到artifacts/WO-017/<run-id>/，含病例/来源/候选版本/源hash、匹配规则、完整affine/单位/transform、逐曲线异常、各预设半径coverage/conflict/exclusion、可接续状态及run_manifest。患者身份未核验明确为null/待核验。new/ori、skel/vmtk等变体不能作独立患者，非默认候选需记录依据。

human_review_status默认unreviewed；只有真实复核证据才可改值，自动工程过滤须另记。排除区域不能归零背景，也不能丢弃记录。没有review或经评价协议允许的冻结弱监督版本时，不称training_ready。

## 步骤与验收

1. 首轮选2个不同来源或格式病例，有界串行验证，建立case registry和可接续命令；单例异常仅拒绝该例，继续登记。
2. 懒提取必要mask/曲线，复用hash验证的缓存；原始影像不修改。验证真实payload、空间/命名配对及保存的毫米单位。
3. 使用冻结0.3/0.6/1.0mm探索半径，登记曲线排除及敏感性。test/held-out17仅工程回归，不能据其覆盖/精度选择阈值、权重或半径。
4. 按来源/病例/版本清点全部候选的通过/拒绝/需外部复核状态；没有命名的NIfTI明确无语义代理监督，不能填背景。全部资产有状态、失败能定位、完成证据可回读。
5. 提供给WO-007的冻结输入清单/排除清单与hash，真实复核缺口保留；病例去重与身份分组另由评价步骤核实。

## 可写路径

- src/mra/data/corpus_projection.py
- configs/labels/corpus_projection_policy.json
- tests/test_corpus_projection.py
- src/mra/data/grid_proxy.py
- tests/test_grid_proxy.py
- configs/labels/grid_proxy_v1.json
- configs/labels/grid_proxy_v1p1.json
- configs/labels/corpus_projection_policy_v2.json
- artifacts/WO-017/

## 协作与预算

通过tools/work_orders.py原子认领，单owner独占上述路径；共享研究状态须持coordinator锁。首轮CPU单实例，目标峰值RAM小于8GB，D盘至少30GiB余量。长任务记录PID、日志、进度和预算，下一轮接续而非重复启动。单例超过预算或不能确定配对立即登记，避免批量盲跑。缺少专家复核只阻塞受影响数据的训练就绪，仍可完成有证据的工程登记。

## 首轮登记与接续入口

2026-10-09初始registry已包含198资产/329命名版本；这是资产索引，不是患者计数。两个实际病例在严格WO-005门槛下均需复核，未生成新代理覆盖，不结done。

```powershell
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
.venv\Scripts\python.exe -m mra.data.corpus_projection init --owner <本轮owner> --manifest artifacts/WO-003/initial/manifest.json --schema configs/labels/legacy41_v1.json --projection-policy configs/labels/projection_v1.json --policy configs/labels/corpus_projection_policy.json --output artifacts/WO-017/<新的run-id>
.venv\Scripts\python.exe -m mra.data.corpus_projection process --owner <本轮owner> --manifest artifacts/WO-003/initial/manifest.json --schema configs/labels/legacy41_v1.json --projection-policy configs/labels/projection_v1.json --policy configs/labels/corpus_projection_policy.json --output artifacts/WO-017/<run-id> --source <明确source_path> --source <另一个source_path>
```

已存在registry只有输入/配置/实现/环境及快照hash全部一致时才允许接续pending病例，单批最多2例。已有attempt或running目录不能覆盖；锁无自动过期。实现/规则修改必须新建版本，保留并显式引用历史证据，不能把历史拒绝改成通过。

下一增量：区分完整物理配对与逐曲线mask覆盖；在独立版本上验证原mask网格代理投影和标签/coverage到影像网格的最近邻转换。先用合成非整数crop、轴间距/旋转和局部曲线越界验证，不凭本次病例结果调阈值。7002的3个顶点不在mask与PDH5T的非整数重采样分别登记，不统一判人工错误；不盲目将所有门槛改成True。保持未复核、未知、冲突及排除区域的合同。

## 第二增量入口（2026-10-09）

原mask投影与共享nearest四字段转换独立后端`src/mra/data/grid_proxy.py`，配置`grid_proxy_v1.json`；54项测试、7002与PDH5T实际48个代理字段回读，以及PDH5T整mask与SimpleITK逐体素对照通过。旧registry与两例strict requires_review未改。本轮证据`artifacts/WO-017/20261009-0838-grid-native/final_review.json`；audit失败日志也保留，未假装每次尝试都通过。

CLI为`.venv/Scripts/python.exe -m mra.data.grid_proxy --owner <持WO-017锁的owner> --geometry <既有geometry证据目录> --schema configs/labels/legacy41_v1.json --projection-policy configs/labels/projection_v1.json --policy configs/labels/grid_proxy_v1.json --output <全新目录>`，外层调用corpus_projection.stage限制600秒/8GiB并记录PID，首轮驱动完整源码留在artifact/run_pilot.py（固定历史路径，不可原样重跑已有输出）。

下一owner实施新registry模式/显式证据迁移，不在旧版本中把拒绝改passed；原mask及image网格binary mask需在批处理正式输出中默认保存，原投影v1.2不改。几何保留计数含OTS等排除证据，不等于正监督条数；患者独立数/专家review/精度未知。其余198资产/329版本尚未全部处理，不能结done或启动受WO-007约束的训练。

## 当前可接续入口 · corpus-v2（2026-10-09 09时）

冻结输出`artifacts/WO-017/20261009-0940-native-registry/`，截至2026-10-09 19时当前160主候选unreviewed、17 pending、2角色歧义、19无语义参考；逐轮证据见log.md和ticket.json。不要重建这个registry或重跑既有病例；先按开工规则持WO-017/heartbeat锁、读registry和PID。实现/输入及冻结引用hash必须一致，可直接接续：

```powershell
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
.venv/Scripts/python.exe -m mra.data.corpus_projection process --owner <本轮owner> --manifest artifacts/WO-003/initial/manifest.json --schema configs/labels/legacy41_v1.json --projection-policy configs/labels/projection_v1.json --policy configs/labels/corpus_projection_policy_v2.json --grid-policy configs/labels/grid_proxy_v1p1.json --output artifacts/WO-017/20261009-0940-native-registry --source <registry中pending的明确路径> --source <另一pending路径>
```

每批≤2，串行CPU阶段≤600秒/RSS≤8GiB/D盘≥30GiB，新attempt不得覆盖；snapshot/reference变化只报错，不能自动强抢或修改快照。geometry严格diagnostic的exit1只有在完整report/manifest且无预算停止时可进入独立native重读核验，不伪称strict passed。已引用的两例新目录只有2个binary mask，其24代理字段由field_references绑定旧路径/hash/执行版本；新病例默认本地26文件。全部field/mask hash由validate_native_success核验。状态保持未复核、未选半径、未就绪。

先完成主候选再实现/登记alternative和2例角色歧义，不能把329版本索引当329个患者或全部完成。证据final_review.json；全部源/命令/PID/阶段预算/hash在run_manifest、registry/attempts和case/process中。当前实现提交906d0aa，Git Windows换行物化在registry冻结前完成，后续仅文本更新保持接续源hash。

## 内容身份索引接续交接 · 2026-10-09第十一增量

artifacts/WO-017/20261009-1836-cohort/content_fingerprints.json是独立内容索引：198行中20份MRB完整指纹已核验（8旧结果重验包SHA/引用、12新解码），159 MRB pending、19独立NIfTI身份后端未实现。不是新患者数或corpus-v2标签状态；主候选和内容检查的pending必须分开记录。

先按本工单接续标签主候选，同时可将有界内容解码排在其最终复核之后串行进行。下一owner须在新执行版本/新目录实现显式prior-index迁移：保留每行及失败，按pending选择小批量，缓存须重验完整source/member/decoder/几何依赖/实际软件版本；不能原样重跑本轮一次性content_audit.py或重复已解码12例，不改corpus-v2冻结实现/config。当前8MiB块stream helper以完整SHA绑定，三种真实标量独立全数组回读通过；read_level/2公开快照/118软件版本在组合证据。

CRC+size在已知四对中漏掉7126/7127，不是排除重复的过滤器，CRC一致也不是完整内容证明。已认证4组必须同split，affine差异不解除约束，不融合标注；不同完整hash/组件仍不证明不同患者。WO-007继承所有适用影像/版本/patch的must-link闭包，再核实身份作用域。NIfTI未参与时保留无语义/后端状态，不作背景、不统一阻塞已有MRB监督。研究解释见research/20261009_content_identity_audit.md、DEC-026。

## 第十二增量交接

最新内容索引artifacts/WO-017/20261009-1936-cohort/content_fingerprints.json，44完整/135 MRB pending/19 NIfTI身份后端未实现。continue_content.py支持--prior/--prior-sha/--output/--owner/--per-group/--seconds；新输出目录必须先提供实际content_environment_binding.json以便下一轮迁移，持WO-017锁并在外层stage限时限RSS串行运行。仅正常完成的索引可自动接续；失败、运行中、部分预算停止需保留证据并显式审计迁移，不自动重试。content_execution.claim为目录不可复写标记而非活动进程锁；用process/PID核验活动状态，不删除后覆盖输出。旧rows逐字典保留，旧voxel_payload_read_this_round字段仍描述原执行；当轮读取以execution.decoded_sources为准。下一轮回到主候选批处理，按剩余各来源数量确定批次，不能假设train始终有10例。

## 第十三增量交接

最新内容索引artifacts/WO-017/20261009-2036-cohort/content_fingerprints.json：86完整/93 MRB pending/19 NIfTI身份后端未实现，stream实现与1936逐字节一致。Fudan82/train77主候选已经工程转换，余test8/onlytof9；test仍按既定回归/工程登记用途，不调阈值。version_scope_inventory.json对198资产/329版本绑定全部179 MRB包SHA及live模型/markup成员CRC+size，未选alternative的geometry仍未核验；该清单不解除WO-017验收。mask_role_review.json比较两份歧义scene的Segmentation与ScalarVolume完整数据、整数crop及额外前景；即使是alias也须新显式角色合同，不能修改冻结v2选择器。辅助控制器读取中文JSON须encoding=utf-8；本轮v1等待器曾预防性停止（未启动重任务），v2及recovery证据保留。

## 第十四增量交接

WO-017第十四增量：剩余17份非歧义主候选全部登记，其中16份新proxy；416个新增NIfTI及32个binary mask完整回读，77项最终核验通过。冻结v2累计176份主候选unreviewed、0 pending，保留2掩码歧义/19无语义参考。MRB内容指纹179/179完成（86旧缓存重验未重解码、93新流式解码），17项增量核验通过，4个同内容约束组；19独立NIfTI身份后端仍未实现。两歧义场景显式角色合同提案与15项拒绝保护已核验，未应用到旧registry。329版本输入清单更新，148 alternative geometry仍未核验；未训练、未选半径或split、无新准确率。证据artifacts/WO-017/20261010-1428-cohort/completion_evidence.json。 1000036398保留native_processing_requires_review：366/254996个源前景中心超出TOF视野，未重试/松门槛或生成不完整proxy；7项只读失败诊断通过。
下一轮唯一主内容索引为本轮content_fingerprints.json：179 MRB全部完成，禁止重复解码；患者关系仍未知。mask_role_contract.json仅两个源SHA绑定、正式Segmentation/唯一原rank曲线选择的提案，role_contract_review.json核验完整affine/parent、官方声明Layer/LabelValue、旧实际binary crop alias与15项负保护。未实施到冻结v2，下一执行需新输出/版本/hash；旧source与原歧义历史不改。148未选alternative明确为需geometry复核且排除首个监督范围（DEC-029），不能把输入绑定改称已验证。

## 第十五增量验收

WO-017工程验收完成：两例源绑定正式Segmentation在独立新版本生成52个NIfTI并全字段回读；共178份主候选代理未复核，1份视野拒绝、19份无语义参考，198资产/329版本均有状态。150份非默认曲线版本明确排除初始监督、待几何复核；179 MRB内容指纹和4个同内容must-link约束保留。供WO-007的范围及排除清单已冻结SHA，50项最终检查通过；仍未冻结患者split、半径或训练协议，没有新模型精度。
唯一交接清单：artifacts/WO-017/20261010-1524-role-freeze/scope_v2/frozen_initial_scope.json，SHA256 28ff65349dbe96b63390e6b054e7341129be9c30fcb6007e7aa721700c3c3554；completion_evidence.json及scope_v2/scope_verification.json为完成依据。旧v2歧义/拒绝记录不改；新版2例执行独立。按DEC-029无需为未选alternative重复生成全体积，但其状态、成员绑定、排除原因必须保留。下一就绪WO-007；unknown/未标注/排除不可当背景。
