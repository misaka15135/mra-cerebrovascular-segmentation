from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.common.utils import (
    ensure_dir,
    find_single_case_file,
    require_file,
    run_command,
    setup_logger,
)


def _default_config_path() -> Path:
    return REPO_ROOT / "config" / "e2e_config.yaml"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="4-stage E2E pipeline orchestrator")
    p.add_argument("--config", default=str(_default_config_path()))
    p.add_argument("--case_id", required=True, help="single case id")
    p.add_argument("--input_mra_dir", default=None)
    p.add_argument("--output_base_dir", default=None)
    p.add_argument("--skip_modules", nargs="*", default=[], help="module ids to skip: 0 1 2 3 4")
    p.add_argument("--dry_run_module1", action="store_true")
    return p.parse_args()


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data


def _resolve_paths(config: dict, args: argparse.Namespace) -> tuple[Path, Path]:
    data_paths = config.setdefault("data_paths", {})
    if args.input_mra_dir:
        data_paths["input_mra_dir"] = args.input_mra_dir
    if args.output_base_dir:
        data_paths["output_base_dir"] = args.output_base_dir
    in_dir = Path(data_paths["input_mra_dir"]).resolve()
    out_dir = ensure_dir(Path(data_paths["output_base_dir"]).resolve())
    return in_dir, out_dir


def _module_script(name: str) -> Path:
    return REPO_ROOT / "scripts" / "modules" / name


