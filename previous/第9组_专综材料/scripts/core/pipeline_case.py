"""
pipeline_case.py

轻量版单 case pipeline：
1. 检查 week1 graph 是否存在
2. 如无 nodes_with_gt.csv，则运行 make_node_gt.py
3. baseline 模式：运行 label_graph.py
4. gnn 模式：运行 infer_gnn.py
5. 最后统一运行 propagate_labels.py
6. 输出到指定目录

示例：
python scripts/pipeline_case.py --case_id topcow_mr_040 --mode baseline
python scripts/pipeline_case.py --case_id topcow_mr_040 --mode gnn --model_ckpt outputs\\week3_gnn\\checkpoints\\run01\\gnn_model_best.pt
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def run_cmd(cmd: list[str]) -> None:
    print("\n[RUN]", " ".join(cmd))
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise RuntimeError(f"Command failed with code {result.returncode}: {' '.join(cmd)}")


def ensure_exists(path: Path, desc: str) -> None:
    if not path.exists():
        raise FileNotFoundError(f"{desc} not found: {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case_id", type=str, required=True, help="例如 topcow_mr_040")
    parser.add_argument("--mode", type=str, required=True, choices=["baseline", "gnn"])
    parser.add_argument("--root_dir", type=str, default=".")
    parser.add_argument("--week1_dir", type=str, default="outputs/week1_graph")
    parser.add_argument("--week2_dir", type=str, default="outputs/week2_labeling")
    parser.add_argument("--masks_dir", type=str, default="data/masks")
    parser.add_argument("--gt_dir", type=str, default="data/gt_labels")
    parser.add_argument("--pred_dir", type=str, default="outputs/week3_gnn/predictions")
    parser.add_argument("--model_ckpt", type=str, default=None, help="mode=gnn 时必填")
    parser.add_argument("--patch_radius", type=int, default=1)
    parser.add_argument("--densify_step", type=float, default=1.0)
    parser.add_argument("--densify_mode", type=str, default="same_label_only", choices=["same_label_only", "endpoint_majority"])
    parser.add_argument("--smooth_iters", type=int, default=2)
    parser.add_argument(
        "--assign_fudan_vesnet_semantic",
        action="store_true",
        help="在 make_node_gt 之后，对 nodes_with_gt 写入 semantic_label_id（需复旦 extracted+volumes+class 表）",
    )
    parser.add_argument("--fudan_extracted_root", type=str, default="data/fudan/fudan_nnunet_staging/extracted")
    parser.add_argument("--fudan_vol_root", type=str, default="data/fudan/fudan_nnunet_staging/volumes")
    parser.add_argument("--fudan_class_table", type=str, default="data/fudan/lists/fudan_class_id_table.json")
    parser.add_argument("--vesnet_max_dist_mm", type=float, default=15.0)
    args = parser.parse_args()

    root = Path(args.root_dir).resolve()
    scripts_dir = root / "scripts"

    week1_dir = root / args.week1_dir
    week2_dir = root / args.week2_dir
    masks_dir = root / args.masks_dir
    gt_dir = root / args.gt_dir
    pred_dir = root / args.pred_dir

    week2_dir.mkdir(parents=True, exist_ok=True)
    pred_dir.mkdir(parents=True, exist_ok=True)

    case_id = args.case_id

    nodes_csv = week1_dir / f"{case_id}_nodes.csv"
    edges_csv = week1_dir / f"{case_id}_edges.csv"
    mask_nii = masks_dir / f"{case_id}.nii.gz"
    gt_nii = gt_dir / f"{case_id}.nii.gz"

    nodes_with_gt_csv = week2_dir / f"{case_id}_nodes_with_gt.csv"

    if args.mode == "baseline":
        nodes_labeled_csv = week2_dir / f"{case_id}_nodes_labeled.csv"
        output_dir = week2_dir
    else:
        nodes_labeled_csv = pred_dir / f"{case_id}_nodes_labeled.csv"
        output_dir = pred_dir

    ensure_exists(nodes_csv, "Week1 nodes_csv")
    ensure_exists(edges_csv, "Week1 edges_csv")
    ensure_exists(mask_nii, "Mask nii.gz")

    # 1. 如果没有 nodes_with_gt.csv，就先生成
    if not nodes_with_gt_csv.exists():
        ensure_exists(gt_nii, "GT label nii.gz")
        run_cmd([
            sys.executable,
            str(scripts_dir / "labeling" / "make_node_gt.py"),
            "--nodes_csv", str(nodes_csv),
            "--gt_label_nii", str(gt_nii),
            "--output_dir", str(week2_dir),
            "--patch_radius", str(args.patch_radius),
        ])
    else:
        print(f"[SKIP] nodes_with_gt already exists: {nodes_with_gt_csv}")

    if args.assign_fudan_vesnet_semantic:
        run_cmd([
            sys.executable,
            str(root / "scripts/fudan/assign_vesnet_centerline_semantic_to_nodes.py"),
            "--nodes-with-gt",
            str(nodes_with_gt_csv),
            "--out",
            str(nodes_with_gt_csv),
            "--extracted-root",
            str(root / args.fudan_extracted_root),
            "--vol-root",
            str(root / args.fudan_vol_root),
            "--class-table",
            str(root / args.fudan_class_table),
            "--max-dist-mm",
            str(args.vesnet_max_dist_mm),
            "--source",
            "new",
        ])

    # 2. 节点分类
    gt_col = "semantic_label_id" if args.assign_fudan_vesnet_semantic else "gt_label"
    if args.mode == "baseline":
        run_cmd([
            sys.executable,
            str(scripts_dir / "labeling" / "label_graph.py"),
            "--nodes_csv", str(nodes_with_gt_csv),
            "--edges_csv", str(edges_csv),
            "--output_dir", str(week2_dir),
            "--mode", "gt_copy",
            "--gt_col", gt_col,
            "--smooth_degree2_first",
            "--enable_smoothing",
            "--smooth_iters", str(args.smooth_iters),
        ])
    else:
        if args.model_ckpt is None:
            raise ValueError("mode=gnn 时必须提供 --model_ckpt")
        model_ckpt = root / args.model_ckpt
        ensure_exists(model_ckpt, "GNN checkpoint")

        run_cmd([
            sys.executable,
            str(scripts_dir / "gnn" / "infer_gnn.py"),
            "--nodes_csv", str(nodes_with_gt_csv),
            "--edges_csv", str(edges_csv),
            "--model_ckpt", str(model_ckpt),
            "--output_dir", str(pred_dir),
        ])

    ensure_exists(nodes_labeled_csv, "nodes_labeled_csv")

    # 3. 体素级传播
    run_cmd([
        sys.executable,
        str(scripts_dir / "core" / "propagate_labels.py"),
        "--mask_nii", str(mask_nii),
        "--nodes_labeled_csv", str(nodes_labeled_csv),
        "--edges_csv", str(edges_csv),
        "--output_dir", str(output_dir),
        "--densify_step", str(args.densify_step),
        "--densify_mode", args.densify_mode,
        "--smooth_iters", str(args.smooth_iters),
    ])

    print("\n[DONE]")
    print(f"case_id: {case_id}")
    print(f"mode: {args.mode}")
    print(f"output_dir: {output_dir}")


if __name__ == "__main__":
    main()
