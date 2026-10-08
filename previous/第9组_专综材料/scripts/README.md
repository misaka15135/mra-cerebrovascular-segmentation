# scripts 目录说明

## 核心（按功能分层）

- `core/`
  - `graph_builder.py`：Module2 图构建
  - `propagate_labels.py`：Module4 体素标签还原
  - `pipeline_case.py`：单病例轻量串联
- `gnn/`
  - `infer_gnn.py`：Module3 GNN 推理
  - `train_gnn.py`：GNN 训练
  - `prepare_gnn_dataset.py`：GNN 数据准备
- `labeling/`
  - `make_node_gt.py`：节点 GT 构建
  - `label_graph.py`：规则标注
- `common/`：公共函数
- `modules/`：E2E 模块包装器
- `segmentation/`：Module1 分割框架源码
  - `nnunet/`：nnUNet v2 项目代码
  - `umamba/umamba/`：U-Mamba 代码（基于 nnUNet 变体）
- `orchestrator/`：E2E 编排与一键检查
- `visualization/`：模块级可视化脚本

## 归档（历史/实验/运行脚本）

- `archive/experiments/`：分支感知、稠密化、旧版实验脚本
- `archive/runners/`：旧版 Windows/批处理/联调 runner
- `archive/tools/`：数据整理与一次性工具脚本
- `archive/docs/`：旧版脚本说明文档

说明：归档脚本保留以便追溯，不参与当前 E2E 主链默认执行。
