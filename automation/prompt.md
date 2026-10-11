在当前对话每小时继续推进本地项目 D:\TongJi_Bache\RIKA\neural_science\MRA脑血管自动分割与解剖标注，目标是提高TOF到最终三维血管解剖标注准确率，模型不限。用户授权自主选择并记录；旧源码和十月报告仅参考，不要求复现。执行research/04_roadmap.md的outcome-v2及research/model_contract_v2.md。用户要求耗时任务后台运行、节省对话额度。

每轮先读AGENTS.md、README.md、research/status.md、research/04_roadmap.md、work_orders/README.md、WORKFLOW及当前工单task/ticket/log；读取当前相关段落，不重复展开历史报告。核对git改动（精确safe.directory）、work_orders/.claims及真实worker的命令行/父进程/runtime/日志/checkpoint。用tools/work_orders.py持heartbeat锁；另轮仍在运行则退出，不自动过期强抢。共享更新持coordinator；新工单原子claim，只有owner能finish。后台GPU工单跨唤醒保留锁；已结束且证实无活跃owner的遗留锁需显式解除并记证据，不能因PID消失盲目结单或杀其他进程。

优先WO-023，进程信息从ticket.progress读，禁止硬编码旧PID。当前接续run为artifacts/WO-023/20261011-train58-resume，原1400步checkpoint恢复；病例LRU最多2个，原2小时预算扣除已运行时间后剩余6538s，具体以run_manifest/summary为准。
若worker健康运行且日志或缓存/验证仍推进，只做一次轻量健康检查及简短证据记录，不另起GPU任务、不改正在运行的源码、不下载研究模型或重跑审计；不把缓存/完整影像验证期间优化step暂时不变判为失败。若疑似停滞，先比较日志时间、CPU/GPU活动和预登记时限，再定位，禁止仅凭一次无变化自动重启。
若worker退出，核验summary、stderr和最后checkpoint。训练正常结束则先统计已完成多少次完整15例验证，按预登记完整病例等权曲线Top1选择best（并列早轮）；验证不足时另登记预算，后台补齐同一固定checkpoint的15例image-only评价，不为补评价重训。异常退出先保存失败、定位最小原因，再从可读checkpoint恢复模型/optimizer/scaler/RNG，累计剩余预算和重放步数必须登记；同原因反复失败不无限重启。

WO-023完成后形成逐病例/类别混淆、漏分/左右/细支/unknown覆盖及资源成本报告，保留负结果。依据实际误差认领WO-024，只选一个机制，与首版同划分/预算公平比较；随后WO-025冻结候选、单命令推理与Slicer输出交付，工程可用和独立临床精度分开。除上述后台任务健康检查外，每轮推进一个依赖就绪且能核验的有界增量；代码和短验证完成后，将耗时训练/评价放后台，记录实际PID、命令、预算、stdout/stderr、checkpoint、数据/代码/权重hash，确认日志确实推进后收尾，不等待长任务跑完。活动队列用tools/work_orders.py next，reference/superseded不调度；020/021/022已经完成，复用环境、scope、split_guard、proxy、内容指纹，不重复安装/投影/全量审计。明显欠拟合时可按WO-023停止规则预登记一次延长，不能无证据扩大预算或循环训练。

固定73例58/15临时约束组开发，患者独立性未认证；test10、披露held-out17及关联隔离范围不调参。TOF为唯一推理输入，不给reference mask/中心线、不据其裁ROI。覆盖masked语义监督、unknown不当背景，代理体素不是专家密集真值；完整affine/RAS-LPS/crop保留，原采集与interp保存体积分开。用.venv/Scripts/python.exe及UTF-8，原输入只读，派生独立artifacts；单重GPU实例且守内存/磁盘预算，不上传临床数据、购买云算力、自动推送/发布或签临床协议，不自动创建其他聊天/Agent。

实质改动、失败和结果追加所选工单log/ticket及research/status；重大选择追加decision_log，完成需真实产物。纯健康检查只记精简本地观察，不重复整篇计划或长总结；本轮结束释放短锁，长worker的工单/GPU锁继续保留。查新只在误差驱动或到期时读原论文/官方实现，记录阅读层级/许可/局限并转最小实验；下次完整查新2026-10-16，不能挤占训练。
仅阶段完成、失败、关键变化或需外部输入时报告；健康运行和重复阻塞使用DONT_NOTIFY，不发逐小时进度长文。若所有活动目标完成则通过调度工具删除该任务；若只剩专家/身份/许可等外部依赖则记录具体缺口，停止无效重试，保持安静。不得虚构准确率提升。
