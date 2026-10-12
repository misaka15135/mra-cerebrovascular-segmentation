# WO-024 工作日志

2026-10-11由WO-019创建outcome-v2工单；尚未执行，未训练、未产生成绩。后续每轮追加时间/owner/命令/证据/失败/下一步。

## 2026-10-12 · position-20261012 · 物理位置单因素实现与预登记

按tool next认领024，023已经done/无训练worker；coordinator/heartbeat在本轮，其他015和用户未提交文件不碰。新增完整affine的FOV归一化RAS位置3通道，整图center/extent仅输入影像几何，不用语义/参考mask。训练与image-only滑窗共用函数，padding清零。共同基线初值及torch随机状态精确保留，新增卷积通道零初始化；网络其余部分/损失/采样/阈值不动。旧checkpoint默认image-only加载保持兼容。旧运行source_snapshot不变，现新runner/infer路径已扩到本工单声明。

5项位置测试通过：旋转非等距全affine、等价翻转重索引与世界镜像、重叠位置/padding/平移、公共初值/RNG/有效新通道梯度、checkpoint及仅影像滑窗恢复（缺affine拒绝）；4项原模型/忽略标签/AdamW/空间导出兼容测试通过。

预登记固定18640步/5完整验证窗口，对应既有基线相同五轮，基线未验证尾部1393步不参与选择；wall双方上限7200s，暖缓存不能宣称算法效率收益。固定基线37 eligible类和15案例；单seed20261011，先独立两例20步/120s安全探针，不接续其权重至正式实验。具体配置ras_position_v1.json，≥1pp Top1、macro不降及配对CI要求保留；不承诺提升。

安全探针实际20步完成4.36s，GPU分配峰值0.386GiB；新坐标核训练后finite且非零、checkpoint恢复已测，无开发调参。正式候选hidden launcher70940/worker42968，现场1136实际优化步，新checkpoint1100步已保存；前100步病例/采样种类/有效与语义voxel数逐步与原基线完全相同，防止把采样变更混入单因素。初始loss candidate 5.986885071、baseline 5.986865997仅初值核验。输入/协议SHA匹配、seed/软件/source snapshot登记，source提交d2101b7c3478a3c050519b48b0272f1cb4088b4f。预算18640步/7200s，每3728完整验证15；正式从头同seed初始化、不恢复probe，误差收益尚未产生。证据startup_evidence.json/probe_verification.json；GPU工单锁保留跨后台，短锁收尾释放。

轻量健康检查 2026-10-11T23:50:43.623052+00:00：真实worker/父进程/ras-position命令吻合，2176步、活动203.9s，checkpoint存在，GPU峰值0.386GiB/CPU现场约2.07GiB；优化日志较startup1136步正常推进。首次完整验证尚未到3728步；仅已知非确定性warning，无失败。不重复启动/修改源码/查新，GPU claim保留。观察health.jsonl。

轻量健康检查 2026-10-12T00:54:55.009175+00:00：worker/父进程/命令匹配，训练11184步，已完整2轮15例开发验证，当前11184步原网格image-only验证日志仍更新；CPU现场约4.50GiB，checkpoint存在，stderr仅已记录warning。验证期间step不变正常，不依据中途分数改配置/阈值/停止规则，不重复启动或改源码；待预登记5完整窗口后比较。观察health.jsonl，GPU锁保留。

## 2026-10-12 · position-20261012 · 候选训练结束与固定权重补评

worker已退出；18640实际优化步、latest SHA与summary一致，GPU峰值0.386GiB。4完整15例窗口，最后18640仅13/15，runtime completed表示预算任务结束，不表示完整验收。实际wall7215.406s（超过7200s约15.406s，来自验证/导出粗粒度deadline检查）；严格同2小时总成本对照未满足，保留原预登记，不改写成成功。

在查看缺失两例分数之前另登记只补固定18640权重的2例image-only推理，预算1200s、CPU审计900s；不追加训练、不改变阈值/模型/选择窗口。补评合并另存，原13例summary/旧best/最新权重不覆盖；选择来自五个共同完整窗口，补评成本单列。分析器仅扩ticket与hash绑定外部选checkpoint合同，旧023默认行为和既有报告保留；本工单声明扩展该共享工具，原训练已结束才修改。bootstrap按同case/约束组配对，固定37支持类分母一致，10k次/seed20261012；CI条件于开发选checkpoint，不含选择/seed不确定性、不是认证患者CI。8项空间/兼容/配对/不完整窗口拒绝测试通过。文件evaluation_supplement_contract.json。

