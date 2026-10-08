# WO-006 执行记录

## 2026-10-09 · codex-root · 初始化

- 已建立目标、依赖、路径和验收。
- 状态：todo；实际执行结果后续追加。

## 2026-10-09 05:58开始 Asia/Shanghai · heartbeat-20261009-0558 · 真实单例适配

- 已读AGENTS/README/status/roadmap/看板/WORKFLOW与本工单，确认只有用户未跟踪的解读文档，无训练/下载/Slicer进程与遗留锁；持heartbeat、coordinator锁，原子认领WO-006，创建work/wo-006-real-baseline。未启动其他Agent。
- 依据：缺失自定义nnUNetTrainer_Vessel只阻止原加载入口；允许按plans与checkpoint构建可审计推理适配，不使用阈值mask冒充分割。实现tools/run_legacy.py与configs/legacy/native_7001_v1.json，保留旧M2/M3/M4源码与参数，不改输入。
- 架构短验证：epoch957 checkpoint严格加载PlainConvUNet，30785994参数，missing/unexpected keys均空，80×192×160原计划patch前向产生有限1×2×80×192×160 logits。分配峰值3316935168bytes（约3.09GiB），reserved3456106496bytes。原trainer加载仍真实失败；原trainer等价性null。证据artifacts/WO-006/20261009-0558-probe-v5/m1_architecture.json。
- plans差异：外部3d_fullres训练batch_size=1，checkpoint内=2；逐字段核查仅这一字段不同，dataset一致。只允许该训练batch字段差异，其他配置差异拒绝；单滑窗推理不改变patch/spacing/normalization。没有重训练。
- 实现修复与失败保留：首次config相对路径不能relative_to绝对ROOT；第二次长嵌套快照触发Windows路径长度限制，改平铺唯一编号并登记来源；第三次CUDA统计先于初始化报Invalid device，改先init；第四次对全部plans完全相等的保护触发batch差异，核查后按上述例外记录。各probe目录保留，v3/v4有failure/process日志；前两次尚无子进程，错误见本记录。
- 真实输入取自已验证7001 MRB中的interpTOF.nrrd原网格（这是已有插值导出，不称原始DICOM）。源bundle与完整affine/shape先核查，独立提取并导出mm NIfTI；预测不读取参考语义或参考mask。
- 首次native运行在官方SimpleITKIO读取中文路径失败，记录artifacts/WO-006/20261009-0558-native7001/{failure.json,m1.log,input_record.json}。修复为私有本地ASCII临时路径、输入字节hash相等核验，官方SimpleITKIO读写后拷回；不上传数据、不改原文件。再次运行目录artifacts/WO-006/20261009-0558-native7001-v2/。
- 长任务登记：native-v2的parent_process.json记录主PID，process.json记录当前阶段子PID/开始UTC/1200秒阶段预算；m1.log等保存输出，run_manifest.json记录配置/旧权重/实现/118包环境hash及每阶段命令。资源由本WO-006的gpu认领锁独占；不得重复启动。实际结果待本轮检查。
- 官方来源核查：2026-10-09读取本地nnunetv2 2.6.2的initialize_from_trained_model_folder/manual_initialization/predict_single_npy_array及SimpleITKIO实现，并打开[官方v2.6.2推理源码](https://raw.githubusercontent.com/MIC-DKFZ/nnUNet/v2.6.2/nnunetv2/inference/predict_from_raw_data.py)与[官方使用说明](https://raw.githubusercontent.com/MIC-DKFZ/nnUNet/master/documentation/how_to_use_nnunet.md)。只阅读相关推理接口与轴顺序；未阅读全文论文。猜测的manual_training_and_inference.md旧链接404，已改有效入口。执行以已安装2.6.2为准，master文档不代表本机版本。
- 06:08阶段核查：M1真实448个滑窗推理完成，分配峰值3346532864bytes、reserved3498049536bytes；M2产出24183节点/24133边与分支/48861骨架体素，M3原侧别解码改变636节点，不能判断正确性。识别并补记实际读取的旧calibration.json（T=0.8221，报告fit_split=val但身份隔离未知）；22:08:16 UTC本地快照早于M3开始22:08:17.539，sha256=789869d4d192f10ee0890bc0bc0742c6fb46be33e1cb5f58193ce79272e3e081，provenance_addendum.json明确其在原manifest创建后补录。后续runner已将所有该目录json纳入启动快照，当前运行源码快照保留原版本，不伪造开跑时已登记。
- 06:10–06:11结果：native-v2从733×733×327 mm网格完成M1/M2/M3/M4，各阶段116.890/24.930/14.103/116.396秒（阶段合计约4.54分钟，另有提取/导出/核验时间）。M1预测463324血管体素，M4全部填充，未知=0、mask外命名=0，29种正输出；这是旧auto_complete行为，不能称100%正确。没有参考标签或参考mask参与预测，临床准确率null。
- 9项runtime检查全通过：输入/分割/语义shape及affine一致、单位mm、二值mask、无mask外标签、整数支持ID、非空mask与节点、节点均在mask、置信度有限。另8项溯源/回读检查全通过：快照和输出hash、原数据/源码/权重不变、校准文件一致、runtime通过、无精度/原trainer等价性宣称、四阶段returncode=0、世界坐标回转；24183节点独立RAS sidecar回转误差1.137e-13 voxel。
- 真实权重hash：M1 checkpoint_best.pth=643a8e53e25c002766ec76fb33b89e28804bd544e9e2bdab9e75913fb4c9955e；GNN=3e049b66c80072b09bac0828f6154e647ac88eaa9e018a565fb2c9bf016e3166。软件版本保留118包锁（torch2.3.1+cu121、nnunetv2 2.6.2），seed=123，未承诺跨GPU逐bit一致。
- 执行命令：`.venv/Scripts/python.exe tools/run_legacy.py native --config configs/legacy/native_7001_v1.json --output artifacts/WO-006/20261009-0558-native7001-v2`；最终runner补全旧校准sidecar自动溯源并禁止子进程写入旧源码目录的bytecode cache，py_compile通过，未重复GPU推理（预测算法未改）。原执行快照和当前工具的元数据/缓存策略修订明确区分。
- 证据：artifacts/WO-006/20261009-0558-native7001-v2/{report.json,verification.json,run_manifest.json,input_record.json,m1_architecture.json,provenance_addendum.json,node_world_ras.csv,m1/7001_mask.nii.gz,m2/,m3/,m4/7001_multiclass.nii.gz,snapshots/,m1.log,m2.log,m3.log,m4.log}。核对全部本轮进程已结束、无GPU遗留；D盘余量约136.6GiB。没有上传临床数据或推送远端。
- 后续：WO-017逐语料配对与排除登记，再由WO-007患者去重、冻结评价；保留本例为工程回归，不能用其结果调阈值后声称独立测试。原trainer材料仍为真实缺口，不因适配通过改称原训练复现成功。
- 结单：由本owner通过work_orders.py finish提交真实report，生成看板；check_project.py核验18张工单/12条文献errors=[]，完成证据均存在、依赖无环，日志artifacts/WO-006/project-check-20261009-0558.log。后续按下一小时有界增量认领WO-017，未将本轮工程成功写成准确率提升。
