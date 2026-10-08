"""Helpers for Fudan VesNet centerline semantic labels.

The MRB semantic vessel labels live in newVesNet.vtk / oriVesNet.vtk
polyline models plus the paired *_Name.mrk.json markups. In the audited
Fudan MRB files, polyline i corresponds to markup control point i. The VTK
labelColorScalar array is only a display aid and is not reliable in all cases.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pyvista as pv

from scripts.fudan.vesnet_semantics_common import (
    load_fudan_class_table,
    normalize_vesnet_label,
    vesnet_label_bucket,
)


@dataclass(frozen=True)
class CenterlineCurve:
    curve_idx: int
    point_ids: np.ndarray
    raw_label: str
    norm_label: str
    bucket: str
    class_id: int
    is_trainable: bool
    ignore_reason: str


def source_file_names(source: str) -> tuple[str, str]:
    if source not in {"new", "ori"}:
        raise ValueError(f"source must be 'new' or 'ori', got {source!r}")
    prefix = f"{source}VesNet"
    return f"{prefix}.vtk", f"{prefix}_Name.mrk.json"


def find_case_dir(extracted_root: Path, case: str) -> tuple[str, Path] | None:
    for split in ("train", "test"):
        base = extracted_root / split / case / case
        if base.is_dir():
            return split, base
    return None


def iter_case_dirs(extracted_root: Path) -> Iterable[tuple[str, str, Path]]:
    for split in ("train", "test"):
        split_dir = extracted_root / split
        if not split_dir.is_dir():
            continue
        for base in sorted(split_dir.glob("*_TOF/*_TOF")):
            yield split, base.name, base


def read_polyline_point_ids(mesh: pv.PolyData) -> list[np.ndarray]:
    lines = np.asarray(mesh.lines)
    out: list[np.ndarray] = []
    i = 0
    while i < len(lines):
        n = int(lines[i])
        out.append(lines[i + 1 : i + 1 + n].astype(np.int64, copy=False))
        i += n + 1
    return out


def read_markup_labels(mrk_path: Path) -> list[str]:
    obj = json.loads(mrk_path.read_text(encoding="utf-8"))
    cps = obj.get("markups", [{}])[0].get("controlPoints", [])
    return [str(cp.get("label", "")) for cp in cps]


def load_label_to_id(class_table_path: Path) -> dict[str, int]:
    table = load_fudan_class_table(class_table_path)
    return {str(k): int(v) for k, v in (table.get("label_to_fudan_class_id") or {}).items()}


def build_curves(
    *,
    mesh: pv.PolyData,
    labels: list[str],
    label_to_id: dict[str, int],
    replace_after_upper: dict[str, str],
    merge_variants: dict[str, str],
    ots_policy: str = "ignore",
) -> list[CenterlineCurve]:
    if ots_policy not in {"ignore", "class"}:
        raise ValueError("ots_policy must be ignore or class")
    line_ids = read_polyline_point_ids(mesh)
    if len(line_ids) != len(labels):
        raise ValueError(f"polyline/markup count mismatch: vtk={len(line_ids)} markup={len(labels)}")

    curves: list[CenterlineCurve] = []
    for idx, point_ids in enumerate(line_ids):
        raw = labels[idx]
        norm = normalize_vesnet_label(raw, replace_after_upper, merge_variants)
        bucket = vesnet_label_bucket(norm)
        class_id = 0
        ignore_reason = ""
        if bucket != "vessel":
            ignore_reason = bucket
        elif norm == "OTS" and ots_policy == "ignore":
            ignore_reason = "ots_ignored"
        else:
            class_id = int(label_to_id.get(norm, 0))
            if class_id <= 0:
                ignore_reason = "missing_class_id"
        curves.append(
            CenterlineCurve(
                curve_idx=idx,
                point_ids=point_ids,
                raw_label=raw,
                norm_label=norm,
                bucket=bucket,
                class_id=class_id,
                is_trainable=class_id > 0 and not ignore_reason,
                ignore_reason=ignore_reason,
            )
        )
    return curves


def curve_length_mm(points: np.ndarray, point_ids: np.ndarray) -> float:
    if len(point_ids) < 2:
        return 0.0
    xyz = points[point_ids]
    return float(np.linalg.norm(np.diff(xyz, axis=0), axis=1).sum())


def scalar_mode_for_curve(mesh: pv.PolyData, point_ids: np.ndarray) -> tuple[int | None, int, str]:
    if "labelColorScalar" not in mesh.point_data:
        return None, 0, ""
    scalars = np.asarray(mesh.point_data["labelColorScalar"])[point_ids].astype(np.int64, copy=False)
    if scalars.size == 0:
        return None, 0, ""
    uniq, counts = np.unique(scalars, return_counts=True)
    mode = int(uniq[int(np.argmax(counts))])
    sample = ";".join(str(int(x)) for x in uniq[:16])
    return mode, int(len(uniq)), sample


def radius_stats_for_curve(mesh: pv.PolyData, point_ids: np.ndarray) -> tuple[float | None, float | None, float | None]:
    if "radius" not in mesh.point_data or len(point_ids) == 0:
        return None, None, None
    r = np.asarray(mesh.point_data["radius"])[point_ids].astype(float, copy=False)
    return float(np.nanmean(r)), float(np.nanmin(r)), float(np.nanmax(r))


def label_counter(curves: Iterable[CenterlineCurve], trainable_only: bool = False) -> Counter[str]:
    c: Counter[str] = Counter()
    for curve in curves:
        if trainable_only and not curve.is_trainable:
            continue
        key = curve.norm_label or curve.raw_label or "__EMPTY__"
        c[key] += 1
    return c
