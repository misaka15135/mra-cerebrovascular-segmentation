# WO-023 工作日志

2026-10-11由WO-019创建outcome-v2工单；尚未执行，未训练、未产生成绩。后续每轮追加时间/owner/命令/证据/失败/下一步。

## 2026-10-11 · train-20261011 · 首轮58/15训练开工

022已真实200步、5步恢复、整幅开发影像输出验收，原子认领本工单gpu。两例同patch平均loss下降但开发单例Top1低，不能冒称泛化达标；本工单从随机初始化开始58例训练，15例只作完整开发评价，不用test10或Fudan隔离范围，不要求补旧材料。

预先配置configs/outcome_v2/runs/first58.json：seed20261011，64³/batch1/base16，AdamW1e-3；每例64patch，58例3728步为一轮、最多60轮223680步，含缓存/验证的wall-clock上限7200s；每3728步原网格image-only评价15例、curve Top1等权选best（同分保留早轮）、10次无改善停。预算到只保存已有checkpoint；验证不完整不参与best选择，不伪造全15成绩。

独立数据输入/最小协议/模型分别本地提交f36a264、231f7e4、4ed538a，临床原输入和冻结scope/partition不改；首启动链同一branch逐单提交。正式worker启动前合并master、重新签与稳定字节相符的工程协议（同逻辑口径、历史协议保留），登记run_manifest/PID/日志/checkpoint/code快照。gpu claim跨唤醒保留；下一小时只检查worker/runtime，不重复启动。


## 2026-10-11 · 正式后台训练已启动并核验

Start-Process -WindowStyle Hidden启动venv launcher12344，真实worker68516；UTF-8/PYTHONPATH=src。命令tools/train_outcome.py --manifest artifacts/WO-020/20261011-first-inputs/training_manifest.json --protocol artifacts/WO-023/20261011-train58-supervisor/engineering_protocol.json --cache artifacts/WO-020/20261011-first-inputs/cache --output artifacts/WO-023/20261011-train58 --ticket WO-023 --owner train-20261011 --mode train --cases 58 --steps 223680 --max-seconds 7200 --validation-interval 3728。现场已观察613实际优化步、10训练病例，不把configured58写成已完成58。latest.pt已存在，runtime=running；CPU逐例懒缓存期间最后step不更新属于正常，先看stdout和PID。完整15例验证在每3728步，当前未完成验证，不假填新开发精度。stdout/stderr和startup_evidence路径见ticket.progress，GPU工单锁跨唤醒保留，heartbeat/coordinator短锁本轮收尾后释放。源代码提交e3706a9与source_snapshot绑定；post-merge旧scope/partition消费通过，新协议另存23/supervisor，21原协议保留。

## 2026-10-11 · train-20261011 · 恢复后台训练与内存修复

用户授权继续停止任务，先核验无python训练worker、缓存没有缺cache.json目录；延续本owner GPU claim并通过工具显式刷新heartbeat/coordinator短锁。其他WO-015未提交改动和用户文档不触碰。旧worker安全停止前1416步，最近checkpoint1400步；恢复将重做16步，旧日志不删。病例sampler改为LRU最多2个，淘汰显式关闭memmap，完整开发验证前清空；模型/损失/seed/split/protocol不变。直接执行源码内LRU函数验证容量、命中顺序、映射关闭、已复制batch有效、清空共5项通过，证据resume_preflight.json。原运行已消耗661.953s，恢复预登记6538s和剩余222280步，累计活动训练/缓存/验证预算不超过原7200s（进程初始化另记）；后台隐藏启动，保留GPU锁，后续只检查实际进程/日志。尚无完整15例验证或准确率提升。

恢复已核验：launcher50344/真实worker47612，现场1600步，新latest.pt在1600步可读取，SHA256 18bfe8ee5639e2343d6ee8eac119be3cd957c57593cdb31e775b3c0b001b12e8；CPU现场2183340032B、GPU峰值0.383GiB。网络/optimizer/scaler/RNG由原1400检查点恢复，seed和manifest/protocol校验通过。source_snapshot绑定提交1aa843639b9a912fd574e11b697177f26ef3f36b。证据artifacts/WO-023/20261011-train58-supervisor/resume_evidence.json；新stdout/stderr使用resume前缀，旧日志/检查点完整保留。用户额度紧张，本轮不等待训练结束，不重跑全量测试或查新；GPUclaim跨后台保留，短锁释放。

## 2026-10-11 23:42 Asia/Shanghai · train-20261011 · 首轮预算训练结束，启动固定输出误差审计

实际worker退出且runtime/summary为completed_budgeted_run，最新checkpoint SHA与summary一致。终步20033，本接续18633实际优化步；累计wall约7200.813s，最后patch/检查导致超过7200s约0.813s，如实保留。5次完整15例验证（3728/7456/11184/14912/18640），预登记Top1选14912步best，病例等权曲线Top1 0.2901457313；非独立精度，不与两例单probe跨数据比较技术收益。

无需补推理/重训，复用best对应的完整原网格输出作CPU误差分析；预算900s，输出病例/类/曲线毫米混淆、漏分/unknown/同名对侧错误、二值/覆盖与hash。远端命名组不能替代实测小管径，未测明确null/false。源码tools/analyze_outcome.py，手算分解/双侧混淆/空支持测试与compile通过，并将导出NIfTI采样Top1逐例与训练评价一致性作为实际运行验收。原输入只读，其他工单/用户改动未触碰，不重复查新。训练完成证据training_completion.json；后台分析保留WO-023锁，尚未结done，待报告完成验收。

后台CPU分析launcher61476/worker78352，现场已处理15/15且stderr为空；真实日志推进、未重新训练或加载GPU。命令/预算/启动证据analysis_startup.json，运行时入口已替换ticket.progress，原训练入口另存training_history。当前最佳15例二值Dice 0.645977；完整归因报告产生后再验收结单。

最终验收：CPU审计21.453s，全部15例导出标签采样Top1与训练评价逐例一致；40类报告/逐曲线/混淆/15输出hash已保存，12项最终核验通过。best14912：病例等权Top1 29.0146%、二值Dice64.5977%、Recall88.1591%；37支持类macroTop1 13.0488%。池化曲线漏分2.7830%、同名对侧错误27.0584%、unknown0（阈值0不等于确定）。细血管管径未测；远端组仅作命名分组。

验收元数据首次JSON写入因numpy.bool_不能序列化失败，finish正确拒绝缺证据，没有结单；先前f25559e提交标题过早写Accept，实际仅中间分析登记。现显式转原生bool修复，全部checks重核并保存completion_evidence.json；不重跑训练/推理。工单按工程结果签收，不是临床精度，下一就绪024优先物理位置单因素假设，收益待证实。
