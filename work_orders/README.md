# 工单看板

`ticket.json` 是状态事实源；此表由 `tools/work_orders.py board` 生成。协作规则见 [WORKFLOW](WORKFLOW.md)。

| ID | 工单 | 状态 | 优先级 | 依赖 | 角色 |
| --- | --- | --- | --- | --- | --- |
| WO-000 | [项目接手与研究系统](000_handover/task.md) | done | 0 | — | coordinator |
| WO-001 | [Python与CUDA环境安装及工程烟雾测试](001_environment/task.md) | done | 0 | WO-000 | engineering |
| WO-002 | [十月正式基线与ThreeLoss材料登记](002_missing_baseline/task.md) | blocked | 0 | WO-000 | coordinator |
| WO-003 | [全语料角色识别、重复候选与manifest](003_corpus_manifest/task.md) | done | 0 | WO-000 | data |
| WO-004 | [统一标签字典与稀疏监督覆盖](004_labels/task.md) | done | 0 | WO-003, WO-005 | data |
| WO-005 | [患者空间、裁剪网格与中心线对齐](005_physical_space/task.md) | done | 0 | WO-003 | geometry |
| WO-006 | [六月端到端推理复现及限制](006_legacy_reproduction/task.md) | done | 0 | WO-001, WO-005 | engineering |
| WO-007 | [冻结患者划分与分层评价实现](007_evaluation/task.md) | ready | 0 | WO-004, WO-005, WO-017 | evaluation |
| WO-008 | [段级几何GraphSAGE可比基线](008_segment_baseline/task.md) | todo | 1 | WO-004, WO-005, WO-007 | model |
| WO-009 | [A2双侧联合路线与置信度保护](009_symmetric_routes/task.md) | todo | 1 | WO-008 | decoding |
| WO-010 | [局部TOF与段级几何图融合](010_image_graph/task.md) | todo | 1 | WO-008 | model |
| WO-011 | [keep/add/cut连接真实性离线评分](011_connection_scoring/task.md) | todo | 1 | WO-008 | model |
| WO-012 | [直接多类三维体素网络对照](012_voxel_baseline/task.md) | todo | 1 | WO-004, WO-005, WO-007 | model |
| WO-013 | [同骨干拓扑分割与接口消融](013_topology_ablation/task.md) | todo | 2 | WO-007, WO-008 | model |
| WO-014 | [胜出方案跨折与独立域验证](014_independent_validation/task.md) | todo | 2 | WO-008, WO-009, WO-012 | evaluation |
| WO-015 | [2026方法深读与持续查新](015_literature_update/task.md) | ready | 3 | WO-000 | research |
| WO-016 | [3D Slicer安装与场景核验](016_slicer/task.md) | done | 1 | WO-000 | engineering |
| WO-017 | [全语料空间配对、代理覆盖与曲线排除登记](017_corpus_projection/task.md) | done | 0 | WO-004, WO-005 | data_geometry |
| WO-018 | [vesselFM固定权重与三维空间接口对照](018_vesselfm_interface/task.md) | todo | 2 | WO-006, WO-007, WO-008 | model |
