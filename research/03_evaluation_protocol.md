# outcome-v2 评价规划（数值实现与签协议待WO-021）

这是新路线的评价设计，不是已验证结果。旧完整草案与WO-007实施历史保留在history/20261011_before_outcome_v2/03_evaluation_protocol.md；既有split_guard/proposal_v3继续消费。

## 首次训练仅需的评价

| 指标 | 参考/分母 | 必须报告的限制 |
| --- | --- | --- |
| 主：病例等权、mm长度加权命名Top1 | 所有支持且可评价参考曲线长度；预测漏分/unknown/背景计错 | 曲线参考，不是密集体素真值；两种权重分别报 |
| 代理Macro-Dice与语义accuracy | coverage且非conflict/非excluded支持体素 | 只代表投影覆盖区域；类表固定，支持为空为null，不能填1 |
| 血管Dice/recall | 已有二值参考mask及可用影像域 | 未专家复核的存量参考；命名收益和分割收益分开 |
| unknown与risk/coverage | 所有预测血管和参考可评价曲线，两种覆盖口径 | 不拒绝argmax与拒绝后成绩并报，不能只留高信心点 |
| 运行成本 | 峰值显存/内存、时间、失败/人工输入 | 首跑推理只接TOF与物理网格，无参考提示 |

首次输入0.6mm代理半径预先固定；新类表由WO-020产出，未知/不支持不当背景负监督。数值实现必须覆盖手算、空类、未知、非等距与空间错误。
类宏平均使用预先冻结eligible支持类名单及每类支持数；每例无支持记null且汇总报样本数。病例等权与全局长度加权不可混称。具体采样积分/插值边界定义WO-021在运行前落盘。

## 放行与独立性

WO-021生成单独engineering_protocol.json绑定scope、proposal_v3、policy、训练manifest与classmap的SHA；只有它允许feasibility_only训练。旧scope/proposal的training_ready=false保持，不改历史字段。
使用58train/15validation临时约束组；不认证患者独立，训练统计只在train，选择epoch看validation。完整身份/密集真值/十月代码不阻止工程可行性研究。
Fudan来源及关联别名继续隔离；test10/披露17仅回归。未来可信患者对应/新参考须另起范围与协议，不追溯调整本轮成绩。

## 训练后与最终阶段

WO-023给逐case/类完整结果与误差归因，首版模型是未来消融对照。WO-024才追加整约束组配对bootstrap95%CI，临时组件不能叫患者CI；预设开发目标命名Top1提高≥1个百分点且固定支持类macro不降，负结果也保留。ECE/HD95/拓扑等按实际错误补充，不是首跑阻塞条件。
WO-025冻结候选后完成工程交付，独立临床精度认证另列；需要身份隔离和参考等级合格。缺该证据不得声明最终密集解剖准确率已提升。
