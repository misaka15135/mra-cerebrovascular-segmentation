# WO-007 执行记录

## 2026-10-09 · heartbeat-20261009-0458 · 依赖补全

- 新增WO-017前置：投影后端与7001单例通过不能证明语料监督可用。冻结评价需逐病例空间/覆盖/曲线排除清单及患者身份分组证据；未选择主半径，不使用既有test或held-out17调参。未实施本工单评价代码。

## 2026-10-09 · codex-root · 初始化

- 已建立目标、依赖、路径和验收。
- 状态：todo；实际执行结果后续追加。

## 2026-10-10 15:24 · heartbeat-20261010-1524 · 生产闭包与临时工程划分

WO-007第一增量：生产划分守卫接入已冻结198资产/329版本与4个同内容must-link，194约束组件；23项单元测试、16项实际清单/消费校验通过。58/15临时开发分配共73份train来源；Fudan82及4份同影像train别名共86资产隔离，test10仅回归，10份onlytof MRB暂不分配、19无语义NIfTI排除。组件不是患者，训练协议和数值评价仍待完成。
WO-017持锁结done之后原子认领本工单，公共记录持coordinator。源绑定范围SHA 28ff65349dbe96b63390e6b054e7341129be9c30fcb6007e7aa721700c3c3554。命令为.venv/Scripts/python.exe -m unittest discover -s tests -p test_evaluation.py -v（23/OK）；.venv/Scripts/python.exe -m mra.evaluation.split_guard --scope <固定scope> --policy configs/splits/engineering_proposal_v1.json --output artifacts/WO-007/20261010-1524-grouping/proposal_v2；verify_partition.py实际PID50580，parent9640，16检查全部通过。无GPU/临床payload重读/训练或预测，146派生样本仅合成provenance记录。
验证覆盖传递闭包/次序/重复边、遗漏/未知key、alias隔离、regression禁开发、329版本及patch继承、排除版本不晋级、假患者/准确率/训练晋级拒绝、实际source/policy/implementation SHA篡改拒绝。16项中的coherent_fold_flip_rejected实际只改asset赋值并保持其他表，因此验证的是分配表不一致拒绝，不能单独称所有记录一致修改时的抗篡改测试；生产load另与确定性提案逐字段比较。源/report阅读层级与SHA见verification。23项单元测试首次21通过、增加患者/计数检查后23通过，无临床全量测试重复。
DEC-030是自主保守选择。held-out17完整病例表缺失只限制独立评价，不把现有train标注说成缺数据。训练协议未完成，未解除模型工单前置依赖。后续需加权/空支持/unknown分母、bootstrap数值合成测试、标签/代理版本/半径固定与协议hash；取完后新版本冻结训练许可，独立患者声称继续禁止。

2026-10-10本轮提交后合同核验与恢复：提交f4262b4后Git将新split_guard.py/config换行为CRLF，load_partition按合同拒绝旧v2提案。SHA和LF归一字节证明仅换行变化；保留拒绝记录，按最终实际字节重新生成proposal_v3，16项核验通过，分配逐字段与v2相同。23项测试代码语义经换行等价SHA绑定，不重复已通过单元测试。当前唯一提案为artifacts/WO-007/20261010-1524-grouping/proposal_v3/partition_proposal.json，完成增量依据binding_recovery/completion_evidence.json。 未重投影/重解码临床数据，WO-017范围不变；WO-007仍ready，数值指标/协议下一增量。

## 2026-10-11 · 写权限恢复与原owner中断清理

16:31原owner heartbeat-20261010-1631已认领后执行策略变为read-only。随后唤醒仅只读核查，无法落盘实现/日志或释放锁；数值评价、bootstrap和训练协议没有完成，不把唤醒次数计作工作进展。现在写权限恢复，CIM核验未见python/pythonw/curl/Slicer进程，scope/partition3绑定哈希不变。按原owner完成ready并生成看板，随后解除原coordinator/heartbeat锁；非自动过期强抢，不覆盖用户未跟踪文档。恢复证据artifacts/WO-007/20261011-write-access-recovery/recovery_evidence.json。下一增量仍为数值指标/unknown空类/整约束组重采样及工程协议冻结，training_ready=false，无新模型准确率。


## 2026-10-11 · 重规划迁移

此工单退出自动调度，历史task/status/evidence均保留，不伪结done。 lifecycle=superseded；承接工单=WO-020, WO-021。共享协调owner=replan-20261011；旧快照research/history/20261011_before_outcome_v2/tickets.json。
