# MRA 三维血管自动分割与解剖标注：结果导向开发工作区

目标：提高从原始 TOF-MRA 得到的三维血管解剖标签准确率。用户于 2026-10-09 确认模型不限，并授权离开期间自主选择、记录依据。2026-10-11用户明确历史材料仅参考、无需复现；当前采用outcome-v2直接影像双头三维网络路线，先形成真实训练闭环，再按误差改进。已有基础继续复用，尚未证明新方案精度提升。

2026-10-12工程里程碑WO-020～025已完成：本机[单命令推理及Slicer说明](configs/outcome_v2/release/README.md)。开发命名改善与一次历史回归均保留；历史9可评价Top1 46.61%、二值Dice44.56%，1例参考待复核。最终独立临床三维精度尚未认证，见WO-026外部证据工单及[最新状态](research/status.md)。

## 从这里开始

| 入口 | 内容 |
| --- | --- |
| [研究系统](research/README.md) | 现状、文献证据、路线比较、评价协议、实验登记与决策 |
| [现状与证据审计](research/01_current_state.md) | 两代方案的差异、文件结构、数据与复现缺口 |
| [优化路线与里程碑](research/04_roadmap.md) | 按收益、监督条件和本机资源排序的行动计划 |
| [新模型设计合同](research/model_contract_v2.md) | TOF输入、监督/unknown、开发范围与8GB预算 |
| [工单看板](work_orders/README.md) | 依赖、状态、认领和多人/Agent 协作规则 |
| [环境说明](environment/README.md) | 安装、核验、可运行范围和限制 |
| [每小时推进规则](automation/README.md) | 唤醒后如何选工单、记录结果并避免重复运行 |
| [当前状态](research/status.md) | 已完成、阻塞项和下一步 |

## 工作区结构

```text
previous/第9组_专综材料/  六月交付源码、配置、旧权重及单例 Demo（保留原样）
Fudan82_usable/          82 个原始 MRB 场景包（保留原样）
Data0713_116/            77 个 train MRB、10 个 test MRB、29 个 onlytof 文件
research/               调研系统和实验/决策记录
work_orders/            独立工单、日志、状态及认领锁
environment/            环境依赖、版本快照及硬件核验摘要
tools/                  审计、安装、环境自检和工单管理工具
src/mra/                后续新实现，按数据/几何/模型/解码/评价分层
configs/                后续新实验配置，与旧版配置隔离
tests/                  有意义的空间、评价、数据泄漏和协作机制测试
artifacts/              本地审计、日志、推理结果（不进 Git）
datasets/               后续派生缓存（不进 Git）
software/               本地 Slicer 与安装包（不进 Git）
```

原始临床数据和大权重留在本地；新代码、研究文本和工单可版本管理。所有结果必须标明来自原报告、当前实测还是待验证假设。
