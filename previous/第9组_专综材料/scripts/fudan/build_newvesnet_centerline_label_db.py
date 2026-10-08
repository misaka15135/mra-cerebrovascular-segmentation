#!/usr/bin/env python3
"""Build a line-level semantic database from Fudan VesNet centerlines."""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyvista as pv

from scripts.fudan.vesnet_centerline_common import (
    build_curves,
    curve_length_mm,
    iter_case_dirs,
    load_label_to_id,
    radius_stats_for_curve,
    read_markup_labels,
    scalar_mode_for_curve,
    source_file_names,
)
from scripts.fudan.vesnet_semantics_common import load_yaml_aliases


def fudan_work() -> Path:
    raw = os.environ.get("FUDAN_WORK", "").strip()
    return Path(raw).resolve() if raw else ROOT / "data/fudan/fudan_nnunet_staging"


def load_exclude(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.add(line)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--extracted-root", type=Path, default=None)
    ap.add_argument("--source", choices=("new", "ori"), default="new")
    ap.add_argument("--class-table", type=Path, default=None)
    ap.add_argument("--aliases", type=Path, default=None)
    ap.add_argument("--ots-policy", choices=("ignore", "class"), default="ignore")
    ap.add_argument("--out-csv", type=Path, default=None)
    ap.add_argument("--out-json", type=Path, default=None)
    ap.add_argument("--include-excluded", action="store_true")
    args = ap.parse_args()

    fw = fudan_work()
    extracted = (args.extracted_root or fw / "extracted").resolve()
    class_table = (args.class_table or ROOT / "data/fudan/lists/fudan_class_id_table.json").resolve()
    aliases = (args.aliases or ROOT / "config/fudan_vessel_label_aliases.yaml").resolve()
    out_dir = fw / "vesnet_centerline_labels"
    out_csv = (args.out_csv or out_dir / f"{args.source}vesnet_centerline_label_db.csv").resolve()
    out_json = (args.out_json or out_dir / f"{args.source}vesnet_centerline_label_db_summary.json").resolve()

    rep, merge = load_yaml_aliases(aliases)
    label_to_id = load_label_to_id(class_table)
    vtk_name, mrk_name = source_file_names(args.source)
    exclude = set() if args.include_excluded else load_exclude(ROOT / "data/fudan/lists/exclude_from_staging_train.txt")

    rows: list[dict[str, object]] = []
    errors: list[dict[str, str]] = []
    case_count = 0
    for split, case, base in iter_case_dirs(extracted):
        if case in exclude:
            continue
        vtk_path = base / "Data" / vtk_name
        mrk_path = base / "Data" / mrk_name
        if not vtk_path.is_file() or not mrk_path.is_file():
            errors.append({"case": case, "split": split, "error": "missing_vtk_or_markup"})
            continue
        try:
            mesh = pv.read(vtk_path)
            labels = read_markup_labels(mrk_path)
            curves = build_curves(
                mesh=mesh,
                labels=labels,
                label_to_id=label_to_id,
                replace_after_upper=rep,
                merge_variants=merge,
                ots_policy=args.ots_policy,
            )
        except Exception as exc:
            errors.append({"case": case, "split": split, "error": f"{type(exc).__name__}: {exc}"})
            continue
        case_count += 1
        points = mesh.points
        for curve in curves:
            scalar_mode, scalar_unique_count, scalar_unique_sample = scalar_mode_for_curve(mesh, curve.point_ids)
            radius_mean, radius_min, radius_max = radius_stats_for_curve(mesh, curve.point_ids)
            rows.append(
                {
                    "split": split,
                    "case": case,
                    "source": args.source,
                    "curve_idx": curve.curve_idx,
                    "raw_label": curve.raw_label,
                    "norm_label": curve.norm_label,
                    "bucket": curve.bucket,
                    "class_id": curve.class_id,
                    "is_trainable": int(curve.is_trainable),
                    "ignore_reason": curve.ignore_reason,
                    "n_points": int(len(curve.point_ids)),
                    "length_mm": curve_length_mm(points, curve.point_ids),
                    "radius_mean": radius_mean,
                    "radius_min": radius_min,
                    "radius_max": radius_max,
                    "labelColorScalar_mode": scalar_mode,
                    "labelColorScalar_unique_count": scalar_unique_count,
                    "labelColorScalar_unique_sample": scalar_unique_sample,
                    "vtk_path": str(vtk_path),
                    "markup_path": str(mrk_path),
                }
            )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "split",
        "case",
        "source",
        "curve_idx",
        "raw_label",
        "norm_label",
        "bucket",
        "class_id",
        "is_trainable",
        "ignore_reason",
        "n_points",
        "length_mm",
        "radius_mean",
        "radius_min",
        "radius_max",
        "labelColorScalar_mode",
        "labelColorScalar_unique_count",
        "labelColorScalar_unique_sample",
        "vtk_path",
        "markup_path",
    ]
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for row in rows:
            w.writerow(row)

    label_counts = Counter(str(r["norm_label"]) for r in rows if int(r["is_trainable"]) == 1)
    ignore_counts = Counter(str(r["ignore_reason"]) for r in rows if int(r["is_trainable"]) == 0)
    summary = {
        "source": args.source,
        "ots_policy": args.ots_policy,
        "extracted_root": str(extracted),
        "class_table": str(class_table),
        "aliases": str(aliases),
        "n_cases": case_count,
        "n_curves": len(rows),
        "n_trainable_curves": int(sum(int(r["is_trainable"]) for r in rows)),
        "n_ignored_curves": int(sum(1 - int(r["is_trainable"]) for r in rows)),
        "trainable_label_counts_top50": label_counts.most_common(50),
        "ignore_reason_counts": ignore_counts.most_common(),
        "errors": errors,
        "out_csv": str(out_csv),
    }
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
