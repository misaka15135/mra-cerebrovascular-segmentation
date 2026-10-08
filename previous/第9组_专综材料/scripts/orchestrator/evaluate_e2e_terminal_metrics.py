from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

import nibabel as nib
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.segmentation.nnunet.nnunetv2.evaluation.vessel_geometry_topology_metrics import (
    compute_extended_vessel_metrics,
)

# Fudan native 多类体素整数 ID（与 fudan_class_id_table / VesNet 一致）：8 根主干大血管。
# ACOMM, BA, LICA, LM1, LVA, RICA, RM1, RVA
DEFAULT_MAJOR_FUDAN_CLASS_IDS: tuple[int, ...] = (1, 2, 9, 10, 21, 27, 28, 40)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Evaluate E2E terminal metrics (per-case + summary).")
    p.add_argument("--output_base_dir", required=True, help="E2E case root dir, e.g. outputs/e2e_pipeline_xxx")
    p.add_argument("--gt_binary_dir", default="", help="Optional binary GT dir, e.g. labelsTs")
    p.add_argument("--gt_multiclass_dir", default="", help="Optional multiclass GT dir")
    p.add_argument("--dataset_name", default="", help="Dataset name recorded in output rows")
    p.add_argument("--run_id", default="", help="Run id recorded in output rows")
    p.add_argument("--case_ids", default="", help="Comma-separated case ids. Empty means auto-discover dirs.")
    p.add_argument("--hd95_high_threshold", type=float, default=1.0)
    p.add_argument("--cldice_low_threshold", type=float, default=0.9)
    p.add_argument("--svr_low_threshold", type=float, default=0.9)
    p.add_argument("--output_csv", default="e2e_metrics_per_case.csv")
    p.add_argument("--output_summary_json", default="e2e_metrics_summary.json")
    p.add_argument("--output_log", default="e2e_eval_log.txt")
    p.add_argument(
        "--major_class_ids",
        default="",
        help=(
            "Comma-separated foreground class IDs for major_classes_macro_dice "
            f"(default: {','.join(str(x) for x in DEFAULT_MAJOR_FUDAN_CLASS_IDS)})"
        ),
    )
    return p.parse_args()


def _safe_float(v: Any) -> float:
    try:
        out = float(v)
    except Exception:
        return float("nan")
    if math.isinf(out):
        return float("nan")
    return out


def _dice_iou_fp_fn(ref: np.ndarray, pred: np.ndarray) -> tuple[float, float, int, int]:
    r = ref.astype(bool)
    p = pred.astype(bool)
    tp = int(np.sum(r & p))
    fp = int(np.sum(~r & p))
    fn = int(np.sum(r & ~p))
    denom_dice = 2 * tp + fp + fn
    denom_iou = tp + fp + fn
    dice = float(2 * tp / denom_dice) if denom_dice > 0 else float("nan")
    iou = float(tp / denom_iou) if denom_iou > 0 else float("nan")
    return dice, iou, fp, fn


def _case_ids(output_base: Path, case_ids_arg: str) -> list[str]:
    if case_ids_arg.strip():
        return [c.strip() for c in case_ids_arg.split(",") if c.strip()]
    return sorted([p.name for p in output_base.iterdir() if p.is_dir()])


def _resolve_gt_nii(base_dir: Path | None, case_id: str) -> Path | None:
    """支持扁平目录或 train|test/{case_id}.nii.gz（复旦 staging）。"""
    if base_dir is None:
        return None
    flat = base_dir / f"{case_id}.nii.gz"
    if flat.is_file():
        return flat
    for sub in ("train", "test"):
        p = base_dir / sub / f"{case_id}.nii.gz"
        if p.is_file():
            return p
    return None


def _load_nii(path: Path) -> tuple[np.ndarray, tuple[float, float, float]]:
    img = nib.load(str(path))
    data = np.asarray(img.get_fdata())
    zooms = img.header.get_zooms()[:3]
    spacing = (float(zooms[0]), float(zooms[1]), float(zooms[2]))
    return data, spacing


