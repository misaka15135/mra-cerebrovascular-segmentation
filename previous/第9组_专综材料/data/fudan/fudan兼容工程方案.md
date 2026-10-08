# Fudan 落地兼容工程方案

把 Fudan（MRB → MNI 体数据 + Slicer 分割）转成与 **nnUNet v2 / 模块一** 一致的二值 NIfTI，并用 **Dataset101_TopCoW** 上训练的权重做 **Zero-shot** 推理与评估。

**数据约定（与调研一致）**：MRB 实为 ZIP；`volumeInMni.nrrd` 与标注对齐；MNI 网格常见 **182×218×182**、LPS、原点约 **[-90,126,109]**。训练/测试例数以磁盘上 `.mrb` 为准（当前工程为 **41+10=51**；个别病例若更换 `.mrb` 后需重解压与质检）。

**约定更新（2026-05，native 优先）**：`load_fudan_env.sh` 默认 **`FUDAN_SPACE=native`**；`batch_export_volumes.sh` 从 **`interpTOF.nrrd`** 写 `volumes/`。二值/多类标签分轨：**`labels_native/`**、**`labels_multiclass_native/`**；历史 MNI 多类目录更名为 **`labels_multiclass_mni/`**。无显示器跑 Slicer 批处理时设 **`XVFB_RUN=1`**。详情见 **`docs/02_项目进度汇总/Fudan_默认native空间与数据链说明.md`**。

---

## 0. 目标与最终产物

**目标**：全脑血管二值任务（0=背景，1=血管），与 TopCoW 模块一标签定义一致，便于跨数据集对比。

**nnUNet 数据集目录**（路径由 `.env` 中 `NNUNET_RAW` 决定）：

```
${NNUNET_RAW}/Dataset102_Fudan/
├── dataset.json
├── imagesTr/   labelsTr/    # 院内训练子集（通常 41 例）→ nnU-Net **有监督训练 / CV 仅用此处**
├── imagesTs/   labelsTs/    # 院内留出子集（通常 10 例）→ **不参与训练**；Zero-shot 与训后 hold-out 用
```

**两条工作流**：① **Zero-shot（Dataset101 权重）**：推理 `train`+`test` 共约 **51** 例，评估设 **`FUDAN_EVAL_SPLIT=all`**（脚本将 `labelsTr`∪`labelsTs` 合并为临时 GT 目录）。② **在 Fudan 上训练**：nnU-Net 自动只用 **41**；训好后对留出 **10** 例推理：`--splits test`，评估：`**FUDAN_EVAL_SPLIT=test**`。

**命名**：影像 `{case_id}_0000.nii.gz`，标签 `{case_id}.nii.gz`；`case_id` 与 `.mrb`  basename 一致（如 `7001_TOF`）。

---

## 1. 配置：`.env`（唯一路径来源）

仓库根目录 **`MRA_Merge/.env`**（模板见 **`.env.example`**）已包含本流水线所需变量，**无需在文档里重复写绝对路径**。

