# 工单与多人/多Agent协作协议

看板入口：`README.md`；每个 `NNN_slug/` 含 `task.md`（目标/验收/依赖）、`ticket.json`（状态/认领/写路径）和 `log.md`（追加记录）。状态仅用todo/ready/in_progress/blocked/done；依赖未完成的todo不可认领。

## 认领与交付

```powershell
.venv\Scripts\python.exe tools\work_orders.py next
.venv\Scripts\python.exe tools\work_orders.py claim WO-003 --owner data-alice
# 实施、针对性验证、追加该工单log.md
.venv\Scripts\python.exe tools\work_orders.py finish WO-003 --owner data-alice --status done --evidence artifacts/WO-003/run/report.json
.venv\Scripts\python.exe tools\work_orders.py board
```

认领工具以原子目录锁保护选择；检查前置依赖、其他工单的写路径和同GPU资源。路径独立的工作可以同时认领。一个ticket只有一个owner；协作者开子工单或在日志中登记评审，不能直接顶替。

共享状态、文献台账、决策文件修改前用 `lock coordinator --owner <name>`，完成后 `unlock`。自动推进整轮也持 `heartbeat` 锁。锁没有自动过期强抢；发现陈旧锁先核对owner日志/PID/输出，确认进程已结束再显式解除并记录原因。

本地锁只适用于共享这一个文件系统的协作。远程多人应使用Git分支/PR或真正共享协调服务；不得误认为该锁跨机器有效。Git接入后，一工单一分支/工作树；原临床数据由manifest定位，避免复制到工作树。

## 工单内容标准

目标、非目标、证据基础、依赖、owner、可写路径、输入输出合同、步骤、验收、风险/预算/停止规则、逐轮记录不可缺。产物路径写入完成证据；只改状态不算完成。

日志每轮包括Asia/Shanghai时间、操作者、选择依据、输入/命令、改动、验证与失败、产物、下一步。耗时长的进程记录PID及资源锁，下一轮优先接续。受阻工单标blocked并给具体材料，不停止整个项目。

## 角色与接口

| 角色 | 独占目录 | 上下游接口 |
| --- | --- | --- |
| data | src/mra/data | 病例manifest、规范标签、reference覆盖掩码 |
| geometry | src/mra/geometry | 完整物理坐标、polyline、junction、segment图 |
| model | src/mra/models | Top-K候选、uncertainty、统一标签映射 |
| decoding | src/mra/decoding | KEEP/缺失/不连通状态、最终段标签 |
| evaluation | src/mra/evaluation | 冻结split、逐病例/逐类结果、CI |
| research | research/ | 有来源的文献卡、实验假设、路线决策 |
| coordinator | work_orders/与共享状态 | 依赖/锁/合并/每小时调度 |

新文件接口建议含schema_version；变更须附迁移说明并标记受影响工单。只为后续协作预留角色，不代表本轮已启动多个Agent。


## outcome-v2 生命周期与调度（2026-10-11）

执行状态仍为todo/ready/in_progress/blocked/done；新增独立lifecycle=active/reference/superseded。缺省active兼容旧工单。
reference/superseded保留原status/evidence，不自动认领、不算已完成；新活动工单不能靠退休旧依赖“假放行”。恢复旧工单必须持coordinator显式修改lifecycle并记录理由。
看板分别列活动队列、已完成基础、历史参考。next/claim只消费active且依赖done的工单。每个工单自己的task/ticket/log是默认责任路径，ticket.write_paths声明实现/产物独占范围。
WO-021可先独立开发指标，completion_dependencies=[WO-020]由工具在finish done时强制检查，签协议须绑定WO-020真实交付，不能因两个工单同时ready而跳过绑定。普通dependencies约束开工，completion_dependencies额外约束签收；未满足签收条件可继续实现或finish ready交回队列，不能伪结done。公共看板/决策/状态统一coordinator；GPU工单resource=gpu，只能单重任务。
