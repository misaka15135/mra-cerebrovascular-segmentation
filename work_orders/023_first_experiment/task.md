# WO-023 · 完成首轮真实训练与开发集误差报告

## 目标与依据

尽快产生可比较的新模型结果和失败案例，以证据决定下一条改进。
依据用户2026-10-11无需复现历史方案的授权；共同设计合同见[model_contract_v2](../../research/model_contract_v2.md)。历史实验/标签约束保留。

## 接口、依赖与分工

依赖：WO-022；角色experiment；resource=gpu；owner由工具原子认领。输入为已冻结scope/partition及上游工单带hash交付，原输入只读。可写路径以ticket.json为准，公共文档持coordinator；可写本工单task/ticket/log是默认工单责任。
输出：固定seed/config训练checkpoint+hash、逐epoch与case/类结果、混淆表、覆盖/拒绝曲线、错误病例Slicer可读体积；明确仅开发可行性。
非目标：复现六月/十月论文数字、补齐旧trainer、把代理当专家真值；角色仅预留，不自动创建Agent。

## 实施

先2例overfit≤500步检查可学习性，再58train/15val首轮有界训练；主seed20261011，运行前固定epoch选择为val病例等权长度Top1、并列取更早epoch。同一网络初始未训练输出只作sanity，不把其低分当有意义技术优越性；新模型自身是后续改进对照，不必须跑旧方案。

## 验收与必要验证

不使用reference作为推理输入，15验证例完整原网格输出与数值报告；记录哪些错来自漏分/类别混淆/左右/细小支/未知覆盖。列支持类与失败病例，不能只报最好例。预算/weights/seed/protocol/data/software/命令均登记；至少有可读取checkpoint与恢复证据。
使用.venv/Scripts/python.exe、UTF-8；每次实验登记输入/划分/版本/hash/seed/命令/软件/资源与失败，产物放artifacts/WO-023/<run-id>/。没有产物不得结done。

## 预算与停止

2例≤30分钟/500步；首轮≤60epoch且≤2 GPU小时，时限先到即停止保存。短跑明显欠拟合可预登记延长≤8 GPU小时一次，不能声称2小时必收敛。长任务登记worker PID/log/checkpoint和资源锁跨唤醒保留。
无有效监督/不学习先定位接口；超预算或验证连续10次无提升止损并保留结果。没有新精度则如实报告，不空转转回历史审计。
每小时完成一个有界增量；跨时任务保存worker PID、stdout/stderr、checkpoint、预算和锁，后续唤醒只接续。日志追加而不抹掉负结果。