| 变量 | 含义 |
| --- | --- |
| `MRA_MERGE` | 本仓库根；Slicer 子进程内相对路径会锚定到此，避免被解析到 `~/Documents` |
| `FUDAN_TRAIN` / `FUDAN_TEST` | 原始 `.mrb` |
| `FUDAN_WORK` | 解压与中间产物（`extracted/`、`volumes/`、`labels/`、`logs_extract/` 等） |
| `SLICER_EXECUTABLE` | 3D Slicer 可执行文件 |
| `NNUNET_RAW` / `NNUNET_PREPROCESSED` / `NNUNET_RESULTS` | 默认 **`${MRA_MERGE}/data/fudan/nnUNet_data/`** 下三子目录；勿与外仓混用除非在 `.env` 显式覆盖 |
| `FUDAN_PREDICTIONS_ROOT` | Fudan 预测输出根 |
| `NNUNET_SOURCE_DATASET_ID` / `NNUNET_SOURCE_DATASET_NAME` | Zero-shot 权重所在数据集（默认 `101` / `Dataset101_TopCoW`），须出现在 **`NNUNET_RESULTS`** 下；权重若曾在外仓，可复制或 **符号链接** 到本仓 `data/fudan/nnUNet_data/nnUNet_results/` |
| `NNUNET_TRAINER` 等 | 单任务默认训练器；**全量 E 阶段**以 `NNUNET_PREDICT_TRAINERS` 为准 |
| `NNUNET_PREDICT_TRAINERS` | 空格或逗号分隔，默认同跑三组 Baseline / Vessel / clDiceOnly |
| `FUDAN_PREDICT_SPLITS` | 默认 `train test`：Zero-shot 全 51 例。训后只评留出集：`test` |
| `FUDAN_PREDICT_SKIP_TRAIN_CASES` | 始终不送入 train 推理的 `case_id`（逗号分隔；默认含 `7044_TOF,7046_TOF`） |
| `FUDAN_PREDICT_AUTO_RETRY_TRAIN_7044_7046` | train 整批失败时去掉 `7044_TOF`/`7046_TOF` 再试 |
| `FUDAN_EVAL_SPLIT` / `FUDAN_EVAL_CHILL` | 默认 `all`（51 例 GT 合并）；`train`/`test` 各评 41/10；缺例时 `CHILL=1` |
| `FUDAN_EVAL_NO_EXTENDED_METRICS` | 设为 `1` 时关闭 HD95/clDice/SVR/Betti 等扩展指标（仅 Dice/IoU/TP/FP/FN/TN） |
| `NNUNET_CONFIGURATION` / `NNUNET_FOLD` / `NNUNET_CHECKPOINT` | 与 Dataset101 训练一致 |
| `PYTHON` | 建议指向已安装 SimpleITK、nnunetv2 的解释器（常为 conda 环境） |

**每次开终端先加载**（后续命令均假定已在 `MRA_MERGE` 下且已执行）：

```bash
cd "${MRA_MERGE}"   # 或你的 MRA_Merge 路径
set -a && source .env && set +a
```

**Conda 依赖（若尚未安装）**：在所用环境中 `pip install "SimpleITK>=2.3" nibabel numpy`；nnUNet 与评估依赖按你现有模块一环境即可。

**Slicer 安装**：官方 Linux 包解压到 `tools/Slicer-5.10.0-linux-amd64/` 等，将可执行文件路径写入 `SLICER_EXECUTABLE`。可用脚本：`data/fudan/scripts/extract_slicer.sh`（支持 `.tar` / `.tar.gz`）。

---

## 2. 脚本清单（`data/fudan/scripts/`）

| 脚本 | 阶段 |
| --- | --- |
| `load_fudan_env.sh` | 被其它 shell 脚本 `source`；加载 `.env` 并补默认项 |
| `data/fudan/extract_mrb_qc.sh` | **A**：批量解压 `.mrb`（优先 7z/7za/7zz，否则 unzip）+ 调质检 |
| `data/fudan/qc_fudan_extracted.py` | **A 质检**：`volumeInMni.nrrd` + 血管分割（见下） |
| `export_fudan_volume.py` | **B-1**：单例体数据导出 |
| `batch_export_volumes.sh` | **B-1** 批量 |
| `export_fudan_seg_slicer.py` | **B-2**：Slicer 内执行（多段 → 与参考体同格二值；默认 **interpTOF**） |
| `export_fudan_seg_multiclass_slicer.py` | **B-2b**：多段 → 整型多类 labelmap（segment 字典序 → 1..K） |
| `batch_export_labels_native.sh` / `batch_export_labels_multiclass_native.sh` 等 | **B-2** 批量（**`XVFB_RUN=1`**） |
| `assemble_dataset102_fudan.sh` | **C**：拷贝至 `Dataset102_Fudan` 并生成 `dataset.json` |
| `write_dataset102_json.py` | **C**：按 `labelsTr`/`labelsTs` 计数写 `dataset.json` |
| `run_nnunet_predict_fudan.sh` | **E**：默认 train+test 全量、多训练器（参数见脚本 `--help`） |
| `run_nnunet_eval_fudan.sh` | **F**：多预测目录评估；**`FUDAN_EVAL_SPLIT=all`** 合并 `labelsTr`∪`labelsTs` 对齐 51 例 Zero-shot |

---

## 3. 阶段 A：解压 MRB 与质检

