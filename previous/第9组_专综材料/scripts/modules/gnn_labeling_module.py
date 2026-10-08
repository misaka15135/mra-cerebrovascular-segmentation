from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.common.utils import ensure_dir, require_file, run_command, setup_logger


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Module 3: run GNN infer on graph nodes")
    p.add_argument("--nodes_csv", required=True)
    p.add_argument("--edges_csv", required=True)
    p.add_argument("--output_dir", required=True)
    p.add_argument("--infer_script", required=True, help="Usually scripts/gnn/infer_gnn.py")
    p.add_argument("--model_ckpt", required=True)
    p.add_argument("--case_id", default="", help="Unused; infer derives case from nodes_csv name")
    p.add_argument("--unknown_label", type=int, default=0, help="Reserved for future; infer does not use it")
    # structured decode (P3+P1 deployment)
    p.add_argument("--structured_decode", default="gated_pooling_side",
                   choices=["none", "gated_pooling_side"])
    p.add_argument("--class_table", default="data/fudan/lists/fudan_class_id_table.json")
    p.add_argument("--topk", type=int, default=5)
    p.add_argument("--decode_alpha", type=float, default=0.5)
    p.add_argument("--decode_iters", type=int, default=2)
    p.add_argument("--decode_gate_margin", type=float, default=0.5)
    p.add_argument("--decode_side_min_abs_x_mm", type=float, default=1.0)
    p.add_argument("--temperature", type=float, default=None,
                   help="Softmax temperature; omit to auto-load calibration.json")
    return p


def main() -> None:
    args = build_parser().parse_args()
    logger = setup_logger("module3")
    nodes_csv = require_file(args.nodes_csv, "nodes csv")
    edges_csv = require_file(args.edges_csv, "edges csv")
    infer_script = require_file(args.infer_script, "infer script")
    model_ckpt = require_file(args.model_ckpt, "model checkpoint")
    output_dir = ensure_dir(args.output_dir)

    cmd = [
        sys.executable,
        str(infer_script),
        "--nodes_csv",
        str(nodes_csv),
        "--edges_csv",
        str(edges_csv),
        "--model_ckpt",
        str(model_ckpt),
        "--output_dir",
        str(output_dir),
        "--structured_decode",
        str(args.structured_decode),
        "--class_table",
        str((PROJECT_ROOT / args.class_table).resolve() if not Path(args.class_table).is_absolute()
            else args.class_table),
        "--topk",
        str(args.topk),
        "--decode_alpha",
        str(args.decode_alpha),
        "--decode_iters",
        str(args.decode_iters),
        "--decode_gate_margin",
        str(args.decode_gate_margin),
        "--decode_side_min_abs_x_mm",
        str(args.decode_side_min_abs_x_mm),
    ]
    if args.temperature is not None:
        cmd.extend(["--temperature", str(args.temperature)])
    run_command(cmd, logger)


if __name__ == "__main__":
    main()