def _classwise_dice(pred_mc: np.ndarray, gt_mc: np.ndarray) -> tuple[float, float, str]:
    """Per-class Dice vs GT; macro = unweighted mean over classes in union(pred,gt)\\{0}.

    frequency_weighted_dice: sum_c (n_gt_c * Dice_c) / sum_c n_gt_c,
    where n_gt_c is the voxel count of class c in **GT** (foreground only). Classes with
    zero GT support do not contribute to the weight denominator.
    """
    labels = sorted(set(np.unique(pred_mc).tolist()) | set(np.unique(gt_mc).tolist()))
    labels = [int(x) for x in labels if int(x) != 0]
    if not labels:
        return float("nan"), float("nan"), "{}"

    dice_map: dict[str, float] = {}
    dices: list[float] = []
    weighted_num = 0.0
    weighted_den = 0.0
    for lb in labels:
        pred = pred_mc == lb
        gt = gt_mc == lb
        inter = int(np.sum(pred & gt))
        denom = int(np.sum(pred) + np.sum(gt))
        dice = float(2 * inter / denom) if denom > 0 else float("nan")
        dice_map[str(lb)] = dice
        if not math.isnan(dice):
            dices.append(dice)
        n_gt = int(np.sum(gt))
        if n_gt > 0 and not math.isnan(dice):
            weighted_num += float(n_gt) * dice
            weighted_den += float(n_gt)

    macro = float(np.mean(dices)) if dices else float("nan")
    freq_w = float(weighted_num / weighted_den) if weighted_den > 0 else float("nan")
    return macro, freq_w, json.dumps(dice_map, ensure_ascii=False, sort_keys=True)


def _parse_major_class_ids(arg: str) -> frozenset[int]:
    s = (arg or "").strip()
    if not s:
        return frozenset(DEFAULT_MAJOR_FUDAN_CLASS_IDS)
    out: list[int] = []
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        out.append(int(part))
    return frozenset(out) if out else frozenset(DEFAULT_MAJOR_FUDAN_CLASS_IDS)


def _major_classes_macro_dice(
    pred_mc: np.ndarray, gt_mc: np.ndarray, major_ids: frozenset[int]
) -> float:
    """Mean per-class Dice over `major_ids` that have GT voxels > 0 (其余跳过)."""
    dices: list[float] = []
    for lb in sorted(major_ids):
        if lb == 0:
            continue
        pred = pred_mc == lb
        gt = gt_mc == lb
        n_gt = int(np.sum(gt))
        if n_gt == 0:
            continue
        inter = int(np.sum(pred & gt))
        denom = int(np.sum(pred) + np.sum(gt))
        dice = float(2 * inter / denom) if denom > 0 else float("nan")
        if not math.isnan(dice):
            dices.append(dice)
    return float(np.mean(dices)) if dices else float("nan")


