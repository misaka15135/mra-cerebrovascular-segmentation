# Fudan 数据集组织与更新说明

本文用于统一说明：

1. 当前仓库中有哪些 Fudan 相关 dataset；
2. 每个 dataset 大致如何产生；
3. 当有新增补全 `.mrb` 时，应该如何纳入；
4. 训练策略上应“补旧 dataset 重跑”还是“新开 dataset 编号”。

---

## 1) 当前有哪些 dataset（基于 `nnUNet_raw`）

位置：`data/fudan/nnUNet_data/nnUNet_raw`

- `Dataset102_Fudan`
  - `imagesTr=41, imagesTs=10`
  - 早期标准 Fudan 数据集（由 staging volumes/labels 组装而来）
- `Dataset103_FudanNativeMini`
  - `imagesTr=5, imagesTs=0`
  - 小样本调试集（历史遗留，当前未见对应自动化构建脚本）
- `Dataset104_FudanNativeFull`
  - `imagesTr=41, imagesTs=10`
  - 当前主基线“原始 full”版本（后续 105/106 基于它派生）
- `Dataset105_FudanNativeFull_Module0`
  - `imagesTr=41, imagesTs=10`
  - 基于 104，应用 Module0（Frangi+融合）后得到
- `Dataset106_FudanNativeFull_ClipOnly`
  - `imagesTr=41, imagesTs=10`
  - 基于 104，应用 Module0 v2（clip-only）后得到
- `Dataset114_FudanNativeFull_Tr41Val10`
  - `imagesTr=51, imagesTs=0`
  - 将 104 的 Tr+Ts 合并成训练池，并写自定义 split（train=41, val=10）用于受控验证

> 说明：`test` 口径在项目里约定固定为 `7001-7010`，用于可比评估。

---

## 2) 这些 dataset 如何产生（脚本映射）

- `.mrb` 解压与基础质检  
  - `data/fudan/extract_mrb_qc.sh`
  - `data/fudan/qc_fudan_extracted.py`
- 从 staging 组装原始 nnUNet dataset（102 类流程）  
  - `data/fudan/scripts/assemble_dataset102_fudan.sh`
  - `data/fudan/scripts/write_dataset102_json.py`
- 104 -> 105（Module0）  
  - `data/fudan/scripts/run_fudan104_module0_baseline_train.sh`
- 104 -> 106（clip-only）  
  - `data/fudan/scripts/run_dataset106_cliponly_from104.sh`
- 104 的 Tr41+Val10（构建 114）  
  - `data/fudan/scripts/run_train104_threeloss_train41_val10.sh`

---

## 3) 新补全 `.mrb` 的纳入方式（当前约定）

### 3.1 原始文件组织

- 固定测试集（不变）：`data/fudan/test` 仅保留 `7001-7010`
- 持续增量训练集：`data/fudan/train`（允许编号不连续）

### 3.2 清单维护

统一使用：

```bash
python data/fudan/scripts/update_fudan_case_lists.py
```

会自动刷新：

- `data/fudan/lists/test_cases_fixed.txt`
- `data/fudan/lists/test_cases_available.txt`
- `data/fudan/lists/train_cases_dynamic.txt`
- `data/fudan/lists/train_missing_ids.txt`
- `data/fudan/lists/fudan_cases_manifest.csv`

---

## 4) 关键问题：补旧 dataset 还是新开编号？

结论建议（按项目组织）：

- **不要修改既有已发布 dataset 编号（104/105/106/114）内容**
  - 原因：这些编号已经对应已有训练结果、评估报告、E2E 记录；
  - 如果直接在原编号中补样本，会破坏实验可复现性和横向可比性。
- **新增样本时，开新编号**
  - 做法：把“当前 train 动态全集 + 固定 test(7001-7010)”打包成新的 base dataset（例如下一个可用编号）。
  - 然后若需要 Module0/clip-only，再从该新 base dataset 派生新的变体编号。

推荐编号策略（示例）：

- `Dataset11x_FudanNativeFull_vYYYYMMDD`（base）
- `Dataset11x+1_..._Module0`（对应 base 的 Module0）
- `Dataset11x+2_..._ClipOnly`（对应 base 的 clip-only）

这样可以保证：

- 历史结果不被污染；
- 新数据可持续增量；
- 每个编号含义清晰、可追溯。

---

