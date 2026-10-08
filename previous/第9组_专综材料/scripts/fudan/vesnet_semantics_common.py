"""
复旦 newVesNet / oriVesNet markup：label 字符串归一化、网格码识别、
以及 native NIfTI 体素坐标经 affine 到 Slicer LPS(mm) 的常用变换。

坐标约定（与抽样校验一致）：`nibabel.apply_affine(affine, ijk)` 得到体素中心在世界坐标，
再对 x、y 分量取负，可与 MRB 内 `newVesNet_Name.mrk.json` 的 `coordinateSystem: LPS` 控制点对齐。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np
from nibabel.affines import apply_affine

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore

GRID_REF_RE = re.compile(r"^R\d+C\d+$", re.IGNORECASE)
GRID_BUCKET = "__GRID_REF__"
_INDEX_PREFIX_RE = re.compile(r"^\s*\d+\s*:\s*(.+)$")


def load_yaml_aliases(path: Path) -> tuple[dict[str, str], dict[str, str]]:
    """返回 (replace_after_upper, variant_to_canonical)。"""
    if yaml is None or not path.is_file():
        return {}, {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    rep = {str(k).strip().upper(): str(v).strip().upper() for k, v in (raw.get("replace_after_upper") or {}).items()}
    merge_to = raw.get("merge_to_canonical") or {}
    variant_to_parent: dict[str, str] = {}
    for canon, variants in merge_to.items():
        c = str(canon).strip().upper()
        for v in variants or []:
            variant_to_parent[str(v).strip().upper()] = c
    return rep, variant_to_parent


def normalize_vesnet_label(
    raw: str,
    replace_after_upper: dict[str, str],
    merge_variants: dict[str, str],
) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    m = _INDEX_PREFIX_RE.match(s)
    if m:
        s = m.group(1).strip()
    s = s.upper()
    if not s:
        return ""
    s = replace_after_upper.get(s, s)
    s = merge_variants.get(s, s)
    return s


def vesnet_label_bucket(normalized: str) -> str:
    if not normalized:
        return "empty"
    if GRID_REF_RE.match(normalized):
        return "grid_ref"
    return "vessel"


def voxel_ijk_to_slicer_lps_mm(affine: np.ndarray, ijk: np.ndarray) -> np.ndarray:
    """ijk: (N,3) 或 (3,) float；返回 LPS mm (N,3)。"""
    ijk = np.atleast_2d(np.asarray(ijk, dtype=np.float64))
    world = np.array([apply_affine(affine, row) for row in ijk])
    out = world.copy()
    out[:, 0] *= -1.0
    out[:, 1] *= -1.0
    if out.shape[0] == 1:
        return out[0]
    return out


def load_fudan_class_table(path: Path) -> dict[str, Any]:
    import json

    return json.loads(path.read_text(encoding="utf-8"))
