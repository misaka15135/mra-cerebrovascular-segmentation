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