## 5) 推荐工作流（新增 MRB 后）

1. 将新增 `.mrb` 放入 `data/fudan/train/`（`test` 不动）。
2. 运行清单更新脚本（见上文）。
3. 执行解压 + 质检（staging）。
4. 生成新的 base dataset 编号（不要覆盖 104）。
5. 基于新 base 视需要构建 Module0 / ClipOnly 新编号。
6. 训练与评估结果按“新编号”独立存档。

---

## 6) 对当前仓库的具体建议

- 短期继续保留 `Dataset104/105/106/114` 作为“历史基线冻结集”。
- 用现在已补全的 train（动态列表）新建一个“下一代 base dataset”编号，再派生对应 Module0/ClipOnly 版本。
- 所有脚本中的默认 `SRC_DATASET_NAME` 建议逐步从 `Dataset104...` 切换为新 base 编号（或通过环境变量覆盖），避免误用旧集。

---

## 7) 训练/推理/E2E 是否都需要“预处理”？

结论：**都需要预处理，但层级不同**。

- 层 A（必需）：`MRB -> 解压 -> 导出 NIfTI`
  - `.mrb` 不能直接作为训练/推理/E2E 输入。
- 层 B（按任务）：数据重组或增强
  - 如组装 `nnUNet_raw/DatasetXXX`，或 Module0 增强（可开关）。
- 层 C（流程编排）：训练 / 推理 / E2E 串联
  - 按各入口脚本要求传递 `nii.gz`、`csv` 等中间件。

一句话：`MRB` 是原始归档格式；实际计算统一消费 `NIfTI/CSV`。

---

## 8) 模块入口格式与三条数据流

### 8.1 各模块入口格式（当前实现）

- 解压与质检
  - `data/fudan/extract_mrb_qc.sh`：输入 `data/fudan/train|test/*.mrb`
  - `data/fudan/qc_fudan_extracted.py`：检查解压结果关键文件
- 体数据导出
  - `data/fudan/scripts/export_fudan_volume.py`
  - 输入：单病例解压目录；输出：单例体数据 `*.nii.gz`
- 标签导出
  - `data/fudan/scripts/export_fudan_seg_slicer.py`
  - 输入：单病例解压目录；输出：二值标签 `*.nii.gz`
- 训练入口（nnUNet）
  - `nnUNetv2_train` 读取 `nnUNet_raw/DatasetXXX/`
  - 要求：`imagesTr/*_0000.nii.gz` + `labelsTr/*.nii.gz` + `dataset.json`
- 推理入口（nnUNet）
  - `nnUNetv2_predict` 输入目录通常要求 `*_0000.nii.gz`
  - E2E 适配脚本 `scripts/modules/nnunetv2_modelfolder_segmentation.py` 可接收 `{case}.nii.gz` 或 `{case}_0000.nii.gz`
- E2E 编排入口
  - `scripts/orchestrator/run_e2e_pipeline.py`
  - 默认读取 `config/e2e_config*.yaml`，按模块 0->1->2->3->4 串联

### 8.2 数据流 A：用于训练

`MRB(train/test)`  
-> 解压与质检  
-> 导出 volume/seg 为 NIfTI  
-> 组装 `nnUNet_raw/DatasetXXX`（固定 test=7001-7010）  
-> （可选）Module0 生成派生数据集（如 105/106）  
-> `nnUNetv2_plan_and_preprocess` + `nnUNetv2_train`

### 8.3 数据流 B：用于分割推理（非 E2E）

`MRB`（或已有 Dataset 的 imagesTs）  
-> 准备 NIfTI 输入目录（通常 `*_0000.nii.gz`）  
-> `nnUNetv2_predict`  
-> 得到预测 mask `*.nii.gz`

### 8.4 数据流 C：用于 E2E

两种模式：

1) 全链路（0->1->2->3->4）  
   - 输入：单例 MRA NIfTI（来自导出或 dataset 的 imagesTs）  
   - 入口：`run_e2e_pipeline.py`

2) 后半段复用预测（2->3->4）  
   - 已有 mask 时，预放到 `module1_segmentation/{case}_mask.nii.gz`  
   - 运行 `run_e2e_pipeline.py --skip_modules 0 1`
   - 当前建议：直接基于主线配置与 `scripts/orchestrator/run_e2e_pipeline.py` 执行，不再依赖已清理的旧 post-pred helper 脚本。