- **做什么**：在 `FUDAN_WORK/extracted/{train,test}/<case_id>/` 下得到 `volumeInMni.nrrd` 与血管分割（见下）。
- **推荐**：`CLEAN=1 bash data/fudan/extract_mrb_qc.sh`
- **质检**：`python3 data/fudan/qc_fudan_extracted.py "${FUDAN_WORK}/extracted" -o "${FUDAN_WORK}/qc_extract_report.tsv"`；加 `--sitk` 可做体素尺寸与强度快速校验。
- **血管分割文件名**：院内导出多为 **`TOFSeg.seg.nrrd`**；少数例另有 **`Segmentation.seg.nrrd`**。质检与 B-2 脚本均按「优先 Segmentation，否则 TOFSeg」处理。
- **说明**：个别 `.mrb` 内 `inputVolumeToMniTransform.h5` 可能 CRC 报错；若 `volumeInMni` 与分割完整，一般仍可继续 B 阶段。

---

## 4. 阶段 B-1：影像 → `*_0000.nii.gz`

- **做什么**：`volumeInMni.nrrd` → float32 NIfTI，保留几何。
- **执行**（已 `source .env`）：`bash data/fudan/scripts/batch_export_volumes.sh`  
  输出：`${FUDAN_WORK}/volumes/{train,test}/`。

---

## 5. 阶段 B-2：分割 → 二值 `*.nii.gz`

- **做什么**：Slicer 多 segment 导出为与 **volumeInMni** 同格的 **uint8 二值**（体素 >0 → 1）。实现为 **Slicer 5.10+** 的 `ExportSegmentsToLabelmapNode`，**不再使用**已废弃的 `MERGE_LABELMAP_MODE_COMBINE`。
- **远程 SSH 无显示器**：需 `xvfb`；批量时 **`XVFB_RUN=1 bash data/fudan/scripts/batch_export_labels_slicer.sh`**。手工单例：`xvfb-run -a "$SLICER_EXECUTABLE" --no-splash --python-script data/fudan/scripts/export_fudan_seg_slicer.py -- <case_dir> <out.nii.gz>`，且务必 **`source .env`**（提供 `MRA_MERGE`），或对 `case_dir`/`out` 使用**绝对路径**，避免 Slicer 将相对路径拼到 `~/Documents`。
- **输出**：`${FUDAN_WORK}/labels/{train,test}/`。

---

## 6. 阶段 C：组装 `Dataset102_Fudan`

- **执行**：`bash data/fudan/scripts/assemble_dataset102_fudan.sh`  
  `train` → **`imagesTr`/`labelsTr`**，`test` → **`imagesTs`/`labelsTs`**；`dataset.json` 中 **`numTraining`/`numTest`** 与两侧标签数一致（通常 **41 / 10**）。  
  **含义**：nnU-Net **训练与折内验证**只读 `*Tr`（41）；留出 **10** 不参与训练，供 Zero-shot 全量摸底与 **Fudan 训后** hold-out。
- **若 Tr/Ts 名单或例数相对上次有变**：删除 **`.env` 里 `NNUNET_PREPROCESSED` 所指目录下的 `Dataset102_Fudan`** 后重新 `plan`。
- **校验（可选）**：在 Tr 与 Ts 各选一例比对影像与标签的 shape / affine。

---

## 7. 阶段 D（可选）：域对齐

仅影响「摸底」是否更公平：默认 **不做**额外强度处理，直接反映域差异；若需直方图匹配到 TopCoW 参考体，可自写 SimpleITK 脚本处理 `${FUDAN_WORK}/volumes/` 下影像（几何不变）。

---

## 8. 阶段 E：推理（Zero-shot 默认 51 例，多模型）

- **前提**：`nnUNetv2_predict` 在 PATH；已 `source .env`。三组权重须存在于  
  `${NNUNET_RESULTS}/${NNUNET_SOURCE_DATASET_NAME}/<Trainer>__nnUNetPlans__<CONFIG>/fold_<FOLD>/`（仅 `<Trainer>` 不同时可共用同一 `NNUNET_RESULTS`）。
- **默认（Zero-shot）**：`bash data/fudan/scripts/run_nnunet_predict_fudan.sh`  
  **`FUDAN_PREDICT_SPLITS=train test`**：先 **`imagesTr`（41）** 再 **`imagesTs`（10）**，写入同一  
  `${FUDAN_PREDICTIONS_ROOT}/<Trainer>_fold<FOLD>/`（约 **51** 个 `*.nii.gz`）。
- **在 Fudan 上训好后，只对留出 10 例推理**：`bash .../run_nnunet_predict_fudan.sh --splits test`（或 `.env` 中 `FUDAN_PREDICT_SPLITS=test`）。
- **命令行**（覆盖 `.env` 中的训练器列表）：  
  `bash .../run_nnunet_predict_fudan.sh nnUNetTrainer_Vessel`  
  或 `bash .../run_nnunet_predict_fudan.sh --trainers nnUNetTrainer,nnUNetTrainer_Vessel`