后台补评/对照launcher72432、实际worker76532，phase=native_output_error_audit，原latest18640 step SHA已验证，推理日志启动且OS父进程一致。命令tools/analyze_outcome_errors.py --registration configs/outcome_v2/ablations/ras_position_v1.json --manifest artifacts/WO-020/20261011-first-inputs/training_manifest.json --cache artifacts/WO-020/20261011-first-inputs/cache --baseline-run artifacts/WO-023/20261011-train58-resume --candidate-run artifacts/WO-024/20261012-position58 --output artifacts/WO-024/20261012-position-comparison --owner position-20261012 --supplement-seconds 1200。source3acf92e，CPU审计预算900s，未有完整配对结论；checkpoint引用原权重，不续训。证据comparison_startup.json，ticket入口更新，旧训练入口另存training_progress；GPU工单锁跨后台保留。

## 2026-10-12 · position-20261012 · 首seed对照核验、追加一个冻结机制配对seed

后台补评/审计154.235s完成（补两例推理125.078s），全部5窗口/15例可消费。13项首seed证据核验通过，verification.json。最佳18640：Top1 29.0146%→73.4879%，固定37类macro13.0488%→40.6521%；15/0获益/受损，条件性约束组bootstrap95%差值CI [42.9345,46.0641]个百分点。二值Dice64.5977%→70.1029%；同名对侧错误27.0584%→6.2766%，但参考曲线漏分2.7830%→6.0853%上升，负面代价必须保留。严格原2h预算仍失败/主协议全部条件=false，不改写为通过；独立临床精度null。

按正收益追加最多2seed/总8h规则，只追加1个新seed20261012的control+position配对，机制/损失/采样/阈值冻结，共同初值从头。固定18640步/5窗口、双方暖缓存且同9000s wall上限（2.5h，包括完整验证，明示延长），先control再position单GPU串行。首seed约7344.844s，加配对上限18000s和保守CPU审计1800s，总上限27144.844s<28800s；不再自动追加第三seed或超预算重试。配置ras_position_replication_seed20261012.json先登记。若第二seed收益不稳或伤害增大，保留两者并据证据选择/限制候选，不扩架构。

本工单后续在codex/wo024-position-ablation分支，未覆盖其他015/用户未提交内容。串行controller只修改owned artifacts；真实child PID/runtime/完整窗口核验后进入下一个run；无其他聊天/Agent。9项位置/恢复/配对与串行命令一致性验证通过。尚不结WO-024，待追加seed再决定冻结。

确认配对后台controller51568（launcher80856），对照实际worker38244/launcher51060，现场2698优化步、latest存在，seed20261012/58病例/原manifest SHA核验；位置run尚未启动。全部子命令与stdout/stderr登记process_history.json，controller runtime附actual child_runtime；控制组完整5窗口+CPU审计后才开始候选。source417fa2d045ce0d441e6c9bff1b8ffd7d6ac1371e，startup_evidence.json绑定源码/环境/config。GPU锁跨配对保留，短锁释放；未更改首seed阈值或添加第三机制。

## 2026-10-12 · position-20261012 · Windows状态发布冲突与有预算恢复

健康检查最初观测control9464步仍活跃，随后runtime变为failed，读取child_runtime出现KeyError（状态转换），不能静默当健康。实际control9552步在runtime.tmp→runtime.json遇PermissionError WinError5，controller止步；文件属性Archive非只读，两进程已退出，未启动位置组。exception保存interrupted.pt模型/optimizer/scaler/CPU-CUDA-numpy RNG，step9552 SHA45ddd9b50ac7628d6b8647f103fc2911551b0ee209c79446b10f947b462d6e77。

共享读取可能短暂拒绝Windows replace；新增独立atomic_io仅对Win5/32/33有限重试≤2s，永不先删除目标，永久权限/磁盘错误仍失败。JSON及checkpoint发布采用此层，冻结training_inputs.py未改（字节hash与原source_snapshot绑定一致），不重建缓存/改变数据协议。训练、controller、CPU审计同用；原数据/原输出不覆盖。真实Win32读句柄禁止DELETE共享的测试重现锁并验证等待释放后原子成功；14项有限重试/恢复累计预算/历史view/配对/位置兼容检查通过。检查源码hash时首次键使用斜线而实际manifest为反斜线，产生KeyError；仅检查器归一化key后通过，不冒称数据hash失败。

