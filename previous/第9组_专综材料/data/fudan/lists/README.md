# Fudan 数据清单说明

本目录由脚本 `data/fudan/scripts/update_fudan_case_lists.py` 自动维护。

## 文件说明

- `test_cases_fixed.txt`：固定测试集（7001-7010），用于保持评估口径一致。
- `test_cases_available.txt`：当前 `data/fudan/test` 实际存在的测试样本。
- `train_cases_dynamic.txt`：当前 `data/fudan/train` 实际存在的训练样本（持续更新，允许不连续），**已排除** `exclude_from_staging_train.txt` 中的病例。
- `exclude_from_staging_train.txt`：不参与 **`fudan_cases_manifest.csv` / `train_cases_dynamic.txt`** 的病例（如解压损坏、无可用 `interpTOF`）。一行一例 `####_TOF`。
- `train_missing_ids.txt`：按当前 train 最小/最大编号区间计算的缺失编号（便于追踪补全进度）。
- `fudan_cases_manifest.csv`：完整清单（split、编号、文件名、字节大小、相对路径）。

## 更新方式

在仓库根目录执行：

```bash
python data/fudan/scripts/update_fudan_case_lists.py
```
