#!/usr/bin/env python3
"""Assign Fudan VesNet centerline semantic labels to graph nodes.

This supersedes sparse markup nearest-neighbor assignment for training labels:
node coordinates are transformed to Slicer LPS mm and matched to dense VesNet
centerline points. Polyline i receives the text label from markup point i.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import nibabel as nib
import numpy as np
import pandas as pd
import pyvista as pv
from scipy.spatial import cKDTree

from scripts.fudan.vesnet_centerline_common import (
    build_curves,
    find_case_dir,
    load_label_to_id,
    read_markup_labels,
    source_file_names,
)
from scripts.fudan.vesnet_semantics_common import load_yaml_aliases, voxel_ijk_to_slicer_lps_mm


def fudan_work() -> Path:
    raw = os.environ.get("FUDAN_WORK", "").strip()
    return Path(raw).resolve() if raw else ROOT / "data/fudan/fudan_nnunet_staging"


def find_volume(vol_root: Path, case: str) -> tuple[str, Path] | None:
    for split in ("train", "test"):
        p = vol_root / split / f"{case}_0000.nii.gz"
        if p.is_file():
            return split, p
    return None


def build_point_label_index(mesh: pv.PolyData, curves):
    points = np.asarray(mesh.points, dtype=np.float64)
    keep_point_ids: list[int] = []
    labels: list[int] = []
    curve_idxs: list[int] = []
    raw_labels: list[str] = []
    norm_labels: list[str] = []
    for curve in curves:
        if not curve.is_trainable:
            continue
        for pid in curve.point_ids:
            keep_point_ids.append(int(pid))
            labels.append(int(curve.class_id))
            curve_idxs.append(int(curve.curve_idx))
            raw_labels.append(curve.raw_label)
            norm_labels.append(curve.norm_label)
    if not keep_point_ids:
        raise RuntimeError("no trainable centerline points after filtering")
    point_ids = np.asarray(keep_point_ids, dtype=np.int64)
    return (
        points[point_ids],
        np.asarray(labels, dtype=np.int32),
        np.asarray(curve_idxs, dtype=np.int32),
        point_ids,
        np.asarray(raw_labels, dtype=object),
        np.asarray(norm_labels, dtype=object),
    )


def process_case(
    nodes_csv: Path,
    *,
    out_csv: Path,
    extracted_root: Path,
    vol_root: Path,
    class_table: Path,
    aliases: Path,
    source: str,
    ots_policy: str,
    max_dist_mm: float,
) -> dict[str, object]:
    case = nodes_csv.name.replace("_nodes_with_gt.csv", "")
    case_hit = find_case_dir(extracted_root, case)
    vol_hit = find_volume(vol_root, case)
    if case_hit is None or vol_hit is None:
        raise FileNotFoundError(f"case={case} case_dir={case_hit} volume={vol_hit}")
    split, base = case_hit
    _, vol_path = vol_hit
    vtk_name, mrk_name = source_file_names(source)
    vtk_path = base / "Data" / vtk_name
    mrk_path = base / "Data" / mrk_name
    if not vtk_path.is_file() or not mrk_path.is_file():
        raise FileNotFoundError(f"missing VesNet files: {vtk_path}, {mrk_path}")

    rep, merge = load_yaml_aliases(aliases)
    label_to_id = load_label_to_id(class_table)
    mesh = pv.read(vtk_path)
    labels = read_markup_labels(mrk_path)
    curves = build_curves(
        mesh=mesh,
        labels=labels,
        label_to_id=label_to_id,
        replace_after_upper=rep,
        merge_variants=merge,
        ots_policy=ots_policy,
    )
    train_points, train_class_ids, train_curve_idxs, train_point_ids, train_raw, train_norm = build_point_label_index(
        mesh, curves
    )
    tree = cKDTree(train_points)

    img = nib.load(str(vol_path))
    df_original = pd.read_csv(nodes_csv)
    if not {"x", "y", "z"}.issubset(df_original.columns):
        raise ValueError(f"missing x,y,z columns: {nodes_csv}")
    ijk = df_original[["x", "y", "z"]].values.astype(np.float64)
    lps = np.stack([voxel_ijk_to_slicer_lps_mm(img.affine, row) for row in ijk])
    dist, idx = tree.query(lps)
    dist = np.asarray(dist, dtype=np.float64)
    idx = np.asarray(idx, dtype=np.int64)
    ok = dist <= float(max_dist_mm)

    sem = np.zeros(len(df_original), dtype=np.int32)
    curve_idx = np.full(len(df_original), -1, dtype=np.int32)
    point_idx = np.full(len(df_original), -1, dtype=np.int32)
    raw_out = np.full(len(df_original), "", dtype=object)
    norm_out = np.full(len(df_original), "", dtype=object)
    sem[ok] = train_class_ids[idx[ok]]
    curve_idx[ok] = train_curve_idxs[idx[ok]]
    point_idx[ok] = train_point_ids[idx[ok]]
    raw_out[ok] = train_raw[idx[ok]]
    norm_out[ok] = train_norm[idx[ok]]

    df = df_original.copy()
    previous_sem = None
    if "semantic_label_id" in df_original.columns:
        old = df_original["semantic_label_id"].fillna(0).astype(int).values
        both = (old > 0) & (sem > 0)
        previous_sem = {
            "previous_nonzero": int((old > 0).sum()),
            "previous_nonzero_ratio": float((old > 0).mean()) if len(old) else 0.0,
            "same_class_when_both_nonzero": int(((old == sem) & both).sum()),
            "both_nonzero": int(both.sum()),
            "different_ratio_when_both_nonzero": float(((old != sem) & both).sum() / both.sum()) if both.any() else None,
        }

    df["semantic_label_id"] = sem
    df["semantic_centerline_dist_mm"] = dist.astype(np.float32)
    df["semantic_centerline_curve_idx"] = curve_idx
    df["semantic_centerline_point_idx"] = point_idx
    df["semantic_centerline_label_raw"] = raw_out
    df["semantic_centerline_label_norm"] = norm_out
    df["semantic_label_source"] = f"{source}VesNet_centerline"
    df["semantic_label_max_dist_mm"] = float(max_dist_mm)
    df["semantic_ots_policy"] = ots_policy

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False)

    labeled = sem > 0
    summary = {
        "case": case,
        "split": split,
        "nodes_csv": str(nodes_csv),
        "out_csv": str(out_csv),
        "volume": str(vol_path),
        "vtk": str(vtk_path),
        "markup": str(mrk_path),
        "source": source,
        "ots_policy": ots_policy,
        "max_dist_mm": float(max_dist_mm),
        "n_nodes": int(len(df)),
        "n_centerline_curves": int(len(curves)),
        "n_trainable_curves": int(sum(c.is_trainable for c in curves)),
        "n_trainable_centerline_points": int(len(train_points)),
        "n_semantic_nonzero": int(labeled.sum()),
        "semantic_labeled_ratio": float(labeled.mean()) if len(df) else 0.0,
        "median_centerline_dist_labeled_mm": float(np.median(dist[labeled])) if labeled.any() else None,
        "p90_centerline_dist_labeled_mm": float(np.percentile(dist[labeled], 90)) if labeled.any() else None,
        "median_centerline_dist_all_mm": float(np.median(dist)) if len(dist) else None,
        "p90_centerline_dist_all_mm": float(np.percentile(dist, 90)) if len(dist) else None,
        "previous_semantic_comparison": previous_sem,
    }
    summary_path = out_csv.with_name(out_csv.name.replace("_nodes_with_gt.csv", "_centerline_semantic_summary.json"))
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nodes-with-gt", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--extracted-root", type=Path, default=None)
    ap.add_argument("--vol-root", type=Path, default=None)
    ap.add_argument("--class-table", type=Path, default=None)
    ap.add_argument("--aliases", type=Path, default=None)
    ap.add_argument("--source", choices=("new", "ori"), default="new")
    ap.add_argument("--ots-policy", choices=("ignore", "class"), default="ignore")
    ap.add_argument("--max-dist-mm", type=float, default=6.0)
    args = ap.parse_args()

    fw = fudan_work()
    summary = process_case(
        args.nodes_with_gt.resolve(),
        out_csv=args.out.resolve(),
        extracted_root=(args.extracted_root or fw / "extracted").resolve(),
        vol_root=(args.vol_root or fw / "volumes").resolve(),
        class_table=(args.class_table or ROOT / "data/fudan/lists/fudan_class_id_table.json").resolve(),
        aliases=(args.aliases or ROOT / "config/fudan_vessel_label_aliases.yaml").resolve(),
        source=args.source,
        ots_policy=args.ots_policy,
        max_dist_mm=float(args.max_dist_mm),
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
