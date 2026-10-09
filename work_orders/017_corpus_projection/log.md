# WO-017 执行记录

## 2026-10-09 · heartbeat-20261009-0458 · 初始化

- WO-004/005只验证7001实际空间/代理投影，数量审计不能替代其余病例验证；9条密采样越出mask曲线促成独立语料登记工单。
- 冻结输入工程规则mra-proxy-projection-v1.2；半径没有选定，代理参考不是密集真值。本工单尚未运行，不声称全语料覆盖已生成。
- 由后续owner原子认领执行；首轮2例，不直接全量展开。WO-007依赖本工单的冻结清单，WO-006真实基线可独立先推进。

## 2026-10-09 06:59开始 Asia/Shanghai · heartbeat-20261009-0659 · 首轮有界登记与负结果

- 已读AGENTS/README/status/roadmap/看板/WORKFLOW与本工单，核对Git、锁、既有PID/下载/训练日志，无未完成进程；保留用户未跟踪解读文档。持heartbeat/coordinator锁，原子认领WO-017，work/wo-017-corpus-pilot独立分支，未创建其他Agent。
- 实现src/mra/data/corpus_projection.py、corpus_projection_policy.json与8项测试：保留198资产和329配对版本，new/ori与skel/vmtk不增殖患者；主候选优先newVesNet/VN_skel，其余pending。患者group/独立患者数null，review=unreviewed、training_ready=false、未选半径。19个NIfTI无语义参考，2个test包影像/mask候选不唯一，不能静默猜测。
- 自动角色补充：原manifest漏识别onlytof的TOF_isotropic.nrrd，保留原manifest，单独登记名称规则；只有无既有影像候选、唯一该名称且MRML对应Volume/node.name一致时才选为影像。PDH5T0001实际验证Volume名TOF_isotropic，无parent；不把此工程选择称专家复核。
- 运行约束：只接续pending明确source，单批≤2；输入/实现/配置/环境/快照hash不同拒绝接续；attempt不能覆盖，runner.claim不能强抢。逐阶段记录PID/UTC/命令/600秒预算、8GiB RSS上限，磁盘≥30GiB余量；只停止自身超预算子树。本轮实际进程已结束、runner.claim已释放。
- 真实病例1，Fudan82_usable/7002_TOF.mrb：SHA256=b9feef49fc96087d10b98fbc50e48fb10df054174374952819f481d5156ce598；整数crop=(91,66,0)、394112 mask体素对齐前后不变，anchor距配对曲线max4.154e-6mm，其余空间检查通过。但12819支持类独立顶点中3个不在mask，严格supported_curve_points_in_mask失败；不能据此说坐标错或人工标签错。未执行投影。
- 真实病例2，Data0713_116/onlytof_data/PDH5T/PDH5T0001_TOF.mrb：SHA256=c9d534fa2455f0083ebfeaaeb20b56aff8f8be7fc6129967c57c4403bc80384a；网格并非整数crop（第三轴spacing略不同），原mask330054→重采样329316体素，曲线采样也变化，anchor距配对曲线max4.131e-6mm。18618支持顶点中27个不在原mask；no_crop_loss/same_mask_sampling/point_in_mask三项失败。体素数差异本身不证明错误，必须单独验证重采样，不关闭门槛。未执行投影。
- 测试：8项新增包括版本不增殖患者、同basename不同来源、角色选择歧义、未命名非背景、源路径越界/重复、接续配置或快照变化拒绝、精度/训练就绪伪声明拒绝和已完成attempt不覆盖；共45项unittest通过，日志artifacts/WO-017-tests-20261009-0659.log。没有失败测试。
- 9项首轮产物/溯源核验全通过：198/329清点、患者未知、无精度/半径/训练宣称、源快照、run锁释放及两例bundle/mask/实现hash与导出shape/affine/mm/计数一致。geometry进程RSS峰值约733MiB/638MiB，低于8GiB。严格门槛拒绝保留原report及log，不改成通过。
- 命令：`$env:PYTHONPATH='src'; .venv/Scripts/python.exe -m mra.data.corpus_projection init --owner heartbeat-20261009-0659 --manifest artifacts/WO-003/initial/manifest.json --schema configs/labels/legacy41_v1.json --projection-policy configs/labels/projection_v1.json --policy configs/labels/corpus_projection_policy.json --output artifacts/WO-017/20261009-0659-pilot`；process同参数追加`--source Fudan82_usable/7002_TOF.mrb --source Data0713_116/onlytof_data/PDH5T/PDH5T0001_TOF.mrb`。
- 证据：artifacts/WO-017/20261009-0659-pilot/{registry.json,summary.json,run_manifest.json,pilot_review.json,snapshots/,cases/4ed80af47d7eeb31/,cases/4903e3dc02013a58/}，各例geometry report、源mask独立缓存、aligned_mask.nii.gz、stage log及process记录。当前175主候选待实际核验、2例geometry_requires_review、2资产角色歧义、19无语义参考；329版本仍有大量alternative未验证。未完成全语料，不结done。
- 定向官方资料核查：2026-10-09读取[3D Slicer segmentation labelmap规格](https://slicer.readthedocs.io/en/latest/developer_guide/modules/segmentations.html)的Image data/Metadata段：3D或额外layer轴、空单体素特殊情况、reference extent offset及LabelValue分别有明确含义。未读新论文/未调用第三方OCR；依据仍是完整NRRD affine和实际层轴，不按文件夹或体素数相等推断语义真值。
- 决定/下一步：区分物理配对与曲线覆盖，另版本验证原mask网格投影与到影像网格的categorical nearest转换、覆盖/冲突/排除同步变换；先合成非整数crop、非等距/旋转、局部越界，不能基于两例放宽临床阈值。登记负结果后以ready释放本轮工单，下一轮继续WO-017；WO-007仍等待完整冻结清单，不启动训练。
- 08:34收尾核验：本owner以ready而非done释放工单，证据为pilot_review.json；看板重建，18张工单/12条文献一致性检查errors=[]，project-check.log已保存。无遗留CPU/GPU/下载/Slicer进程。原始输入和用户解读文档未改，本轮成果仅本地提交。

## 2026-10-09 08:38开始 Asia/Shanghai · heartbeat-20261009-0838 · 原mask投影与非整数转换

- 已读全部开工文档和本工单，Git仅用户未跟踪解读文档；claims空，无遗留Python/Slicer/下载/训练进程。原子持heartbeat/coordinator/WO-017，work/wo-017-grid-transfer分支；新增三个明确可写路径，未创建Agent，未修改原MRB或旧产物。
- 实现src/mra/data/grid_proxy.py与configs/labels/grid_proxy_v1.json：源MRB/scene/model/markup/缓存mask/schema及历史实现快照hash重新核对，实际重算anchor<0.001mm、全部model点affine往返<1e-6mm和非空mask；不把曲线覆盖/voxel数量不变作为同一物理门槛。原mask前景中心必须在影像FOV内。参考曲线覆盖仍由原v1.2密采样/组件/连线规则排除，不产生背景监督。
- target/coverage/conflict/excluded四字段共享同一nearest源索引；域外target=-100，nearest half-cell域[-.5,size-.5)显式。保留native/image两个网格的四字段、各3个冻结半径，48个NIfTI逐字段shape/affine/mm/dtype/完整payload回读及hash通过。未选半径，未复核，training_ready=false；旧registry/strict rejection原样，未迁移全语料清单。
- 新增9项测试：独立world坐标枚举+SimpleITK最近邻交叉核验、非整数crop/半体素边界、轴间距与共同旋转/反射、局部曲线越界仍veto、近邻不连通不传播、空mask/未命名保持ignore、真实anchor/FOV失败拒绝、非法coverage/冲突/背景合同拒绝；全部54项unittest通过，日志artifacts/WO-017-tests-20261009-0838-final.log。
- 实例7002（源SHA沿用前轮b9feef49...，完整hash在manifest）：302曲线=219支持+83grid；207条支持曲线几何保留、12条密采样越出mask排除正监督。mask394112→394112；native/image三半径覆盖48760/160773/277615（12.37/40.79/70.44%）、冲突138/928/4789、排除3274/9356/13246，两个网格计数一致。子PID61032、83.25秒、RSS峰1287204864字节约1.20GiB。
- 实例PDH5T0001（源SHA沿用前轮c9d534fa...）：361曲线=327支持+34不支持OTS；300条非grid曲线几何保留（OTS仍为排除），61条问题曲线不作正监督。native mask330054；native三半径覆盖49090/170805/231158（14.87/51.75/70.04%）、冲突201/2137/8042、排除14934/42001/48789。新image mask330807、image覆盖49194/171284/231704（14.87/51.78/70.04%）、冲突201/2137/8042、排除14977/42165/48995；source行全部至少被采样一次。子PID74048、72.00秒、RSS峰1073283072字节约1.00GiB。
- 实例整网格核验：用同一RAS-mm物理基底在内存构造SimpleITK源/目标，identity physical transform+nearest，不涉及Unicode文件reader或隐含LPS转换。PDH5T新mask全部体素与SimpleITK一致（330807）；旧scipy constant mode只有329316，1491差异均位于中心域边界/半体素cell域内。另保存native/image binary mask两个NIfTI且回读通过。nearest可能改变拓扑/薄支，数量差不是准确率或体积保持保证。
- 审计失败均保留：第一次audit日志父目录与新输出目录碰撞，FileExistsError（20.25秒）；第二次完整payload匹配，但用world重算坐标作严格0边界归因得到False（26.359秒），不是SimpleITK对照失败；第一次边界跟进因numpy.bool_序列化失败（1.875秒）。新脚本分离目录/显式bool，最终用float64尺寸界128*eps*563=1.600142e-11 index作诊断，world与组合affine差2.273737e-13 index；647点精确world坐标在中心域外，另844点在0边界的求值误差内，1491点均满足边界诊断。没有修改标签/投影或临床阈值，未覆盖失败脚本/report/log。
- 命令：`$env:PYTHONPATH='src'; $env:PYTHONIOENCODING='utf-8'; .venv/Scripts/python.exe artifacts/WO-017/20261009-0838-grid-native/run_pilot.py`；子命令`-m mra.data.grid_proxy --owner heartbeat-20261009-0838 --geometry <前轮case/geometry> --schema configs/labels/legacy41_v1.json --projection-policy configs/labels/projection_v1.json --policy configs/labels/grid_proxy_v1.json --output <新case/projection>`。执行脚本、完整命令、PID、阶段预算、软件/实现/配置hash保存在pilot_manifest、各case/process.json与run_manifest。整例audit及其后续通过stage同样限600秒/8GiB，峰值≤1.28GiB。
- 最终证据：artifacts/WO-017/20261009-0838-grid-native/final_review.json引用pilot_review、resampling_audit_v2/report.json、boundary_audit.json及全部失败；14项初步溯源检查（4公共+各5项）及最终4项附加检查通过。patient split/seed/model weights/clinical_accuracy均null。没有新的模型训练/临床准确率。
- 定向来源：SimpleITK ResampleImageFilter官方Detailed Description，nearest/域外默认值/输出物理网格规格；读接口说明段而非论文全文，记录在search_log，未重复每周完整查新。
- 下一步：把此独立native-grid模式接入新版本corpus registry，并额外默认导出binary mask；显式引用前轮与本轮证据，保留175 pending主候选、alternative及未复核状态，不覆盖已有attempt。WO-017以ready接续，WO-007仍等待完整清单，不能把两例当全语料完成。
4ed80af47d7eeb31: retained states={'supported': 207}; rejected states={'supported': 12}
4903e3dc02013a58: retained states={'unsupported_class': 29, 'supported': 271}; rejected states={'supported': 56, 'unsupported_class': 5}

- 08:51收尾：工单以ready释放，18工单/12文献一致性errors=[]，Git diff空白检查通过；各子进程结束，没有遗留GPU/CPU/下载进程，用户文档与输入未改。成果仅本地提交/合并，heartbeat/coordinator在收尾后释放。

## 2026-10-09 09:40开始 Asia/Shanghai · heartbeat-20261009-0940 · 可接续native registry

- 读开工文档/本工单，Git仅用户未跟踪解读文档，claims空；发现Slicer PID67484/60908为用户交互进程，保留。无训练/下载/Python任务。持heartbeat/coordinator/WO-017，work/wo-017-native-registry分支，未创建Agent。新增两个config可写路径，输入/旧产物未改。
- 实现corpus-v2显式迁移/引用：198资产/329版本输入一致核对；旧running或runner锁、旧身份/配对变化、快照变化拒绝；保存每病例完整old row与每版本historical_states；不推断患者。历史geometry_requires_review在新版本可以pending等待独立native重读，旧拒绝与sha仍保留。接续验证精确输入键集合与引用hash，不能省略prior绕过合同。
- native-grid-v1.1额外保存native/image两个binary mask；新病例24字段+2 mask，共26。缓存v1代理验证源、geometry/schema/投影policy/执行快照、全部24 payload hash后只引用，不重复投影；重读源/重算配对/derive两mask，记录旧投影与新mask执行版本。源hash改变拒绝，完成attempt拒绝覆盖。strict完整diagnostic exit1不会被改passed，但可由独立native门槛/逐曲线排除处理；真正运行失败/预算停止/缺report仍登记失败。
- 测试新增7项：迁移保留负结果与patient未知、running/锁/身份/配对/快照变化拒绝、引用键不可省略、native完成不重跑、缺mask/错误anchor拒绝、缓存payload或geometry变化拒绝、clinical promotion或空输入hash拒绝。59测试首次通过；追加2项时误把原冲突测试两行移到新方法，61测试首次NameError（artifacts/WO-017-tests-20261009-0940-final.log），修正作用域后61全部通过（...-passed.log）。没有把失败日志覆盖掉。
- 本地代码提交906d0aa并ff到master再返回工作分支，先完成Windows Git CRLF物化，再冻结registry，防止收尾checkout改变实现/新config的byte hash。旧模型与配置不修改；后续仅改研究/工单文本。
- init完整命令：`python -m mra.data.corpus_projection init --owner heartbeat-20261009-0940 --manifest artifacts/WO-003/initial/manifest.json --schema configs/labels/legacy41_v1.json --projection-policy configs/labels/projection_v1.json --policy configs/labels/corpus_projection_policy_v2.json --grid-policy configs/labels/grid_proxy_v1p1.json --prior-registry artifacts/WO-017/20261009-0659-pilot/registry.json --reuse-grid-pilot artifacts/WO-017/20261009-0838-grid-native --output artifacts/WO-017/20261009-0940-native-registry`（使用.venv/Scripts/python.exe、PYTHONPATH=src、PYTHONIOENCODING=utf-8）。第一process同冻结配置，仅sources=7002/PDH5T；第二process仅sources=7003/label_data4train/7011。不是调参，不选择半径；原train只是文件夹声明，患者split未冻结。
- 两例缓存引用旧48代理字段并新存4个mask；两例新投影各26文件，新registry本地NIfTI合计56、引用旧48字段，未复制旧代理或重投影。所有版本状态仍unreviewed、training_ready=false、clinical_accuracy=null。当前主候选4 proxy_generated_unreviewed、173 pending、2歧义、19无语义参考；alternative仍有大量pending，不结done。
- Fudan82_usable/7002_TOF.mrb：mask 394112→394112；曲线总/几何保留/非grid拒绝=302/207/12；strict=requires_review，reuse=True。image各半径(半径,覆盖,冲突,排除)=[(0.3, 48760, 138, 3274), (0.6, 160773, 928, 9356), (1.0, 277615, 4789, 13246)]；阶段(PID,code,秒,RSS字节)=[(51492, 0, 32.531, 743063552)]
- Fudan82_usable/7003_TOF.mrb：mask 371341→371341；曲线总/几何保留/非grid拒绝=287/176/16；strict=requires_review，reuse=False。image各半径(半径,覆盖,冲突,排除)=[(0.3, 43161, 105, 4498), (0.6, 141641, 728, 14399), (1.0, 242138, 3401, 20361)]；阶段(PID,code,秒,RSS字节)=[(70892, 1, 5.641, 761339904), (74044, 0, 114.172, 1277669376)]
- Data0713_116/label_data4train/7011_TOF.mrb：mask 438839→438839；曲线总/几何保留/非grid拒绝=399/274/27；strict=requires_review，reuse=False。image各半径(半径,覆盖,冲突,排除)=[(0.3, 57918, 159, 7601), (0.6, 189784, 1071, 21628), (1.0, 310732, 5183, 28012)]；阶段(PID,code,秒,RSS字节)=[(65952, 1, 5.704, 722534400), (68032, 0, 85.828, 1273180160)]
- Data0713_116/onlytof_data/PDH5T/PDH5T0001_TOF.mrb：mask 330054→330807；曲线总/几何保留/非grid拒绝=361/300/61；strict=requires_review，reuse=True。image各半径(半径,覆盖,冲突,排除)=[(0.3, 49194, 201, 14977), (0.6, 171284, 2137, 42165), (1.0, 231704, 8042, 48995)]；阶段(PID,code,秒,RSS字节)=[(32464, 0, 24.25, 651325440)]
- 验证12项最终检查通过（冻结合同/snapshots、198/329、无runner或running、患者/精度声明以及四例源hash与8个binary mask grid/payload）。validate_native_success另逐报告检查本地/引用字段与源快照hash、FOV/配对和26字段集合；8个mask重新回读shape/affine/mm/uint8/0-1/count。review阶段PID56116，15.422秒、峰1102073856字节。每CPU阶段限600秒/8GiB，D盘剩约137GiB，无重GPU实验。
- 实证artifacts/WO-017/20261009-0940-native-registry/{registry.json,summary.json,run_manifest.json,final_review.json,snapshots/,cases/,review_stage/}；原两例源/geometry/proxy/旧registry未改，cached结果保持原执行policy/快照。定向NiBabel官方sform/RAS+说明段核对已记search_log，未重复查新或升级包。
- 下一步直接接续冻结v2的pending病例，每批≤2；先主候选，后alternative与歧义定位，再给WO-007冻结范围。数据依然代理/未专家复核，当前无新准确率和训练。工单ready释放，保持用户Slicer交互进程。

- 10:00收尾：18工单/12文献一致性errors=[]，Git diff空白检查通过；本轮子进程结束，仅保留用户原有Slicer PID67484/60908。以ready释放WO-017，研究/工单文本单独本地提交，不推送。

## 2026-10-09 10:41开始 Asia/Shanghai · heartbeat-20261009-1041 · 冻结v2四例接续

- 读开工文档/工单，Git仅用户未跟踪解读文档，claims空，无训练/下载/Python进程；保留用户Slicer PID67484/60908。原子持heartbeat/coordinator/WO-017，work/wo-017-cohort-1041分支；源代码、配置、环境与冻结14文件合同未改，沿用61项已通过测试，不重复全量测试/训练。没有新增Agent或聊天。
- 明确选择registry中Fudan与原train各前两个pending：7001/7012、7004/7013两批，每批2例串行。7001是已披露工程回归，统一native/image格式及binary mask；不作独立测试或调半径。驱动PID66764，外层各1500秒/RSS8GiB，内层各600秒/RSS8GiB，D盘底线30GiB。两外层PID67720/72616均exit0，188.156/181.313秒，峰RSS1323180032/1329917952字节；无预算停止。各strict diagnostic原状态保留，exit0不能替代代理产物核验。
- 命令：`$env:PYTHONPATH='src'; $env:PYTHONIOENCODING='utf-8'; .venv/Scripts/python.exe artifacts/WO-017/20261009-1041-cohort/run_cohort.py`。内层`-m mra.data.corpus_projection process --owner heartbeat-20261009-1041 --manifest artifacts/WO-003/initial/manifest.json --schema configs/labels/legacy41_v1.json --projection-policy configs/labels/projection_v1.json --policy configs/labels/corpus_projection_policy_v2.json --grid-policy configs/labels/grid_proxy_v1p1.json --output artifacts/WO-017/20261009-0940-native-registry --source <上述两路径>`；完整绝对命令、版本/哈希、阶段PID、日志在cohort_manifest及registry case/attempt，执行软件/源/配置在冻结run_manifest/snapshots。没有模型权重、随机种子或已冻结患者split，字段null。
- Fudan82_usable/7001_TOF.mrb（asset 6ee6299fd702b3d0）：mask 456795→456795；曲线总/几何保留/非grid拒绝=326/213/9；strict=passed。image(半径,覆盖,冲突,排除)=[(0.3, 52796, 110, 2181), (0.6, 175260, 786, 5903), (1.0, 305512, 3922, 7481)]；阶段(PID,code,秒,RSS字节)=[(74020, 0, 6.734, 753057792), (66464, 0, 83.688, 1290395648)]。各新增26个NIfTI。
- Fudan82_usable/7004_TOF.mrb（asset 208a91a251281239）：mask 404245→404245；曲线总/几何保留/非grid拒绝=319/216/17；strict=requires_review。image(半径,覆盖,冲突,排除)=[(0.3, 42748, 155, 3453), (0.6, 141317, 1032, 10353), (1.0, 255988, 4827, 14606)]；阶段(PID,code,秒,RSS字节)=[(9808, 1, 4.813, 748351488), (50316, 0, 82.172, 1281019904)]。各新增26个NIfTI。
- Data0713_116/label_data4train/7012_TOF.mrb（asset 3d93f39328352efe）：mask 373795→373795；曲线总/几何保留/非grid拒绝=307/231/18；strict=requires_review。image(半径,覆盖,冲突,排除)=[(0.3, 45851, 136, 5783), (0.6, 152515, 927, 17786), (1.0, 263483, 4618, 27375)]；阶段(PID,code,秒,RSS字节)=[(46688, 1, 5.079, 763183104), (39272, 0, 88.672, 1261891584)]。各新增26个NIfTI。
- Data0713_116/label_data4train/7013_TOF.mrb（asset 08bf7ff639623451）：mask 442571→442571；曲线总/几何保留/非grid拒绝=331/266/19；strict=passed。image(半径,覆盖,冲突,排除)=[(0.3, 52889, 180, 4276), (0.6, 172658, 1228, 13056), (1.0, 296452, 5740, 22444)]；阶段(PID,code,秒,RSS字节)=[(64852, 0, 4.813, 739598336), (73676, 0, 86.656, 1225326592)]。各新增26个NIfTI。
- 新增104文件，其中8个binary mask全payload重新回读shape/完整affine/mm/uint8/0-1/计数；逐病例validate_native_success核验26字段集合、报告/字段/快照hash、FOV/配对与无精度宣称。7001所有native半径统计与WO-004 v1.2旧report完全一致。累计8主候选unreviewed、169 pending、2角色歧义、19无语义参考；registry本地160文件+48旧字段引用；198资产/329版本仍不等于独立患者。
- 复核失败保留：首次包装误用case_budget_seconds/max_rss_gib键，stage在Popen后因KeyError(stage_timeout_seconds)退出；子复核短任务自行结束、后续CIM无Python，但PID/耗时/RSS未知，不宣称受预算限制。复核v1实际完成全部四例字段/8个mask检查，但把driver状态execution_completed错写成completed导致唯一False，review_v1.json及review_stage.log保留；audit_wrapper_failure.json记录控制缺口。verify_final.py改核对实际driver完成串、绑定v1原报告/driver/verifier/snapshot SHA，不重复投影或payload；正确policy下PID67744、exit0、0.265秒，25项最终一致性通过。初次临时JSON登记误取experiments.json的entries键（实际为experiments），修正后EXP-013保存；文档读取有两路径拼写/默认GBK错误，改rg和显式UTF-8，均不影响计算产物。
- 可核查产物：artifacts/WO-017/20261009-1041-cohort/{cohort_manifest.json,batch_1/,batch_2/,registry_after.json,review_v1.json,audit_wrapper_failure.json,review_v2/,final_review.json}；当前registry可变，独立registry_after快照与前后SHA绑定本轮结果，前轮final_review不覆盖。没有改变proxy半径、规则或原输入，没有新训练或准确率改善。
- 定向调研：公开官方TopCoW固定commit选定11文件（src后处理、trainer/compound loss/skeleton transform、2 dataset/1 plans、requirements/nnUNet LICENSE）原文+hash与静态AST保存research子目录。13类CoW+背景/单MRA与全脑任务不同；ignore loss mask缺口、体素距离桥接/删支、src许可未明及入口静态接口不一致均记录，不执行未知代码/权重。研究笔记research/20261009_topcow_code_audit.md转为WO-012/013最小分阶段消融，不提前解除WO-007依赖。未阅读全文或重复每周查新，未宣称模型性能。
- 下一轮继续同冻结v2的pending主候选，不重建registry或覆盖attempt；完成主候选后登记alternative与角色歧义，患者去重/专家真值另核验。以ready释放本轮，不结done；当前accuracy与training_ready仍null/false。

- 11:04收尾：18工单/12文献一致性errors=[]，diff空白检查通过，D盘149827104768字节可用；WO-017以ready释放，当前PID仅用户Slicer67484/60908，无遗留本轮子进程。研究/工单文本单独本地提交并ff，随后复核冻结合同；不纳入用户解读文档、输入、artifact或源实现，收尾释放heartbeat/coordinator。
