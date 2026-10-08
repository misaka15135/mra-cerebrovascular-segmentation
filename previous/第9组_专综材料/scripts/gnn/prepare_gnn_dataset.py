#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
prepare_gnn_dataset.py (enhanced)

用途：
1. 检查 week1_graph / week2_labeling 的 GNN 训练输入是否完整
2. 检查 train/val/test split 是否冲突
3. 检查 nodes_with_gt.csv / edges.csv 的关键字段（监督优先 **semantic_label_id**，否则 **gt_label**）
4. 统计每个 case 的节点、边、标注率、标签分布
5. 生成：
   - graph_manifest.csv
   - usable_cases.csv
   - excluded_cases.csv
   - label_distribution.csv
   - prepare_summary.json

推荐目录：
- data/splits/train_cases.txt
- data/splits/val_cases.txt
- data/splits/test_cases.txt
- outputs/week1_graph
- outputs/week2_labeling
"""

from __future__ import annotations

import os
import json
import argparse
from pathlib import Path
from collections import Counter, defaultdict
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


REQUIRED_NODE_COLS_BASE = {"node_id", "x", "y", "z"}
REQUIRED_EDGE_COLS = {"src_id", "dst_id"}


def read_cases(txt_path: Path, strict: bool = True) -> List[str]:
    if not txt_path.exists():
        if strict:
            raise FileNotFoundError(f"split 文件不存在: {txt_path}")
        return []
    lines = txt_path.read_text(encoding="utf-8").splitlines()
    cases = [x.strip() for x in lines if x.strip()]
    return cases


def check_split_overlap(
    train_cases: List[str],
    val_cases: List[str],
    test_cases: List[str],
) -> Dict[str, List[str]]:
    train_set = set(train_cases)
    val_set = set(val_cases)
    test_set = set(test_cases)

    overlaps = {
        "train_val_overlap": sorted(list(train_set & val_set)),
        "train_test_overlap": sorted(list(train_set & test_set)),
        "val_test_overlap": sorted(list(val_set & test_set)),
    }
    return overlaps


def infer_split(case_name: str, train_cases: set, val_cases: set, test_cases: set) -> str:
    if case_name in train_cases:
        return "train"
    if case_name in val_cases:
        return "val"
    if case_name in test_cases:
        return "test"
    return "unassigned"


def safe_read_csv(path: Path) -> Tuple[pd.DataFrame | None, str | None]:
    try:
        df = pd.read_csv(path)
        return df, None
    except Exception as e:
        return None, str(e)


def analyze_case(
    case_name: str,
    week1_dir: Path,
    week2_dir: Path,
    unknown_label: int = 0,
    min_labeled_ratio: float = 0.2,
    min_labeled_nodes: int = 5,
) -> Dict:
    nodes_csv = week1_dir / f"{case_name}_nodes.csv"
    edges_csv = week1_dir / f"{case_name}_edges.csv"
    skeleton_nii = week1_dir / f"{case_name}_skeleton.nii.gz"

    nodes_with_gt_csv = week2_dir / f"{case_name}_nodes_with_gt.csv"
    node_gt_summary_json = week2_dir / f"{case_name}_node_gt_summary.json"

    graph_label_summary_json = week2_dir / f"{case_name}_graph_label_summary.json"
    nodes_labeled_csv = week2_dir / f"{case_name}_nodes_labeled.csv"
    multiclass_nii = week2_dir / f"{case_name}_multiclass.nii.gz"
    multiclass_summary_json = week2_dir / f"{case_name}_multiclass_summary.json"

    file_status = {
        "nodes_csv": nodes_csv.exists(),
        "edges_csv": edges_csv.exists(),
        "skeleton_nii": skeleton_nii.exists(),
        "nodes_with_gt_csv": nodes_with_gt_csv.exists(),
        "node_gt_summary_json": node_gt_summary_json.exists(),
        "graph_label_summary_json": graph_label_summary_json.exists(),
        "nodes_labeled_csv": nodes_labeled_csv.exists(),
        "multiclass_nii": multiclass_nii.exists(),
        "multiclass_summary_json": multiclass_summary_json.exists(),
    }

    result = {
        "case_name": case_name,
        **file_status,
        "nodes_csv_path": str(nodes_csv),
        "edges_csv_path": str(edges_csv),
        "nodes_with_gt_csv_path": str(nodes_with_gt_csv),
        "nodes_labeled_csv_path": str(nodes_labeled_csv),
        "multiclass_nii_path": str(multiclass_nii),
        "node_count": None,
        "edge_count": None,
        "labeled_node_count": None,
        "unknown_node_count": None,
        "labeled_ratio": None,
        "unique_gt_labels": "",
        "gt_label_counts": "",
        "supervision": "",
        "supervision_label_counts": "",
        "node_columns_ok": False,
        "edge_columns_ok": False,
        "usable_for_gnn": False,
        "exclude_reason": "",
    }

    # 基础文件存在性
    if not nodes_csv.exists():
        result["exclude_reason"] = "missing week1 nodes.csv"
        return result
    if not edges_csv.exists():
        result["exclude_reason"] = "missing week1 edges.csv"
        return result
    if not nodes_with_gt_csv.exists():
        result["exclude_reason"] = "missing week2 nodes_with_gt.csv"
        return result

    node_df, node_err = safe_read_csv(nodes_with_gt_csv)
    if node_df is None:
        result["exclude_reason"] = f"cannot read nodes_with_gt.csv: {node_err}"
        return result

    edge_df, edge_err = safe_read_csv(edges_csv)
    if edge_df is None:
        result["exclude_reason"] = f"cannot read edges.csv: {edge_err}"
        return result

    # 列检查
    node_cols = set(node_df.columns)
    edge_cols = set(edge_df.columns)

    missing_base = sorted(list(REQUIRED_NODE_COLS_BASE - node_cols))
    missing_edge_cols = sorted(list(REQUIRED_EDGE_COLS - edge_cols))

    has_semantic = "semantic_label_id" in node_cols
    has_voxel_gt = "gt_label" in node_cols
    if missing_base or (not has_semantic and not has_voxel_gt):
        miss = missing_base[:]
        if not has_semantic and not has_voxel_gt:
            miss.append("semantic_label_id_or_gt_label")
        result["exclude_reason"] = f"missing node cols: {miss}"
        return result

    result["node_columns_ok"] = True
    result["edge_columns_ok"] = len(missing_edge_cols) == 0

    if missing_edge_cols:
        result["exclude_reason"] = f"missing edge cols: {missing_edge_cols}"
        return result

    # 基本统计（优先 VesNet semantic_label_id，否则体素 gt_label）
    if has_semantic:
        sup_labels = node_df["semantic_label_id"].fillna(unknown_label).astype(int).values
        result["supervision"] = "vesnet_semantic"
    else:
        sup_labels = node_df["gt_label"].fillna(unknown_label).astype(int).values
        result["supervision"] = "voxel_multiclass_gt"

    labeled_mask = sup_labels != int(unknown_label)

    result["node_count"] = int(len(node_df))
    result["edge_count"] = int(len(edge_df))
    result["labeled_node_count"] = int(labeled_mask.sum())
    result["unknown_node_count"] = int((~labeled_mask).sum())
    result["labeled_ratio"] = float(labeled_mask.mean()) if len(node_df) else 0.0

    uniq = sorted([int(x) for x in np.unique(sup_labels).tolist()])
    result["unique_gt_labels"] = ",".join(str(x) for x in uniq)

    sup_counter = Counter(sup_labels.tolist())
    cnt_json = json.dumps(
        {str(int(k)): int(v) for k, v in sorted(sup_counter.items(), key=lambda kv: kv[0])},
        ensure_ascii=False,
    )
    result["supervision_label_counts"] = cnt_json
    result["gt_label_counts"] = cnt_json

    # 可训练性判断
    if len(node_df) == 0:
        result["exclude_reason"] = "empty nodes_with_gt.csv"
        return result

    if result["labeled_node_count"] < min_labeled_nodes:
        result["exclude_reason"] = f"too few labeled nodes (<{min_labeled_nodes})"
        return result

    if result["labeled_ratio"] < min_labeled_ratio:
        result["exclude_reason"] = f"labeled_ratio too low (<{min_labeled_ratio:.2f})"
        return result

    # 至少要有 2 个非 0 类别，不然几乎没有分类意义
    nonzero_labels = sorted([int(x) for x in np.unique(sup_labels[labeled_mask]).tolist()])
    if len(nonzero_labels) < 2:
        result["exclude_reason"] = "less than 2 nonzero classes"
        return result

    result["usable_for_gnn"] = True
    return result


def aggregate_label_distribution(manifest_df: pd.DataFrame) -> pd.DataFrame:
    counter_by_split = defaultdict(Counter)
    counter_all = Counter()

    for _, row in manifest_df.iterrows():
        split = str(row["split"])
        gt_counts_raw = row.get("supervision_label_counts") or row.get("gt_label_counts", "")
        if not gt_counts_raw:
            continue
        try:
            gt_counts = json.loads(gt_counts_raw)
        except Exception:
            continue

        for k, v in gt_counts.items():
            label_id = int(k)
            count = int(v)
            counter_by_split[split][label_id] += count
            counter_all[label_id] += count

    rows = []
    all_splits = sorted(list(counter_by_split.keys()))
    all_labels = sorted(list(counter_all.keys()))

    for label_id in all_labels:
        row = {"label_id": int(label_id), "all": int(counter_all[label_id])}
        for split in all_splits:
            row[split] = int(counter_by_split[split][label_id])
        rows.append(row)

    if not rows:
        return pd.DataFrame(columns=["label_id", "all"])

    return pd.DataFrame(rows).sort_values("label_id").reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description="Prepare and validate GNN dataset manifest.")
    parser.add_argument("--week1_dir", type=str, required=True, help="outputs/week1_graph")
    parser.add_argument("--week2_dir", type=str, required=True, help="outputs/week2_labeling")
    parser.add_argument("--splits_dir", type=str, required=True, help="data/splits")
    parser.add_argument("--output_dir", type=str, required=True, help="outputs/week3_gnn/prepared_graphs")
    parser.add_argument("--unknown_label", type=int, default=0)
    parser.add_argument("--min_labeled_ratio", type=float, default=0.2)
    parser.add_argument("--min_labeled_nodes", type=int, default=5)
    parser.add_argument("--allow_unassigned", action="store_true", help="允许未分配到 train/val/test 的 case 出现在 manifest 中")
    args = parser.parse_args()

    week1_dir = Path(args.week1_dir)
    week2_dir = Path(args.week2_dir)
    splits_dir = Path(args.splits_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    train_cases = read_cases(splits_dir / "train_cases.txt", strict=True)
    val_cases = read_cases(splits_dir / "val_cases.txt", strict=True)
    test_cases = read_cases(splits_dir / "test_cases.txt", strict=True)

    overlaps = check_split_overlap(train_cases, val_cases, test_cases)
    has_overlap = any(len(v) > 0 for v in overlaps.values())
    if has_overlap:
        raise ValueError(f"split 存在重叠，请先修正: {json.dumps(overlaps, ensure_ascii=False)}")

    train_set = set(train_cases)
    val_set = set(val_cases)
    test_set = set(test_cases)

    # 候选 case 来源：以 split 文件为准
    all_cases = sorted(list(train_set | val_set | test_set))

    manifest_rows = []
    for case_name in all_cases:
        row = analyze_case(
            case_name=case_name,
            week1_dir=week1_dir,
            week2_dir=week2_dir,
            unknown_label=args.unknown_label,
            min_labeled_ratio=args.min_labeled_ratio,
            min_labeled_nodes=args.min_labeled_nodes,
        )
        row["split"] = infer_split(case_name, train_set, val_set, test_set)
        manifest_rows.append(row)

    manifest_df = pd.DataFrame(manifest_rows)

    if not args.allow_unassigned:
        manifest_df = manifest_df[manifest_df["split"] != "unassigned"].reset_index(drop=True)

    usable_df = manifest_df[manifest_df["usable_for_gnn"] == True].copy()
    excluded_df = manifest_df[manifest_df["usable_for_gnn"] == False].copy()

    label_dist_df = aggregate_label_distribution(manifest_df)

    # 保存
    manifest_csv = output_dir / "graph_manifest.csv"
    usable_csv = output_dir / "usable_cases.csv"
    excluded_csv = output_dir / "excluded_cases.csv"
    label_dist_csv = output_dir / "label_distribution.csv"
    summary_json = output_dir / "prepare_summary.json"

    manifest_df.to_csv(manifest_csv, index=False, encoding="utf-8-sig")
    usable_df.to_csv(usable_csv, index=False, encoding="utf-8-sig")
    excluded_df.to_csv(excluded_csv, index=False, encoding="utf-8-sig")
    label_dist_df.to_csv(label_dist_csv, index=False, encoding="utf-8-sig")

    split_counts = manifest_df["split"].value_counts().to_dict() if len(manifest_df) else {}
    usable_split_counts = usable_df["split"].value_counts().to_dict() if len(usable_df) else {}
    excluded_reasons = excluded_df["exclude_reason"].value_counts().to_dict() if len(excluded_df) else {}

    summary = {
        "week1_dir": str(week1_dir),
        "week2_dir": str(week2_dir),
        "splits_dir": str(splits_dir),
        "output_dir": str(output_dir),
        "num_all_cases_in_splits": int(len(all_cases)),
        "num_manifest_cases": int(len(manifest_df)),
        "num_usable_cases": int(len(usable_df)),
        "num_excluded_cases": int(len(excluded_df)),
        "split_counts": {str(k): int(v) for k, v in split_counts.items()},
        "usable_split_counts": {str(k): int(v) for k, v in usable_split_counts.items()},
        "excluded_reason_counts": {str(k): int(v) for k, v in excluded_reasons.items()},
        "split_overlap_check": overlaps,
        "min_labeled_ratio": float(args.min_labeled_ratio),
        "min_labeled_nodes": int(args.min_labeled_nodes),
        "unknown_label": int(args.unknown_label),
        "outputs": {
            "graph_manifest_csv": str(manifest_csv),
            "usable_cases_csv": str(usable_csv),
            "excluded_cases_csv": str(excluded_csv),
            "label_distribution_csv": str(label_dist_csv),
        },
    }

    with open(summary_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("Saved:")
    print(f"  {manifest_csv}")
    print(f"  {usable_csv}")
    print(f"  {excluded_csv}")
    print(f"  {label_dist_csv}")
    print(f"  {summary_json}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()