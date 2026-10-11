# 调查研究系统

本系统以“问题 → 证据 → 假设 → 实验 → 决策 → 工单”为主线。首次建立：2026-10-09（Asia/Shanghai）。可用 Markdown 阅读，JSON 供工具和 Agent 使用，无需在线服务。

| 文件 | 使用方法 |
| --- | --- |
| `01_current_state.md` | 区分当前磁盘事实与历史报告结论 |
| `02_technology_review.md` | 比较已核验技术与对本任务的适用条件 |
| `03_evaluation_protocol.md` | 在开发前冻结评价口径和成功/停止标准 |
| `04_roadmap.md` | 阶段门槛、优先级和实验矩阵 |
| [model_contract_v2.md](model_contract_v2.md) | outcome-v2当前模型输入/监督/输出与资源预算合同；旧方案仅参考 |
| [05_data_readiness.md](05_data_readiness.md) | 已有标注数据、弱监督训练就绪与最终评价参考的范围 |
| `literature.json` | 文献台账：链接、日期、阅读层级、局限、对应工单 |
| `search_log.md` | 查询、访问失败及下一轮检索范围 |
| `experiments.json` | 实验登记；结果未产生时不能填成绩 |
| `decision_log.md` | 自主决定和替代方案的可追溯记录 |
| `status.md` | 人类与自动唤醒共同读取的当前状态 |

新增论文先回答：它解决分割、连接、命名还是回填？输入是原始影像还是人工中心线/真值 mask？类别及监督匹配吗？代码和数据真可获得吗？本机能跑什么规模？它对应哪一个可证伪假设？没有这些信息的“新模型”暂不升为主线。

后续模型统一使用 `src/mra/` 的接口；实验配置放 `configs/`，输出放 `artifacts/`。论文中的分数仅用于理解方法，不跨数据集直接排准确率名次。
