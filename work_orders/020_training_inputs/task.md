# WO-020 · 把已核验数据接成实际训练接口

## 目标与依据

让新网络直接读取TOF和已有监督，复用已有空间/投影产物，不再全量审计或补旧材料。
依据用户2026-10-11无需复现历史方案的授权；共同设计合同见[model_contract_v2](../../research/model_contract_v2.md)。历史实验/标签约束保留。

## 接口、依赖与分工

依赖：WO-019, WO-004, WO-005, WO-017；角色data；resource=CPU；owner由工具原子认领。输入为已冻结scope/partition及上游工单带hash交付，原输入只读。可写路径以ticket.json为准，公共文档持coordinator；可写本工单task/ticket/log是默认工单责任。
输出：training_manifest.json、classmap.json、train/validation输入清单与hash、patch采样器、小例输入探针；标注ignore和导出unknown区分。
非目标：复现六月/十月论文数字、补齐旧trainer、把代理当专家真值；角色仅预留，不自动创建Agent。

## 实施

读取冻结scope和proposal_v3，用load_partition消费校验；58/15明确传承约束group。先两例再只准备首轮开发子集；按需提取TOF/复用mask与0.6mm代理，full affine回读。冻结显式新train index→legacy ID表，不照搬旧模型head。

## 验收与必要验证

两例真实影像+mask+coverage/target/conflict/excluded正确对应；原生与非等距/旋转合成fixture和空标签通过；所有训练/验证行及派生patch不得跨约束组；无test/quarantine进入开发；采样包含命名/无命名/随机区域，不能全为标签中心裁块。
使用.venv/Scripts/python.exe、UTF-8；每次实验登记输入/划分/版本/hash/seed/命令/软件/资源与失败，产物放artifacts/WO-020/<run-id>/。没有产物不得结done。

## 预算与停止

CPU单实例，先两例≤20分钟、内存目标≤8GiB，D盘剩余≥30GiB；剩余影像缓存按有界批次接续。只处理开发使用资产，不重新生成178份投影。
源hash/网格/角色或同组泄漏不符即隔离对应行并停止交付；不把需要复核的单病例问题扩展为全项目缺数据。
每小时完成一个有界增量；跨时任务保存worker PID、stdout/stderr、checkpoint、预算和锁，后续唤醒只接续。日志追加而不抹掉负结果。
