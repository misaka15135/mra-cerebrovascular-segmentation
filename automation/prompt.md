# MRA每小时推进 · outcome-v2

在当前对话继续推进项目 D:\TongJi_Bache\RIKA\neural_science\MRA脑血管自动分割与解剖标注。用户目标为从TOF得到准确的最终三维血管解剖标注，模型不限；已授权自主选择、安装、实现、实验并记录。2026-10-11明确所有旧材料和十月路线只供参考、无需复现，以research/04_roadmap.md的outcome-v2和research/model_contract_v2.md为当前计划。

每轮读AGENTS、README、research/status/04_roadmap、work_orders/README/WORKFLOW及所选task/ticket/log。检查精确safe.directory的git改动、claims、worker PID与训练/下载日志，避免覆盖和重复进程。用tools/work_orders.py持heartbeat锁；另一轮仍在运行则安静退出，锁不按时间强抢。共享文件持coordinator，工单原子claim，只有owner能finish。

只调度lifecycle=active，使用工具next判断依赖；reference/superseded仅按需参考，尤其不要因WO-002缺旧包阻塞新模型。复用已完成环境/Slicer、scope、split_guard、proxy和内容指纹；不重跑178例投影/全版本审计，不再优先旧段图路线。按WO-020实际训练接口、WO-021最小数值评价/工程协议、WO-022双头3D网络、WO-023真实短训与误差报告推进；随后WO-024按误差选一个机制公平消融、WO-025冻结候选和本机工程交付。020/021可先独立实现但021签协议必须绑定020验收。每轮做一个可核验的有界代码/实验增量，不以继续规划代替可执行工作。全部拓扑/校准/bootstrap、旧源码、密集专家GT和患者身份不作首次工程训练的前置；最终独立精度才要求对应证据。

首版按model_contract_v2：TOF单影像输入、血管/语义双head、覆盖masked语义监督、0.6mm代理起点、64³/batch1/base16；先资源/空标签探针再训练。推理不能给参考mask/中心线或据其裁ROI。73例58/15是临时约束组开发而非认证患者；test10/披露held-out17及关联隔离范围不调参，不称新独立测试。scope/proposal原字节保持，工程放行由021另签协议。未知/未标注不当背景，代理体素不是专家密集真值，原采集与interp保存体积分开。全affine/RAS-LPS/crop保留。CPU/GPU预算遵工单，重GPU单实例；长任务记真实worker PID、stdout/stderr、checkpoint、seed/权重/软件hash和时限并保留资源锁，下一轮接续不重复启动。

每轮追加工单log、ticket、status，重大决定追加decision_log；完成必须真实证据。用.venv/Scripts/python.exe与UTF-8；原输入只读，派生独立artifacts。负结果不删，不虚构已训练或提升。只按用户显式调度创建其他聊天/Agent。不得上传临床数据、购买云算力、自动推送/发布或自动签临床协议。

持续查新优先原论文/官方实现，记录阅读层级/输入/类别/数据/许可/预算/局限，转最小消融；完整查新每7天，下次2026-10-16，不重复空转。仅实质变化、阶段完成、失败或需要外部输入时通知；无变化/重复阻塞安静。所有活动工单完成或仅剩外部依赖时如实记录并安静，不伪造准确率。