- **7044 / 7046**：`.env` 默认 **`FUDAN_PREDICT_SKIP_TRAIN_CASES=7044_TOF,7046_TOF`**，train 推理**直接不送**这两例（避免坏 MRB 拖垮整批）；更换完好 `.mrb` 并重新解压后请**清空该项**。另保留 **`FUDAN_PREDICT_AUTO_RETRY_TRAIN_7044_7046=1`**：若 train 仍整批失败，会再去掉 7044/7046 重试一次（兜底）。

---

## 9. 阶段 F：评估

- **执行**：`bash data/fudan/scripts/run_nnunet_eval_fudan.sh`  
  - **Zero-shot（预测约 51 例）**：默认 **`FUDAN_EVAL_SPLIT=all`**，按预测文件名在 **`labelsTr` 或 `labelsTs`** 中解析 GT（脚本内临时合并目录，不写回 raw）。  
  - **只评 41 / 只评 10**：`FUDAN_EVAL_SPLIT=train` 或 **`FUDAN_EVAL_SPLIT=test`**（与训后 hold-out 对齐）。  
  单评某一训练器：`bash .../run_nnunet_eval_fudan.sh nnUNetTrainer_Vessel`。预测缺例时保持 **`FUDAN_EVAL_CHILL=1`**（默认已开）。
- **标签**：二值任务仍为 `-l 1`（与 `dataset.json` 一致）。
- **summary.json 指标**：`run_nnunet_eval_fudan.sh` **未**传入 `--no_extended_metrics`，与 `evaluate_simple_entry_point` 默认一致，在 Dice / IoU / TP / FP / FN / TN 之外，**每例** `metrics[1]` 还包含 **`vessel_geometry_topology_metrics`** 给出的扩展项（如 **`HD95_mm`**、**`clDice`**、**`SmallVesselRecall_*`**、**`Betti_beta0_*` / `Betti_beta1_proxy_*`** 等）。若只要基础项，在 `.env` 设 **`FUDAN_EVAL_NO_EXTENDED_METRICS=1`**。

---

## 10. 验收清单

- 每例：影像与标签 **shape / affine** 一致；标签为 **0/1**（或单一前景类别与 `-l` 一致）。
- 全量 E：各训练器输出目录下预测数与 **`FUDAN_PREDICT_SPLITS`** 所涵输入一致（若启用 skip / 自动重试，可能少于 51，需与 GT 对齐方式一致）。
- `summary.json` 与 **`FUDAN_EVAL_SPLIT`**（`all`/`train`/`test`）及 **`--chill`** 策略一致。

---

## 11. 风险与对策

| 风险 | 对策 |
| --- | --- |
| `.seg.nrrd` 非普通体素 NRRD | 必须用 Slicer（或官方链路）导出；勿假定 `pynrrd` 直接可读成分割体数据 |
| 训练集仅有 `TOFSeg.seg.nrrd` | 已在质检与 B-2 脚本中支持 |
| Slicer 相对路径落到 `~/Documents` | `source .env` 提供 `MRA_MERGE`，或使用绝对路径 |
| 个别 `.mrb` 内 h5 CRC 失败 | 更换源 `.mrb`；若 MNI 体与分割已解压完整可继续流水线 |
| 例数与文档摘要不一致 | 以磁盘 `.mrb` 与 `dataset.json` 统计为准 |

---

## 12. 推荐执行顺序（小结）

1. `source .env`  
2. **A**：`CLEAN=1 bash data/fudan/extract_mrb_qc.sh`（按需）+ `qc_fudan_extracted.py`  
3. **B-1**：`bash data/fudan/scripts/batch_export_volumes.sh`  
4. **B-2**：`XVFB_RUN=1 bash data/fudan/scripts/batch_export_labels_slicer.sh`（无桌面时）  
5. **C**：`bash data/fudan/scripts/assemble_dataset102_fudan.sh`  
6. **E**：`bash data/fudan/scripts/run_nnunet_predict_fudan.sh`  
7. **F**：`bash data/fudan/scripts/run_nnunet_eval_fudan.sh`  

具体路径与训练器名称均以 **`.env`** 为准，本文不再展开。
