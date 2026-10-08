from __future__ import annotations

import argparse
import sys
from pathlib import Path
import shutil

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.common.utils import ensure_dir, require_file, run_command, setup_logger


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Module 2 wrapper for graph construction")
    p.add_argument("--input_mask", required=True)
    p.add_argument("--output_dir", required=True)
    p.add_argument("--graph_builder_script", required=True)
    p.add_argument("--case_id", default="")
    p.add_argument("--min_object_size", type=int, default=20)
    p.add_argument("--center_mode", default="skeleton_centroid")
    return p


def _infer_case_name(mask_path: Path) -> str:
    name = mask_path.name
    if name.endswith(".nii.gz"):
        name = name[:-7]
    if name.endswith("_mask"):
        name = name[:-5]
    return name


def main() -> None:
    args = build_parser().parse_args()
    logger = setup_logger("module2")
    input_mask = require_file(args.input_mask, "input mask")
    output_dir = ensure_dir(args.output_dir)
    script = require_file(args.graph_builder_script, "graph builder script")

    cmd = [
        sys.executable,
        str(script),
        "--input_file",
        str(input_mask),
        "--output_dir",
        str(output_dir),
        "--min_object_size",
        str(args.min_object_size),
        "--center_mode",
        args.center_mode,
    ]
    run_command(cmd, logger)

    case_name = _infer_case_name(input_mask)
    raw_nodes = output_dir / f"{case_name}_nodes.csv"
    raw_edges = output_dir / f"{case_name}_edges.csv"
    if not raw_nodes.exists():
        nodes_candidates = sorted(output_dir.glob("*_nodes.csv"))
        if nodes_candidates:
            raw_nodes = nodes_candidates[-1]
    if not raw_edges.exists():
        edges_candidates = sorted(output_dir.glob("*_edges.csv"))
        if edges_candidates:
            raw_edges = edges_candidates[-1]
    require_file(raw_nodes, "module2 nodes csv")
    require_file(raw_edges, "module2 edges csv")

    if args.case_id:
        std_nodes = output_dir / f"{args.case_id}_nodes.csv"
        std_edges = output_dir / f"{args.case_id}_edges.csv"
        if raw_nodes != std_nodes:
            shutil.copy2(raw_nodes, std_nodes)
        if raw_edges != std_edges:
            shutil.copy2(raw_edges, std_edges)


if __name__ == "__main__":
    main()
