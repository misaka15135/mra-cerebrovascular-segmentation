# 基于 MRA 影像的脑血管分割与标注 — 项目程序包

同济大学计算机科学与技术学院 · 专业综合项目 · 2354178 陈美希、2351880 郑淑涵、2351758 穆映雪

本包为 **可运行测试** 的精简代码发布：保留 E2E 四模块主链路、**分割 + 标注** 两套最终部署权重、单病例 Demo 数据（`7001_TOF`）。

**GitHub 源仓库**：https://github.com/Mecy9/MRA_MajorProject  
**提交包生成日期**：2026-06-19

---

## 1. 功能概述

| 模块 | 功能 | 本包内容 |
|------|------|----------|
| **M1** | nnU-Net ThreeLoss 血管分割 | `scripts/modules/nnunetv2_modelfolder_segmentation.py` + **Dataset116 权重** |
| **M2** | 骨架建图 | `scripts/core/graph_builder.py` |
| **M3** | GraphSAGE + gated branch pooling 标注 | `scripts/gnn/infer_gnn.py` + **P4-1 GNN 权重** |
| **M4** | 体素多类标签还原 | `scripts/core/propagate_labels.py` |
| **编排** | 单病例 E2E | `scripts/orchestrator/run_e2e_pipeline.py` |

### 最终部署模型（两套）

| 环节 | 模型 | 路径 | 指标（论文/报告口径） |
|------|------|------|----------------------|
| **分割 M1** | nnU-Net v2 · `nnUNetTrainer_Vessel` · ThreeLoss · `3d_fullres` · fold 0 | `data/fudan/nnUNet_data/nnUNet_results/Dataset116_FudanNativeTrainAll/nnUNetTrainer_Vessel__nnUNetPlans__3d_fullres/fold_0/checkpoint_best.pth` | 复旦 72 例测试 **Dice≈0.956** |
| **标注 M3** | GraphSAGE · `sage_ce_cwpow04_best` · `gated_pooling_side` | `artifacts/gnn_centerline_native_20260514/sage_ce_cwpow04_best/gnn_model_best.pt` | test10 **acc 0.8401** · macro-F1 **0.5589** |

---

## 2. 环境要求

### 2.1 Python 环境（`mra_env`）

```bash
conda create -n mra_env python=3.10 -y
conda activate mra_env
# 先装与本机 GPU 匹配的 PyTorch 与 torch-geometric（见 https://pytorch.org）
pip install -r requirements.txt
```

自检：

```bash
python -c "import yaml,numpy,pandas,scipy,skimage,networkx,nibabel,torch,torch_geometric; print('mra_env ok')"
```

### 2.2 硬件建议

- **完整 E2E（M1–M4）**：Linux + NVIDIA GPU（M1 约 1 分钟/例，M2–M4 约 1 分钟/例）
- **仅 M2–M4**：CPU 可跑，但本提交包测试入口为**完整四模块**

### 2.3 可选工具

| 组件 | 用途 |
|------|------|
| **3D Slicer** | 查看 `multiclass.nii.gz` 三维结果（可选） |

---

## 3. 目录结构

```text
MRA_MajorProject/
├── README.md                          # 本说明
├── requirements.txt                   # mra_env 依赖
├── .env.example                       # 路径变量模板（可选）
├── config/
│   └── e2e_demo_native_full.yaml      # 完整 E2E 配置（分割+标注）
├── scripts/
│   ├── orchestrator/run_e2e_pipeline.py
│   ├── modules/                       # M0–M4 模块包装
│   ├── core/                          # 建图、体素传播
│   ├── gnn/                           # GNN 训练/推理
│   └── segmentation/                  # nnU-Net 评估扩展
├── data/
│   ├── demo_cases/7001_TOF/7001_TOF.nii.gz   # Demo 输入 MRA（1 例）
│   └── fudan/
│       ├── lists/fudan_class_id_table.json
│       └── nnUNet_data/nnUNet_results/…/checkpoint_best.pth
├── artifacts/
│   └── gnn_centerline_native_20260514/sage_ce_cwpow04_best/
│       └── gnn_model_best.pt
├── demo/
│   └── run_e2e_demo.sh                # ★ 完整 E2E 一键测试
└── outputs/                           # 运行输出（自动创建）
```

---

## 4. 快速测试（完整 E2E）

在包根目录执行（需 GPU，**激活 `mra_env` 即可**）：

```bash
conda activate mra_env
bash demo/run_e2e_demo.sh 7001_TOF
```

说明：

- 输入：`data/demo_cases/7001_TOF/7001_TOF.nii.gz`
- 配置：`config/e2e_demo_native_full.yaml`（M1 真实分割 + M3 P4-1 标注）
- 输出：`outputs/e2e_demo/7001_TOF/`

验收文件：

```text
outputs/e2e_demo/7001_TOF/module1_segmentation/7001_TOF_mask.nii.gz
outputs/e2e_demo/7001_TOF/module4_label_restoration/7001_TOF_multiclass.nii.gz
outputs/e2e_demo/7001_TOF/e2e_run_report.json
```

等价命令：

```bash
python scripts/orchestrator/run_e2e_pipeline.py \
  --config config/e2e_demo_native_full.yaml \
  --case_id 7001_TOF \
  --input_mra_dir data/demo_cases/7001_TOF \
  --output_base_dir outputs/e2e_demo
```

---

## 5. 与本包未包含的内容

- 复旦 82 例全库影像与训练中间产物
- 完整 `artifacts/` 实验记录与消融结果

---

## 6. 引用论文（补充调研）

Chen L et al. *Automated Intracranial Artery Labeling using a Graph Neural Network and Hierarchical Refinement.* MICCAI 2020. [arXiv:2007.14472](https://arxiv.org/abs/2007.14472)

---