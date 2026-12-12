# 第 9 组 MRA 分割与标注代码导览

[第9组_专综材料](第9组_专综材料/)保留旧组交接包的源码、配置、依赖清单和原始说明，目录结构及文件内容按原包保留。[model-metadata](model-metadata/)另存模型配置和校准记录，供审阅时核对。现项目的模块定义见[项目 README](../README.md#2-项目框架)。

## 先看单病例流水线

1. 从[端到端编排](第9组_专综材料/scripts/orchestrator/run_e2e_pipeline.py)和 [Demo 配置](第9组_专综材料/config/e2e_demo_native_full.yaml)入手。流程按病例运行，输入 TOF-MRA NIfTI，依次生成二值掩膜、骨架和图 CSV、节点标签、体素多类 NIfTI。运行记录写入 `e2e_run_report.json`。
2. 对照[旧组总说明](第9组_专综材料/README.md)和 [Demo 启动脚本](第9组_专综材料/demo/run_e2e_demo.sh)追踪命令行参数及产物路径。默认 Demo 关闭 M0 预增强，M1–M4 构成主链。
3. 用[终点评估脚本](第9组_专综材料/scripts/orchestrator/evaluate_e2e_terminal_metrics.py)和[几何与拓扑指标实现](第9组_专综材料/scripts/segmentation/nnunet/nnunetv2/evaluation/vessel_geometry_topology_metrics.py)核对二值 Dice、逐类 Dice、clDice、HD95 和拓扑误差的口径。

## 对照现有 agent 框架

| 旧组环节 | 现框架位置 | 审阅重点 |
| --- | --- | --- |
| M0 预增强 | M1 掩膜调整前的可选图像增强 | [预增强脚本](第9组_专综材料/scripts/modules/pre_enhancement_module.py)提供整幅图像预处理参考。局部 ROI 提示、改动约束和版本回退由现框架定义。 |
| M1 二值分割 | S0 初始化 | [nnU-Net 调用脚本](第9组_专综材料/scripts/modules/nnunetv2_modelfolder_segmentation.py)展示模型目录解析、病例输入命名和掩膜输出。现 S0 还需要保存概率图 `P0` 与坐标变换。 |
| M2 骨架建图 | M2 拓扑构建 | [建图实现](第9组_专综材料/scripts/core/graph_builder.py)用 skan 提取骨架分支，输出 `*_branch_data.csv`、`*_nodes.csv`、`*_edges.csv`。旧图以骨架分支端点为节点，现 M2 还需构造以血管段为节点的线图。 |
| M3 GNN 标注 | M3 解剖标注 | [推理](第9组_专综材料/scripts/gnn/infer_gnn.py)产生校准后的 Top-K 候选，[结构化解码](第9组_专综材料/scripts/gnn/gated_decode_lib.py)结合邻接及左右侧约束选标签。两者可作为现 M3 候选生成和低置信度复核的基线。 |
| M4 体素标签还原 | 验证后的标签导出 | [体素传播](第9组_专综材料/scripts/core/propagate_labels.py)在二值掩膜内做最近种子传播与平滑，继承掩膜网格的仿射矩阵。Demo 还配置了带最低种子置信度和距离上限的 `auto_safe` 产物。 |

旧组交接代码可提供分割、建图、标注和导出基线。现框架的 M4 全图筛查、M5 错误定位与修复路由，以及 VLM 复核和候选版本验证仍需实现。

### 接口细节

- **坐标和标注粒度。** 旧图的 `x_mm/y_mm/z_mm` 是按体素间距缩放的轴坐标，转为 RAS 时应回到原图仿射矩阵。旧 GNN 以骨架节点为标注单位，其输入特征和权重都和该表示绑定。审阅参考见[建图实现](第9组_专综材料/scripts/core/graph_builder.py)和[特征构造](第9组_专综材料/scripts/gnn/feature_factory.py)。
- **候选和最终标签。** `model_score` 和 `model_margin` 记录结构化解码前的模型 Top-1 概率与前两名差值。启用解码时，`label_id_baseline` 保留原预测，`label_id` 写入解码结果。将这些字段接给 agent 复核时，需要保留各自的语义。审阅参考见[推理输出](第9组_专综材料/scripts/gnn/infer_gnn.py)。

## 训练、标签与模型配置

| 要查的内容 | 文件 |
| --- | --- |
| GNN 样本、训练和校准 | [样本准备](第9组_专综材料/scripts/gnn/prepare_gnn_dataset.py)、[训练入口](第9组_专综材料/scripts/gnn/train_gnn.py)、[温度校准](第9组_专综材料/scripts/gnn/calibration_lib.py)、[实验配置](第9组_专综材料/config/gnn_experiments/) |
| Fudan / VesNet 标签整理 | [中心线标签库构建](第9组_专综材料/scripts/fudan/build_newvesnet_centerline_label_db.py)、[中心线标签到节点的匹配](第9组_专综材料/scripts/fudan/assign_vesnet_centerline_semantic_to_nodes.py)、[类 ID 表](第9组_专综材料/data/fudan/lists/fudan_class_id_table.json)、[名称别名配置](第9组_专综材料/config/fudan_vessel_label_aliases.yaml) |
| nnU-Net Dataset116 模型配置 | [数据集定义](model-metadata/nnunet-dataset116/dataset.json)、[预处理和模型计划](model-metadata/nnunet-dataset116/plans.json)，来自原 `nnUNetTrainer_Vessel__nnUNetPlans__3d_fullres` 模型目录 |
| GraphSAGE P4-1 模型配置 | [训练摘要](model-metadata/graphsage-p4-1/train_summary.json)、[校准记录](model-metadata/graphsage-p4-1/calibration.json)，来自原 `artifacts/gnn_centerline_native_20260514/sage_ce_cwpow04_best/`，其中校准温度在验证集拟合得到 `T = 0.8221` |

## 归档范围与复现条件

- 微信交接包的同名正文目录是本归档的来源，`__MACOSX` 内为 macOS 压缩元数据。
- 归档收录全部 32 个 Python 源文件、2 个 Shell 脚本、7 份 YAML，以及依赖、原说明、标签定义和 4 份补充模型元数据。病例影像和清单、逐病例数据指纹、模型权重、报告与答辩幻灯片留在原包。
- 旧说明包含完整 Demo 运行命令。复现需要从原包补齐 Demo 影像与分割、标注权重，并配置可用的 `nnUNetv2_predict` 和自定义 `nnUNetTrainer_Vessel`。旧包提供分割调用器与评估扩展，目录中查不到该 trainer 的实现。建图还直接依赖 `skan`，VesNet 脚本直接依赖 `pyvista`，两者都未列在旧组的 [requirements.txt](第9组_专综材料/requirements.txt) 中。