def _write_terminal_metrics(
    case_out: Path,
    case_id: str,
    steps: list[dict],
    output_mask: Path,
    nodes_csv: Path,
    edges_csv: Path,
    nodes_labeled_csv: Path,
    m4_out: Path,
) -> None:
    artifacts = {
        "module1_mask": output_mask.exists(),
        "module2_nodes_csv": nodes_csv.exists(),
        "module2_edges_csv": edges_csv.exists(),
        "module3_nodes_labeled_csv": nodes_labeled_csv.exists(),
        "module4_multiclass_nii": (m4_out / f"{case_id}_multiclass.nii.gz").exists(),
        "module4_multiclass_summary_json": (m4_out / f"{case_id}_multiclass_summary.json").exists(),
        "e2e_run_report_json": (case_out / "e2e_run_report.json").exists(),
    }
    artifact_complete = all(artifacts.values())

    elapsed_by_module = {str(s.get("module", "")): float(s.get("elapsed_sec", 0.0)) for s in steps}
    elapsed_total_sec = float(sum(float(s.get("elapsed_sec", 0.0)) for s in steps))
    status_by_module = {str(s.get("module", "")): str(s.get("status", "")) for s in steps}
    failed_modules = [
        m for m, st in status_by_module.items() if st not in {"ok", "skipped_by_arg", "disabled", "fallback_precomputed"}
    ]

    module4_summary_path = m4_out / f"{case_id}_multiclass_summary.json"
    module4_summary: dict = {}
    if module4_summary_path.exists():
        try:
            module4_summary = json.loads(module4_summary_path.read_text(encoding="utf-8"))
        except Exception:
            module4_summary = {}

    terminal_metrics = {
        "case_id": case_id,
        "artifact_complete": artifact_complete,
        "artifacts": artifacts,
        "elapsed_total_sec": elapsed_total_sec,
        "elapsed_by_module": elapsed_by_module,
        "status_by_module": status_by_module,
        "failed_modules": failed_modules,
        "module4_terminal": {
            "num_mask_voxels": module4_summary.get("num_mask_voxels"),
            "num_labeled_voxels": module4_summary.get("num_labeled_voxels"),
            "num_unknown_voxels_in_mask": module4_summary.get("num_unknown_voxels_in_mask"),
            "out_of_mask_labeled_voxels": module4_summary.get("out_of_mask_labeled_voxels"),
            "unique_labels": module4_summary.get("unique_labels"),
            "label_counts_in_mask": module4_summary.get("label_counts_in_mask"),
        },
    }
    (case_out / "e2e_terminal_metrics.json").write_text(
        json.dumps(terminal_metrics, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _run_terminal_eval(
    config: dict,
    logger,
    case_id: str,
    output_base_dir: Path,
) -> None:
    eval_cfg = config.get("e2e_terminal_evaluation", {})
    enabled = bool(eval_cfg.get("enabled", True))
    if not enabled:
        return

    eval_script = REPO_ROOT / "scripts" / "orchestrator" / "evaluate_e2e_terminal_metrics.py"
    if not eval_script.exists():
        logger.warning("terminal eval script missing: %s", eval_script)
        return

    cmd = [
        sys.executable,
        str(eval_script),
        "--output_base_dir",
        str(output_base_dir),
        "--case_ids",
        case_id,
        "--dataset_name",
        str(eval_cfg.get("dataset_name", "")),
        "--run_id",
        str(eval_cfg.get("run_id", "")),
        "--output_csv",
        str(eval_cfg.get("output_csv", "e2e_metrics_per_case.csv")),
        "--output_summary_json",
        str(eval_cfg.get("output_summary_json", "e2e_metrics_summary.json")),
        "--output_log",
        str(eval_cfg.get("output_log", "e2e_eval_log.txt")),
    ]
    gt_bin = str(eval_cfg.get("gt_binary_dir", "")).strip()
    gt_mc = str(eval_cfg.get("gt_multiclass_dir", "")).strip()
    if gt_bin:
        cmd.extend(["--gt_binary_dir", str((REPO_ROOT / gt_bin).resolve()) if not Path(gt_bin).is_absolute() else gt_bin])
    if gt_mc:
        cmd.extend(
            ["--gt_multiclass_dir", str((REPO_ROOT / gt_mc).resolve()) if not Path(gt_mc).is_absolute() else gt_mc]
        )

    try:
        run_command(cmd, logger)
    except Exception as e:
        logger.warning("terminal metrics auto-eval failed (case=%s): %s", case_id, e)


def main() -> None:
    args = parse_args()
    logger = setup_logger("e2e-orchestrator")
    config = load_config(args.config)

    input_mra_dir, output_base_dir = _resolve_paths(config, args)
    case_id = args.case_id
    skip = set(args.skip_modules)

    m1_cfg = config.get("module1_segmentation", {})
    m0_cfg = config.get("module0_pre_enhancement", {})
    m2_cfg = config.get("module2_graph_construction", {})
    m3_cfg = config.get("module3_gnn_labeling", {})
    m4_cfg = config.get("module4_label_restoration", {})

    case_out = ensure_dir(output_base_dir / case_id)
    m1_out = ensure_dir(case_out / "module1_segmentation")
    m0_out = ensure_dir(case_out / "module0_pre_enhancement")
    m2_out = ensure_dir(case_out / "module2_graph_construction")
    m3_out = ensure_dir(case_out / "module3_gnn_labeling")
    m4_out = ensure_dir(case_out / "module4_label_restoration")

    steps: list[dict] = []

    input_mra = find_single_case_file(input_mra_dir, case_id)
    input_for_module1 = input_mra
    module0_enabled = bool(m0_cfg.get("enabled", True))
    module0_output = m0_out / m0_cfg.get("output_mra_name", "{case_id}.nii.gz").format(case_id=case_id)

    if module0_enabled and "0" not in skip:
        elapsed = run_command(
            [
                sys.executable,
                str(_module_script("pre_enhancement_module.py")),
                "--input_mra",
                str(input_mra),
                "--output_dir",
                str(m0_out),
                "--case_id",
                case_id,
                "--output_mra_name",
                m0_cfg.get("output_mra_name", "{case_id}.nii.gz"),
                "--clip_percentile",
                str(m0_cfg.get("clip_percentile", 99.5)),
                "--background_percentile",
                str(m0_cfg.get("background_percentile", 10.0)),
                "--frangi_sigma_start",
                str(m0_cfg.get("frangi_sigma_start", 1.0)),
                "--frangi_sigma_end",
                str(m0_cfg.get("frangi_sigma_end", 4.0)),
                "--frangi_sigma_step",
                str(m0_cfg.get("frangi_sigma_step", 1.0)),
                "--alpha",
                str(m0_cfg.get("alpha", 0.5)),
            ],
            logger,
        )
        require_file(module0_output, "module0 enhanced mra")
        input_for_module1 = module0_output
        steps.append({"module": "0_pre_enhancement", "elapsed_sec": round(elapsed, 3), "status": "ok"})
    elif module0_enabled and "0" in skip:
        steps.append({"module": "0_pre_enhancement", "elapsed_sec": 0.0, "status": "skipped_by_arg"})
    else:
        steps.append({"module": "0_pre_enhancement", "elapsed_sec": 0.0, "status": "disabled"})

    output_mask = m1_out / m1_cfg.get("output_mask_name", "{case_id}_mask.nii.gz").format(case_id=case_id)
    nodes_csv = m2_out / f"{case_id}_nodes.csv"
    edges_csv = m2_out / f"{case_id}_edges.csv"
    nodes_labeled_csv = m3_out / f"{case_id}_nodes_labeled.csv"

    if "1" not in skip:
        elapsed = run_command(
            [
                sys.executable,
                str(_module_script("segmentation_module.py")),
                "--input_mra",
                str(input_for_module1),
                "--output_mask_dir",
                str(m1_out),
                "--case_id",
                case_id,
                "--output_mask_name",
                m1_cfg.get("output_mask_name", "{case_id}_mask.nii.gz"),
                "--segmentation_script",
                str((REPO_ROOT / m1_cfg.get("inference_script", "")).resolve()) if m1_cfg.get("inference_script") else "",
                "--segmentation_cmd",
                m1_cfg.get("inference_cmd", ""),
                "--model_checkpoint",
                str((REPO_ROOT / m1_cfg.get("model_checkpoint", "")).resolve()) if m1_cfg.get("model_checkpoint") else "",
            ]
            + (["--dry_run"] if args.dry_run_module1 or m1_cfg.get("dry_run", False) else []),
            logger,
        )
        steps.append({"module": "1_segmentation", "elapsed_sec": round(elapsed, 3), "status": "ok"})
    require_file(output_mask, "module1 output mask")

    if "2" not in skip:
        elapsed = run_command(
            [
                sys.executable,
                str(_module_script("graph_construction_module.py")),
                "--input_mask",
                str(output_mask),
                "--output_dir",
                str(m2_out),
                "--graph_builder_script",
                str((REPO_ROOT / m2_cfg["graph_builder_script"]).resolve()),
                "--case_id",
                case_id,
                "--min_object_size",
                str(m2_cfg.get("min_object_size", 20)),
                "--center_mode",
                str(m2_cfg.get("center_mode", "skeleton_centroid")),
            ],
            logger,
        )
        steps.append({"module": "2_graph_construction", "elapsed_sec": round(elapsed, 3), "status": "ok"})
    require_file(nodes_csv, "module2 nodes")
    require_file(edges_csv, "module2 edges")

    if "3" not in skip:
        model_ckpt = (REPO_ROOT / m3_cfg["gnn_model_checkpoint"]).resolve()
        precomputed_dir = m3_cfg.get("precomputed_nodes_labeled_dir", "")
        precomputed_csv = None
        if precomputed_dir:
            precomputed_csv = (REPO_ROOT / precomputed_dir / f"{case_id}_nodes_labeled.csv").resolve()

        decode_cfg = m3_cfg.get("structured_decode", {}) or {}
        decode_enabled = decode_cfg.get("enabled", True)
        decode_mode = decode_cfg.get("mode", "gated_pooling_side") if decode_enabled else "none"
        class_table = decode_cfg.get(
            "class_table", "data/fudan/lists/fudan_class_id_table.json"
        )

        if model_ckpt.exists():
            m3_cmd = [
                sys.executable,
                str(_module_script("gnn_labeling_module.py")),
                "--nodes_csv",
                str(nodes_csv),
                "--edges_csv",
                str(edges_csv),
                "--output_dir",
                str(m3_out),
                "--infer_script",
                str((REPO_ROOT / m3_cfg["gnn_inference_script"]).resolve()),
                "--model_ckpt",
                str(model_ckpt),
                "--case_id",
                case_id,
                "--unknown_label",
                str(m3_cfg.get("unknown_label", 0)),
                "--structured_decode",
                str(decode_mode),
                "--class_table",
                str((REPO_ROOT / class_table).resolve()),
                "--topk",
                str(decode_cfg.get("topk", 5)),
                "--decode_alpha",
                str(decode_cfg.get("alpha", 0.5)),
                "--decode_iters",
                str(decode_cfg.get("iters", 2)),
                "--decode_gate_margin",
                str(decode_cfg.get("gate_margin", 0.5)),
                "--decode_side_min_abs_x_mm",
                str(decode_cfg.get("side_min_abs_x_mm", 1.0)),
            ]
            temp = m3_cfg.get("temperature", decode_cfg.get("temperature"))
            if temp is not None:
                m3_cmd.extend(["--temperature", str(temp)])
            elapsed = run_command(m3_cmd, logger)
            steps.append({"module": "3_gnn_labeling", "elapsed_sec": round(elapsed, 3), "status": "ok",
                          "structured_decode": decode_mode})
        elif precomputed_csv and precomputed_csv.exists():
            shutil.copy2(precomputed_csv, nodes_labeled_csv)
            steps.append({"module": "3_gnn_labeling", "elapsed_sec": 0.0, "status": "fallback_precomputed"})
            logger.info("Module3 fallback used: %s", precomputed_csv)
        else:
            raise FileNotFoundError(f"module3 needs checkpoint({model_ckpt}) or precomputed csv({precomputed_csv})")
    require_file(nodes_labeled_csv, "module3 labeled nodes")

    if "4" not in skip:
        p = m4_cfg.get("propagation_params", {}) or {}
        propagation_mode = str(m4_cfg.get("propagation_mode", "auto_complete"))
        auto_safe = m4_cfg.get("auto_safe_params", {}) or {}

        def _m4_cmd(params: dict, suffix: str = "") -> list:
            cmd = [
                sys.executable,
                str(_module_script("label_restoration_module.py")),
                "--mask_nii",
                str(output_mask),
                "--nodes_labeled_csv",
                str(nodes_labeled_csv),
                "--edges_csv",
                str(edges_csv),
                "--output_dir",
                str(m4_out),
                "--propagate_script",
                str((REPO_ROOT / m4_cfg["propagate_script"]).resolve()),
                "--unknown_label",
                str(params.get("unknown_label", 0)),
                "--densify_step",
                str(params.get("densify_step", 1.0)),
                "--densify_mode",
                str(params.get("densify_mode", "same_label_only")),
                "--smooth_iters",
                str(params.get("smooth_iters", 2)),
                "--smooth_connectivity",
                str(params.get("smooth_connectivity", 6)),
                "--smooth_min_votes",
                str(params.get("smooth_min_votes", 3)),
                "--min_seed_score",
                str(params.get("min_seed_score", 0.0)),
                "--max_nn_dist_voxel",
                str(params.get("max_nn_dist_voxel", float("inf"))),
                "--score_col",
                str(params.get("score_col", "model_score")),
            ]
            if suffix:
                cmd.extend(["--output_suffix", suffix])
            return cmd

        elapsed = run_command(_m4_cmd(p), logger)
        steps.append({
            "module": "4_label_restoration",
            "elapsed_sec": round(elapsed, 3),
            "status": "ok",
            "mode": propagation_mode,
            "output": f"{case_id}_multiclass.nii.gz",
        })

        if propagation_mode == "auto_complete_with_safe" or m4_cfg.get("also_emit_auto_safe", False):
            safe_p = {**p, **auto_safe}
            safe_out = ensure_dir(m4_out / "auto_safe")
            safe_cmd = _m4_cmd(safe_p, suffix="_safe")
            # run in subdir to avoid overwriting auto_complete multiclass
            safe_cmd[safe_cmd.index("--output_dir") + 1] = str(safe_out)
            elapsed_safe = run_command(safe_cmd, logger)
            # move safe outputs to main m4_out
            for f in safe_out.glob(f"{case_id}_multiclass_safe*"):
                f.rename(m4_out / f.name)
            steps.append({
                "module": "4_label_restoration_safe",
                "elapsed_sec": round(elapsed_safe, 3),
                "status": "ok",
                "mode": "auto_safe",
                "output": f"{case_id}_multiclass_safe.nii.gz",
            })

    report = {
        "case_id": case_id,
        "input_mra": str(input_mra),
        "module0_output_mra": str(module0_output) if module0_enabled and "0" not in skip else "",
        "output_base": str(case_out),
        "steps": steps,
        "finished_at_epoch": int(time.time()),
    }
    report_path = case_out / "e2e_run_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_terminal_metrics(
        case_out=case_out,
        case_id=case_id,
        steps=steps,
        output_mask=output_mask,
        nodes_csv=nodes_csv,
        edges_csv=edges_csv,
        nodes_labeled_csv=nodes_labeled_csv,
        m4_out=m4_out,
    )
    _run_terminal_eval(
        config=config,
        logger=logger,
        case_id=case_id,
        output_base_dir=output_base_dir,
    )
    logger.info("Pipeline finished. report=%s", report_path)


if __name__ == "__main__":
    main()
