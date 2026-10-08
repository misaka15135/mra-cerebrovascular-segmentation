from __future__ import annotations

import argparse
import sys

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.common.utils import ensure_dir, require_file, run_command, setup_logger


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Module 4 wrapper for label restoration")
    p.add_argument("--mask_nii", required=True)
    p.add_argument("--nodes_labeled_csv", required=True)
    p.add_argument("--edges_csv", required=True)
    p.add_argument("--output_dir", required=True)
    p.add_argument("--propagate_script", required=True)
    p.add_argument("--label_col", default="")
    p.add_argument("--unknown_label", type=int, default=0)
    p.add_argument("--densify_step", type=float, default=1.0)
    p.add_argument("--densify_mode", default="same_label_only")
    p.add_argument("--smooth_iters", type=int, default=2)
    p.add_argument("--smooth_connectivity", type=int, default=6)
    p.add_argument("--smooth_min_votes", type=int, default=3)
    p.add_argument("--min_seed_score", type=float, default=0.0)
    p.add_argument("--max_nn_dist_voxel", type=float, default=float("inf"))
    p.add_argument("--score_col", default="model_score")
    p.add_argument("--output_suffix", default="", help="e.g. _safe for auto-safe multiclass")
    return p


def main() -> None:
    args = build_parser().parse_args()
    logger = setup_logger("module4")
    mask_nii = require_file(args.mask_nii, "module1 output mask")
    nodes_labeled = require_file(args.nodes_labeled_csv, "module3 output csv")
    edges_csv = require_file(args.edges_csv, "module2 edges csv")
    script = require_file(args.propagate_script, "propagate script")
    output_dir = ensure_dir(args.output_dir)

    cmd = [
        sys.executable,
        str(script),
        "--mask_nii",
        str(mask_nii),
        "--nodes_labeled_csv",
        str(nodes_labeled),
        "--edges_csv",
        str(edges_csv),
        "--output_dir",
        str(output_dir),
        "--unknown_label",
        str(args.unknown_label),
        "--densify_step",
        str(args.densify_step),
        "--densify_mode",
        args.densify_mode,
        "--smooth_iters",
        str(args.smooth_iters),
        "--smooth_connectivity",
        str(args.smooth_connectivity),
        "--smooth_min_votes",
        str(args.smooth_min_votes),
        "--min_seed_score",
        str(args.min_seed_score),
        "--max_nn_dist_voxel",
        str(args.max_nn_dist_voxel),
    ]
    if args.label_col:
        cmd.extend(["--label_col", args.label_col])
    if args.score_col:
        cmd.extend(["--score_col", args.score_col])
    run_command(cmd, logger)

    # rename multiclass if suffix requested (propagate_labels names from mask stem)
    if args.output_suffix:
        stem = Path(mask_nii).name
        if stem.endswith(".nii.gz"):
            stem = stem[:-7]
        else:
            stem = Path(mask_nii).stem
        if stem.endswith("_mask"):
            stem = stem[:-5]
        src = output_dir / f"{stem}_multiclass.nii.gz"
        dst = output_dir / f"{stem}_multiclass{args.output_suffix}.nii.gz"
        if src.exists() and src != dst:
            src.rename(dst)
            summary_src = output_dir / f"{stem}_multiclass_summary.json"
            if summary_src.exists():
                summary_src.rename(output_dir / f"{stem}_multiclass{args.output_suffix}_summary.json")


if __name__ == "__main__":
    main()