def _read_report(report_path: Path) -> dict[str, Any]:
    if not report_path.exists():
        return {}
    try:
        return json.loads(report_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _artifact_complete(case_root: Path, case_id: str) -> tuple[bool, str]:
    checks = [
        case_root / "module1_segmentation" / f"{case_id}_mask.nii.gz",
        case_root / "module2_graph_construction" / f"{case_id}_nodes.csv",
        case_root / "module2_graph_construction" / f"{case_id}_edges.csv",
        case_root / "module3_gnn_labeling" / f"{case_id}_nodes_labeled.csv",
        case_root / "module4_label_restoration" / f"{case_id}_multiclass.nii.gz",
        case_root / "e2e_run_report.json",
    ]
    for p in checks:
        if not p.exists():
            return False, f"missing_artifact:{p.name}"
    return True, ""


def _failure_stage_from_report(report: dict[str, Any]) -> str:
    steps = report.get("steps", [])
    for s in steps:
        status = str(s.get("status", ""))
        if status not in {"ok", "skipped_by_arg", "disabled", "fallback_precomputed"}:
            return f"{s.get('module', 'unknown')}:{status}"
    return ""


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return float("nan")
    return float(np.percentile(arr, q))


def _agg(values: list[float]) -> dict[str, float]:
    clean = [v for v in values if not math.isnan(v)]
    if not clean:
        return {"mean": float("nan"), "median": float("nan"), "p90": float("nan")}
    return {
        "mean": float(statistics.fmean(clean)),
        "median": float(statistics.median(clean)),
        "p90": _percentile(clean, 90),
    }


def _csv_header_matches(path: Path, fieldnames: list[str]) -> bool:
    if not path.exists():
        return True
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            r = csv.reader(f)
            header = next(r, None)
    except Exception:
        return False
    return list(header) == fieldnames


def _load_existing_rows(output_csv: Path, fieldnames: list[str]) -> dict[str, dict[str, Any]]:
    if not output_csv.exists():
        return {}
    existing: dict[str, dict[str, Any]] = {}
    try:
        with output_csv.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                case_id = str(row.get("case_id", "")).strip()
                if not case_id:
                    continue
                normalized: dict[str, Any] = {}
                for k in fieldnames:
                    normalized[k] = row.get(k, "")
                existing[case_id] = normalized
    except Exception:
        return {}
    return existing


def main() -> None:
    args = parse_args()
    output_base = Path(args.output_base_dir).resolve()
    gt_binary_dir = Path(args.gt_binary_dir).resolve() if args.gt_binary_dir else None
    gt_multiclass_dir = Path(args.gt_multiclass_dir).resolve() if args.gt_multiclass_dir else None
    major_ids = _parse_major_class_ids(args.major_class_ids)

    output_csv = output_base / args.output_csv
    output_summary_json = output_base / args.output_summary_json
    output_log = output_base / args.output_log

    cases = _case_ids(output_base, args.case_ids)
    logs: list[str] = []
    rows: list[dict[str, Any]] = []

    for case_id in cases:
        case_root = output_base / case_id
        row: dict[str, Any] = {
            "case_id": case_id,
            "dataset_name": args.dataset_name,
            "run_id": args.run_id,
            "success": 0,
            "failure_stage": "",
            "artifact_complete": 0,
            "multiclass_dice_macro": float("nan"),
            "frequency_weighted_dice": float("nan"),
            "major_classes_macro_dice": float("nan"),
            "multiclass_classwise_dice_json": "{}",
            "binary_dice": float("nan"),
            "binary_iou": float("nan"),
            "fp_voxels": float("nan"),
            "fn_voxels": float("nan"),
            "hd95_mm": float("nan"),
            "hd90_mm": float("nan"),
            "hd99_mm": float("nan"),
            "hd95_ref_to_pred_mm": float("nan"),
            "hd95_pred_to_ref_mm": float("nan"),
            "surface_ref_voxels": float("nan"),
            "surface_pred_voxels": float("nan"),
            "spacing_xyz_json": "[]",
            "clDice": float("nan"),
            "betti_beta0_error": float("nan"),
            "betti_beta1_proxy_error": float("nan"),
            "small_vessel_recall_0p0_0p5": float("nan"),
            "elapsed_m1_sec": float("nan"),
            "elapsed_m2_sec": float("nan"),
            "elapsed_m3_sec": float("nan"),
            "elapsed_m4_sec": float("nan"),
            "elapsed_total_sec": float("nan"),
        }

        complete, reason = _artifact_complete(case_root, case_id)
        row["artifact_complete"] = int(complete)
        if not complete:
            row["failure_stage"] = reason
            logs.append(f"[{case_id}] {reason}")

        report = _read_report(case_root / "e2e_run_report.json")
        if report:
            elapsed_total = 0.0
            steps = report.get("steps", [])
            for s in steps:
                mod = str(s.get("module", ""))
                el = _safe_float(s.get("elapsed_sec", float("nan")))
                if not math.isnan(el):
                    elapsed_total += el
                if mod == "1_segmentation":
                    row["elapsed_m1_sec"] = el
                elif mod == "2_graph_construction":
                    row["elapsed_m2_sec"] = el
                elif mod == "3_gnn_labeling":
                    row["elapsed_m3_sec"] = el
                elif mod == "4_label_restoration":
                    row["elapsed_m4_sec"] = el
            row["elapsed_total_sec"] = elapsed_total

            stage = _failure_stage_from_report(report)
            if stage and not row["failure_stage"]:
                row["failure_stage"] = stage
                logs.append(f"[{case_id}] {stage}")

        pred_mc_path = case_root / "module4_label_restoration" / f"{case_id}_multiclass.nii.gz"
        gt_bin_path = _resolve_gt_nii(gt_binary_dir, case_id) if gt_binary_dir else None
        if not pred_mc_path.exists():
            if not row["failure_stage"]:
                row["failure_stage"] = "missing_pred_multiclass"
            logs.append(f"[{case_id}] missing_pred_multiclass")
            rows.append(row)
            continue
        if gt_bin_path is None or (not gt_bin_path.exists()):
            logs.append(f"[{case_id}] missing_gt_binary:{gt_bin_path}")
            if row["artifact_complete"] == 1 and row["failure_stage"] == "":
                row["success"] = 1
            rows.append(row)
            continue

        try:
            pred_mc, spacing = _load_nii(pred_mc_path)
            gt_bin, _ = _load_nii(gt_bin_path)
            if pred_mc.shape != gt_bin.shape:
                row["failure_stage"] = "shape_mismatch_pred_vs_gt_bin"
                logs.append(f"[{case_id}] shape_mismatch pred={pred_mc.shape}, gt_bin={gt_bin.shape}")
                rows.append(row)
                continue

            pred_bin = pred_mc > 0
            gt_bin_bool = gt_bin > 0
            d, iou, fp, fn = _dice_iou_fp_fn(gt_bin_bool, pred_bin)
            row["binary_dice"] = d
            row["binary_iou"] = iou
            row["fp_voxels"] = fp
            row["fn_voxels"] = fn

            ext = compute_extended_vessel_metrics(
                mask_ref=gt_bin_bool.astype(np.uint8),
                mask_pred=pred_bin.astype(np.uint8),
                spacing=spacing,
            )
            row["hd95_mm"] = _safe_float(ext.get("HD95_mm", float("nan")))
            row["hd90_mm"] = _safe_float(ext.get("HD90_mm", float("nan")))
            row["hd99_mm"] = _safe_float(ext.get("HD99_mm", float("nan")))
            row["hd95_ref_to_pred_mm"] = _safe_float(ext.get("HD95_ref_to_pred_mm", float("nan")))
            row["hd95_pred_to_ref_mm"] = _safe_float(ext.get("HD95_pred_to_ref_mm", float("nan")))
            row["surface_ref_voxels"] = _safe_float(ext.get("surface_ref_voxels", float("nan")))
            row["surface_pred_voxels"] = _safe_float(ext.get("surface_pred_voxels", float("nan")))
            row["spacing_xyz_json"] = json.dumps(
                [float(spacing[0]), float(spacing[1]), float(spacing[2])], ensure_ascii=False
            )
            row["clDice"] = _safe_float(ext.get("clDice", float("nan")))
            row["betti_beta0_error"] = _safe_float(ext.get("Betti_beta0_error", float("nan")))
            row["betti_beta1_proxy_error"] = _safe_float(ext.get("Betti_beta1_proxy_error", float("nan")))
            row["small_vessel_recall_0p0_0p5"] = _safe_float(
                ext.get("SmallVesselRecall_0p0to0p5mm", float("nan"))
            )

            if gt_multiclass_dir:
                gt_mc_path = _resolve_gt_nii(gt_multiclass_dir, case_id)
                if gt_mc_path and gt_mc_path.exists():
                    gt_mc, _ = _load_nii(gt_mc_path)
                    if gt_mc.shape == pred_mc.shape:
                        pred_i = pred_mc.astype(np.int32)
                        gt_i = gt_mc.astype(np.int32)
                        macro, freq_w, class_json = _classwise_dice(pred_i, gt_i)
                        row["multiclass_dice_macro"] = macro
                        row["frequency_weighted_dice"] = freq_w
                        row["major_classes_macro_dice"] = _major_classes_macro_dice(pred_i, gt_i, major_ids)
                        row["multiclass_classwise_dice_json"] = class_json
                    else:
                        logs.append(f"[{case_id}] shape_mismatch pred_mc={pred_mc.shape}, gt_mc={gt_mc.shape}")
                else:
                    logs.append(f"[{case_id}] missing_gt_multiclass:{gt_mc_path}")

        except Exception as e:
            row["failure_stage"] = f"eval_error:{type(e).__name__}"
            logs.append(f"[{case_id}] eval_error: {e}")
            rows.append(row)
            continue

        if row["artifact_complete"] == 1 and row["failure_stage"] == "":
            row["success"] = 1
        rows.append(row)

    fieldnames = [
        "case_id",
        "dataset_name",
        "run_id",
        "success",
        "failure_stage",
        "artifact_complete",
        "multiclass_dice_macro",
        "frequency_weighted_dice",
        "major_classes_macro_dice",
        "multiclass_classwise_dice_json",
        "binary_dice",
        "binary_iou",
        "fp_voxels",
        "fn_voxels",
        "hd95_mm",
        "hd90_mm",
        "hd99_mm",
        "hd95_ref_to_pred_mm",
        "hd95_pred_to_ref_mm",
        "surface_ref_voxels",
        "surface_pred_voxels",
        "spacing_xyz_json",
        "clDice",
        "betti_beta0_error",
        "betti_beta1_proxy_error",
        "small_vessel_recall_0p0_0p5",
        "elapsed_m1_sec",
        "elapsed_m2_sec",
        "elapsed_m3_sec",
        "elapsed_m4_sec",
        "elapsed_total_sec",
    ]
    # Cumulative append/update behavior:
    # keep historical rows and overwrite same case_id with latest run result.
    all_discovered = _case_ids(output_base, "")
    schema_ok = _csv_header_matches(output_csv, fieldnames)
    if not schema_ok and len(cases) < len(all_discovered):
        print(
            "ERROR: e2e_metrics_per_case.csv header does not match this script (new columns). "
            "Re-run without --case_ids to refresh all case rows, or delete the CSV first.",
            file=sys.stderr,
        )
        sys.exit(1)
    existing_rows = _load_existing_rows(output_csv, fieldnames) if schema_ok else {}
    if not schema_ok:
        logs.append("[meta] CSV schema updated; rewriting per-case table from this run only (no merge).")
    for r in rows:
        existing_rows[str(r["case_id"])] = r
    merged_rows = [existing_rows[k] for k in sorted(existing_rows.keys())]

    with output_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in merged_rows:
            writer.writerow(r)

    n_total = len(merged_rows)
    n_success = int(sum(int(r["success"]) for r in merged_rows))
    n_failed = n_total - n_success
    success_rate = float(n_success / n_total) if n_total > 0 else float("nan")

    hd95_vals = [_safe_float(r["hd95_mm"]) for r in merged_rows]
    hd90_vals = [_safe_float(r["hd90_mm"]) for r in merged_rows]
    hd99_vals = [_safe_float(r["hd99_mm"]) for r in merged_rows]
    hd95_ref_to_pred_vals = [_safe_float(r["hd95_ref_to_pred_mm"]) for r in merged_rows]
    hd95_pred_to_ref_vals = [_safe_float(r["hd95_pred_to_ref_mm"]) for r in merged_rows]
    cldice_vals = [_safe_float(r["clDice"]) for r in merged_rows]
    svr_vals = [_safe_float(r["small_vessel_recall_0p0_0p5"]) for r in merged_rows]
    elapsed_vals = [_safe_float(r["elapsed_total_sec"]) for r in merged_rows]

    def _rate(vals: list[float], fn) -> float:
        clean = [v for v in vals if not math.isnan(v)]
        if not clean:
            return float("nan")
        return float(sum(1 for v in clean if fn(v)) / len(clean))

    summary = {
        "dataset_name": args.dataset_name,
        "run_id": args.run_id,
        "n_total": n_total,
        "n_success": n_success,
        "n_failed": n_failed,
        "success_rate": success_rate,
        "major_class_ids_for_macro_dice": sorted(major_ids),
        "metrics_agg": {
            "multiclass_dice_macro": _agg([_safe_float(r["multiclass_dice_macro"]) for r in merged_rows]),
            "frequency_weighted_dice": _agg([_safe_float(r["frequency_weighted_dice"]) for r in merged_rows]),
            "major_classes_macro_dice": _agg([_safe_float(r["major_classes_macro_dice"]) for r in merged_rows]),
            "binary_dice": _agg([_safe_float(r["binary_dice"]) for r in merged_rows]),
            "binary_iou": _agg([_safe_float(r["binary_iou"]) for r in merged_rows]),
            "hd90_mm": _agg(hd90_vals),
            "hd95_mm": _agg(hd95_vals),
            "hd99_mm": _agg(hd99_vals),
            "hd95_ref_to_pred_mm": _agg(hd95_ref_to_pred_vals),
            "hd95_pred_to_ref_mm": _agg(hd95_pred_to_ref_vals),
            "clDice": _agg(cldice_vals),
            "small_vessel_recall_0p0_0p5": _agg(svr_vals),
            "elapsed_total_sec": _agg(elapsed_vals),
        },
        "risk_rates": {
            "high_hd95_rate": _rate(hd95_vals, lambda x: x > args.hd95_high_threshold),
            "low_cldice_rate": _rate(cldice_vals, lambda x: x < args.cldice_low_threshold),
            "low_small_vessel_recall_rate": _rate(svr_vals, lambda x: x < args.svr_low_threshold),
        },
        "thresholds": {
            "hd95_high_threshold": args.hd95_high_threshold,
            "cldice_low_threshold": args.cldice_low_threshold,
            "svr_low_threshold": args.svr_low_threshold,
        },
        "output_files": {
            "per_case_csv": str(output_csv),
            "summary_json": str(output_summary_json),
            "eval_log": str(output_log),
        },
    }
    output_summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    output_log.write_text("\n".join(logs) + ("\n" if logs else ""), encoding="utf-8")

    print(f"Wrote: {output_csv}")
    print(f"Wrote: {output_summary_json}")
    print(f"Wrote: {output_log}")
    print(f"Cases: total={n_total}, success={n_success}, failed={n_failed}, success_rate={success_rate:.3f}")


if __name__ == "__main__":
    main()
