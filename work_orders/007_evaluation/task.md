# WO-007 · 冻结患者划分与分层评价实现

状态事实源：[ticket.json](ticket.json)。角色：evaluation；优先级P0；依赖：WO-004, WO-005, WO-017。

## 目标

落实患者隔离、长度/类/体素/拓扑/校准指标，记录真值层级。

WO-004的7001投影仅工程试点；先取得WO-017逐病例几何/覆盖/排除版本，再结合患者去重冻结评价输入。未复核曲线须保留状态，允许的弱监督范围在协议明确登记；投影半径只可由患者隔离开发集选择，不以test10/已披露held-out17的覆盖或成绩优化。

## 验收

split检查阻止泄漏；已披露17例作回归；病例bootstrap；unknown与background分离；数值合成例验证加权与空类；协议冻结hash。

## 可写路径

- `src/mra/evaluation/`
- `configs/splits/`
- `tests/test_evaluation.py`
- `research/03_evaluation_protocol.md`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-007/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。

## 第一实施增量交接

WO-007第一增量：生产划分守卫接入已冻结198资产/329版本与4个同内容must-link，194约束组件；23项单元测试、16项实际清单/消费校验通过。58/15临时开发分配共73份train来源；Fudan82及4份同影像train别名共86资产隔离，test10仅回归，10份onlytof MRB暂不分配、19无语义NIfTI排除。组件不是患者，训练协议和数值评价仍待完成。
生产实现src/mra/evaluation/split_guard.py，固定配置configs/splits/engineering_proposal_v1.json；唯一当前提案proposal_v2/partition_proposal.json和verification.json。首版提案在源码最终绑定与Git换行物化之前形成，保留历史，不供消费；v2使用实际Windows字节冻结。严格患者独立接口拒绝、training_ready=false。下一步数值评价与明确弱监督训练合同，工单尚未满足完整验收，不结done。

2026-10-10本轮提交后合同核验与恢复：提交f4262b4后Git将新split_guard.py/config换行为CRLF，load_partition按合同拒绝旧v2提案。SHA和LF归一字节证明仅换行变化；保留拒绝记录，按最终实际字节重新生成proposal_v3，16项核验通过，分配逐字段与v2相同。23项测试代码语义经换行等价SHA绑定，不重复已通过单元测试。当前唯一提案为artifacts/WO-007/20261010-1524-grouping/proposal_v3/partition_proposal.json，完成增量依据binding_recovery/completion_evidence.json。 未重投影/重解码临床数据，WO-017范围不变；WO-007仍ready，数值指标/协议下一增量。
