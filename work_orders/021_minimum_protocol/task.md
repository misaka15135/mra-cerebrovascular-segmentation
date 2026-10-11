# WO-021 · 实现最小数值评价并签工程训练协议

## 目标与依据

用最小评价合同支持真实训练；患者最终独立验证、全部拓扑/校准指标不再作首跑前置。
依据用户2026-10-11无需复现历史方案的授权；共同设计合同见[model_contract_v2](../../research/model_contract_v2.md)。历史实验/标签约束保留。

## 接口、依赖与分工

依赖：WO-019, WO-004, WO-005, WO-017；角色evaluation；resource=CPU；owner由工具原子认领。输入为已冻结scope/partition及上游工单带hash交付，原输入只读。可写路径以ticket.json为准，公共文档持coordinator；可写本工单task/ticket/log是默认工单责任。
输出：数值指标代码、手算fixture与小例回读、hash绑定engineering_protocol.json；标明feasibility_only=true和patient_independence_verified=false。
非目标：复现六月/十月论文数字、补齐旧trainer、把代理当专家真值；角色仅预留，不自动创建Agent。

## 实施

本工单可独立认领开始指标开发；ticket的completion_dependencies=[WO-020]由finish done强制检查，签工程训练协议前必须消费其真实验收manifest/classmap。

可与WO-020独立编写数值评价；完成时等待其manifest/classmap验收并绑定hash。实现沿支持曲线的mm长度加权命名Top1与case等权Top1；有覆盖代理Macro-Dice/accuracy、二值参考Dice/recall、语义unknown/覆盖。预先固定类集合、空支持政策和0.6mm半径。

## 验收与必要验证

已知/未知预测、全空参考、缺类、非等距曲线和邻近不连通fixture分母有手算答案；主命名分母含所有可评价参考长度，漏血管/拒绝计错。无支持类为null并固定eligible类表，不记满分；语义与血管成绩分开。协议标明代理不是密集专家真值，仅授权工程训练。
使用.venv/Scripts/python.exe、UTF-8；每次实验登记输入/划分/版本/hash/seed/命令/软件/资源与失败，产物放artifacts/WO-021/<run-id>/。没有产物不得结done。

## 预算与停止

CPU≤30分钟/增量；首版bootstrap/ECE/HD95/topology均可后补，不能因其未完成阻止WO-022短跑。
任何自动方法读reference作为推理条件或选择测试阈值即拒绝；没有WO-020交付时仅实现指标，不伪签完整协议。
每小时完成一个有界增量；跨时任务保存worker PID、stdout/stderr、checkpoint、预算和锁，后续唤醒只接续。日志追加而不抹掉负结果。
