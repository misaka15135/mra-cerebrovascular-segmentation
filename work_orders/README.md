# 工单看板

`ticket.json` 是状态事实源；此表由 `tools/work_orders.py board` 生成。协作规则见 [WORKFLOW](WORKFLOW.md)。

当前路线： [outcome-v2](../research/04_roadmap.md)。先读活动队列；历史材料仅作参考。

## 活动队列

| ID | 工单 | 状态 | 优先级 | 依赖 | 角色 | 生命周期 |
| --- | --- | --- | --- | --- | --- | --- |
| WO-015 | [按当前误差查新并转最小实验](015_literature_update/task.md) | ready | 3 | WO-000 | research | active |
| WO-026 | [独立身份与专家参考认证](026_independent_certification/task.md) | blocked | 1 | WO-025 | evaluation | active |

## 已完成基础与交付

| ID | 工单 | 状态 | 优先级 | 依赖 | 角色 | 生命周期 |
| --- | --- | --- | --- | --- | --- | --- |
| WO-000 | [项目接手与研究系统](000_handover/task.md) | done | 0 | — | coordinator | active |
| WO-001 | [Python与CUDA环境安装及工程烟雾测试](001_environment/task.md) | done | 0 | WO-000 | engineering | active |
| WO-003 | [全语料角色识别、重复候选与manifest](003_corpus_manifest/task.md) | done | 0 | WO-000 | data | active |
| WO-004 | [统一标签字典与稀疏监督覆盖](004_labels/task.md) | done | 0 | WO-003, WO-005 | data | active |
| WO-005 | [患者空间、裁剪网格与中心线对齐](005_physical_space/task.md) | done | 0 | WO-003 | geometry | active |
| WO-006 | [六月端到端推理复现及限制](006_legacy_reproduction/task.md) | done | 0 | WO-001, WO-005 | engineering | active |
| WO-016 | [3D Slicer安装与场景核验](016_slicer/task.md) | done | 1 | WO-000 | engineering | active |
| WO-017 | [全语料空间配对、代理覆盖与曲线排除登记](017_corpus_projection/task.md) | done | 0 | WO-004, WO-005 | data_geometry | active |
| WO-019 | [按最终准确率重排路线、工单与小时调度](019_outcome_replan/task.md) | done | 0 | WO-000 | coordinator | active |
| WO-020 | [把已核验数据接成实际训练接口](020_training_inputs/task.md) | done | 0 | WO-019, WO-004, WO-005, WO-017 | data | active |
| WO-021 | [实现最小数值评价并签工程训练协议](021_minimum_protocol/task.md) | done | 0 | WO-019, WO-004, WO-005, WO-017; 签收: WO-020 | evaluation | active |
| WO-022 | [搭建自主轻量双头三维网络与推理入口](022_voxel_model/task.md) | done | 0 | WO-020, WO-021 | model | active |
| WO-023 | [完成首轮真实训练与开发集误差报告](023_first_experiment/task.md) | done | 0 | WO-022 | experiment | active |
| WO-024 | [按实际误差选择一个改进并做公平消融](024_evidence_ablation/task.md) | done | 1 | WO-023 | model | active |
| WO-025 | [冻结候选并交付全自动三维标注与验证边界](025_final_validation/task.md) | done | 1 | WO-023, WO-024 | evaluation | active |

## 历史参考与被替代工单（不调度）

| ID | 工单 | 状态 | 优先级 | 依赖 | 角色 | 生命周期 |
| --- | --- | --- | --- | --- | --- | --- |
| WO-002 | [十月正式基线与ThreeLoss材料登记](002_missing_baseline/task.md) | blocked | 0 | WO-000 | coordinator | reference |
| WO-007 | [冻结患者划分与分层评价实现](007_evaluation/task.md) | ready | 0 | WO-004, WO-005, WO-017 | evaluation | superseded |
| WO-008 | [段级几何GraphSAGE可比基线](008_segment_baseline/task.md) | todo | 1 | WO-004, WO-005, WO-007 | model | superseded |
| WO-009 | [A2双侧联合路线与置信度保护](009_symmetric_routes/task.md) | todo | 1 | WO-008 | decoding | superseded |
| WO-010 | [局部TOF与段级几何图融合](010_image_graph/task.md) | todo | 1 | WO-008 | model | superseded |
| WO-011 | [keep/add/cut连接真实性离线评分](011_connection_scoring/task.md) | todo | 1 | WO-008 | model | superseded |
| WO-012 | [直接多类三维体素网络对照](012_voxel_baseline/task.md) | todo | 1 | WO-004, WO-005, WO-007 | model | superseded |
| WO-013 | [同骨干拓扑分割与接口消融](013_topology_ablation/task.md) | todo | 2 | WO-007, WO-008 | model | superseded |
| WO-014 | [胜出方案跨折与独立域验证](014_independent_validation/task.md) | todo | 2 | WO-008, WO-009, WO-012 | evaluation | superseded |
| WO-018 | [vesselFM固定权重与三维空间接口对照](018_vesselfm_interface/task.md) | todo | 2 | WO-006, WO-007, WO-008 | model | superseded |