原control累计controller2736.406s保守上取2737s，续9088优化步与6263s（9000-2737），恢复9552精确状态，0步重放。先前两完整验证沿只读view合并，后续3窗口与metrics无缝接续；早期best权重仍可正确选择。位置组从同seed新初值开始，9000s/18640步未扩大，全campaign原<8h预算不变。原失败JSON、日志及权重保留，恢复另root；不从0重跑或无限重试。合同io_recovery_contract.json、recovery config。

恢复已核验：controller53400/launcher64288，实际control worker69352/launcher58540，首日志9553、现场11184，latest存在，0重放。CUDA/optimizer/scaler/numpy与torch RNG由9552保存状态续；sourcec1da2c81b4038e6a611e7fc0b2f3977f4875084f与atomic_io hash在run_manifest/source_snapshot登记。当前到11184整幅验证正常，JSON发布未再失败。新root startup_evidence.json，旧失败root/日志不覆盖，ticket指向新controller；GPU锁保留，短锁释放。

## 2026-10-12T05:42:03.0809972Z · position-20261012 · 轻量健康检查

恢复配对controller 53400身份/父子命令核验通过；已按登记顺序完成control及control_audit，当前position实际worker 54608，优化7456步后整幅验证持续产生病例日志。checkpoint存在，controller累计5721.09s（此前2737s另计），候选预算仍9000s。stderr仅已知CUDA非确定性警告。观察写入artifacts\WO-024\20261012-seed20261012-pair-recovery\health.jsonl；不新增GPU任务、不修改运行源码、不据中途指标调参，保留WO-024资源锁。


## 2026-10-12 13:59:00 Asia/Shanghai · position-20261012 · 轻量健康检查

读取当前文档/工单与git/claims后，动态runtime核验controller 53400、worker 54608及父子命令通过。候选由上轮7456推进至11184，第三轮整幅验证已开始，checkpoint于05:58:21 UTC更新；无异常堆栈，仅既有CUDA非确定性警告。controller累计6738.38s（旧2737s另计），9000s候选预算不变，资源锁保留。证据artifacts\WO-024\20261012-seed20261012-pair-recovery\health.jsonl；继续后台原任务，不启动其他GPU工作、不修改源码或调参。


## 2026-10-12 14:59:12 Asia/Shanghai · position-20261012 · 轻量健康检查

按当前ticket动态核验controller 53400、候选worker 54608及父子命令，已推进至登记终步18640。第五轮整幅15例验证仍在逐例输出，checkpoint存在/06:52:31 UTC更新，stderr仅已有CUDA非确定性警告。controller累计10351.89s（包含control/审计，不是候选单任务时长；旧2737s另计），候选仍守9000s。健康观察artifacts\WO-024\20261012-seed20261012-pair-recovery\health.jsonl；不把终步验证当停滞，不重训或改源码，待原controller完成配对审计再选择冻结候选。GPU工单锁保留。


## 2026-10-12 16:03+ Asia/Shanghai · position-20261012 · 配对完成与研究结单

当前runtime completed，原controller/训练/审计进程均结束，stdout PAIR COMPLETE，未杀进程。68项只读审计通过：两组18640/五完整15例窗口、早轮并列选择、源码/data/protocol/classmap/摘要/权重hash、9552恢复累计预算、首100采样、37类及参考长度一致；verification.json+verify.py可复查。第二seed Top1 28.9756%→72.1959%、macro12.8090%→41.3444%，15/0命名获益/受损，条件性CI+41.9773～44.4635pp。负结果：Dice71.9218%→67.1136%（15例均降），漏分4.5022%→6.0639%；同名对侧27.5275%→6.8535%。

control含2737s旧失败总5828.531s，position7998s，同9000s/无补评，第二轮协议通过；首轮7200s失败保留。全campaign保守21265.782s<8h。冻结合格确认轮seed20261012 best14912 SHA057cb7e5de2117f54336ad77671b1cf9f21bc29bb34db8efcb79ecd0805c0cc7，不按跨seed最大分数挑选/融合，不再追加训练。报告artifacts/WO-024/20261012-closeout/report.md。独立精度null，临时组/参考未认证，CI不含epoch选择/seed不确定性。下一025单命令/完整affine/Slicer交付。结单元数据脚本首次缺PYTHONPATH产生ModuleNotFoundError，尚无写入；设置src后重试，不影响实验或证据。
