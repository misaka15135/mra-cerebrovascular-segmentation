"""
几何、体积与拓扑类评估指标（血管二值分割）。

用于在 evaluate_predictions.compute_metrics 中按标签/区域追加：
- HD95：基于边界的对称 95% Hausdorff 距离（mm）
- clDice：离散骨架版 Centerline Dice（与常见论文实现一致）
- SmallVesselRecall_*：按 GT 内近似半径（到边界的 EDT）分桶的召回率
- Betti_beta0 / Betti_beta1_proxy 及相对 GT 的误差

Betti 说明：beta0 为 26-邻域连通分量个数。beta1 采用 beta1_proxy = beta0 - chi，
chi 为 skimage 的 Euler 示性数（26-邻域）。该代理在存在封闭空腔（beta2>0）时
可能偏离真实 beta1，对典型实心血管树通常可用；详见指标字典内注释键。
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.ndimage import binary_erosion, distance_transform_edt, generate_binary_structure, label


def _structure_26(ndim: int):
    return generate_binary_structure(ndim, 3)


def _apply_ignore(mask: np.ndarray, ignore_mask: Optional[np.ndarray]) -> np.ndarray:
    m = mask.astype(bool)
    if ignore_mask is not None:
        m = m & ~ignore_mask
    return m


def _bbox_slices(mask: np.ndarray, margin: int = 2) -> Optional[Tuple[slice, ...]]:
    if not np.any(mask):
        return None
    coords = np.where(mask)
    out = []
    for axis in range(mask.ndim):
        c = coords[axis]
        lo = max(int(c.min()) - margin, 0)
        hi = min(int(c.max()) + margin + 1, mask.shape[axis])
        out.append(slice(lo, hi))
    return tuple(out)


def _crop(mask: np.ndarray, slc: Tuple[slice, ...]) -> np.ndarray:
    return mask[slc]


def binary_surface(mask: np.ndarray, structure=None) -> np.ndarray:
    m = mask.astype(bool)
    if structure is None:
        structure = _structure_26(m.ndim)
    if not np.any(m):
        return np.zeros_like(m, dtype=bool)
    eroded = binary_erosion(m, structure=structure, border_value=0)
    return m & ~eroded


def compute_hd95_mm(
    mask_ref: np.ndarray,
    mask_pred: np.ndarray,
    spacing: Tuple[float, ...],
) -> float:
    """对称表面 HD95（mm）。spacing 与 mask 轴顺序一致（nnU-Net 数组为 z,y,x）。"""
    m0 = mask_ref.astype(bool)
    m1 = mask_pred.astype(bool)
    if not np.any(m0) and not np.any(m1):
        return float("nan")
    if not np.any(m0) or not np.any(m1):
        return float("nan")

    s0 = binary_surface(m0)
    s1 = binary_surface(m1)
    if not np.any(s0) or not np.any(s1):
        return float("nan")

    inv_s1 = ~s1
    inv_s0 = ~s0
    dt0 = distance_transform_edt(inv_s1, sampling=spacing)
    dt1 = distance_transform_edt(inv_s0, sampling=spacing)
    d_s0_to_s1 = dt0[s0]
    d_s1_to_s0 = dt1[s1]
    h01 = float(np.percentile(d_s0_to_s1, 95)) if d_s0_to_s1.size else float("nan")
    h10 = float(np.percentile(d_s1_to_s0, 95)) if d_s1_to_s0.size else float("nan")
    if np.isnan(h01) or np.isnan(h10):
        return float("nan")
    return max(h01, h10)


def compute_hd95_diagnostics(
    mask_ref: np.ndarray,
    mask_pred: np.ndarray,
    spacing: Tuple[float, ...],
) -> Dict[str, float]:
    """返回 HD95 诊断信息：双向分位与聚合分位。"""
    m0 = mask_ref.astype(bool)
    m1 = mask_pred.astype(bool)
    out: Dict[str, float] = {
        "HD95_mm": float("nan"),
        "HD90_mm": float("nan"),
        "HD99_mm": float("nan"),
        "HD95_ref_to_pred_mm": float("nan"),
        "HD95_pred_to_ref_mm": float("nan"),
        "surface_ref_voxels": 0.0,
        "surface_pred_voxels": 0.0,
    }
    if (not np.any(m0)) or (not np.any(m1)):
        return out

    s0 = binary_surface(m0)
    s1 = binary_surface(m1)
    out["surface_ref_voxels"] = float(np.sum(s0))
    out["surface_pred_voxels"] = float(np.sum(s1))
    if (not np.any(s0)) or (not np.any(s1)):
        return out

    dt0 = distance_transform_edt(~s1, sampling=spacing)
    dt1 = distance_transform_edt(~s0, sampling=spacing)
    d_s0_to_s1 = dt0[s0]
    d_s1_to_s0 = dt1[s1]
    if (d_s0_to_s1.size == 0) or (d_s1_to_s0.size == 0):
        return out

    h95_01 = float(np.percentile(d_s0_to_s1, 95))
    h95_10 = float(np.percentile(d_s1_to_s0, 95))
    if np.isnan(h95_01) or np.isnan(h95_10):
        return out

    comb = np.concatenate([d_s0_to_s1, d_s1_to_s0])
    out["HD95_ref_to_pred_mm"] = h95_01
    out["HD95_pred_to_ref_mm"] = h95_10
    out["HD95_mm"] = float(max(h95_01, h95_10))
    out["HD90_mm"] = float(np.percentile(comb, 90))
    out["HD99_mm"] = float(np.percentile(comb, 99))
    return out


def compute_cl_dice(mask_ref: np.ndarray, mask_pred: np.ndarray) -> float:
    """骨架版 clDice（调和平均），与常见实现一致。"""
    from skimage.morphology import skeletonize

    v_l = mask_ref.astype(bool)
    v_p = mask_pred.astype(bool)
    if not np.any(v_l) and not np.any(v_p):
        return float("nan")
    if not np.any(v_l) or not np.any(v_p):
        return float("nan")

    sk_l = skeletonize(v_l)
    sk_p = skeletonize(v_p)
    if not np.any(sk_l) or not np.any(sk_p):
        return float("nan")

    def cl_score(v, s):
        vs = np.sum(v & s)
        denom = np.sum(s)
        return vs / denom if denom > 0 else 0.0

    tprec = cl_score(v_p, sk_l)
    tsens = cl_score(v_l, sk_p)
    if tprec + tsens < 1e-8:
        return 0.0
    return float(2 * tprec * tsens / (tprec + tsens))


def compute_small_vessel_recall_bins(
    mask_ref: np.ndarray,
    mask_pred: np.ndarray,
    spacing: Tuple[float, ...],
    bin_edges_mm: Tuple[float, ...] = (0.5, 1.0, 2.0),
) -> Dict[str, float]:
    """
    在 GT 前景内用 EDT（到最近背景体素的物理距离）近似管腔半径，按上限分桶计算召回率。
    桶：<0.5, [0.5,1), [1,2), >=2 mm（最后一桶为 [2, inf)）。
    """
    ref = mask_ref.astype(bool)
    pred = mask_pred.astype(bool)
    out: Dict[str, float] = {}
    if not np.any(ref):
        for key in _svr_keys(bin_edges_mm):
            out[key] = float("nan")
        return out

    # 距离：前景体素到最近背景（mm）
    dist = distance_transform_edt(ref, sampling=spacing)
    edges = (0.0,) + tuple(bin_edges_mm) + (float("inf"),)
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        bin_mask = ref & (dist >= lo) & (dist < hi)
        n = int(np.sum(bin_mask))
        label_name = _svr_bin_label(lo, hi)
        key = f"SmallVesselRecall_{label_name}"
        if n == 0:
            out[key] = float("nan")
        else:
            out[key] = float(np.sum(bin_mask & pred) / n)
    return out


def _svr_bin_label(lo: float, hi: float) -> str:
    if hi == float("inf"):
        return f"gte{lo:.1f}mm".replace(".", "p")
    return f"{lo:.1f}to{hi:.1f}mm".replace(".", "p")


def _svr_keys(bin_edges_mm: Tuple[float, ...]) -> List[str]:
    edges = (0.0,) + tuple(bin_edges_mm) + (float("inf"),)
    keys = []
    for i in range(len(edges) - 1):
        keys.append(f"SmallVesselRecall_{_svr_bin_label(edges[i], edges[i + 1])}")
    return keys


def compute_betti_proxy(mask: np.ndarray) -> Tuple[int, float, float]:
    """
    返回 (beta0 连通分量数, euler chi, beta1_proxy)。
    beta1_proxy = beta0 - chi；若存在 beta2>0 的空腔，该代理可能偏差。
    """
    m = mask.astype(bool)
    if not np.any(m):
        return 0, 0.0, 0.0
    struct = _structure_26(m.ndim)
    _, beta0 = label(m, structure=struct)
    try:
        from skimage.measure import euler_number

        chi = float(euler_number(m, connectivity=3))
    except Exception:
        chi = float("nan")
    beta1_proxy = float(beta0 - chi) if not np.isnan(chi) else float("nan")
    return int(beta0), chi, beta1_proxy


def compute_extended_vessel_metrics(
    mask_ref: np.ndarray,
    mask_pred: np.ndarray,
    spacing: Tuple[float, ...],
    ignore_mask: Optional[np.ndarray] = None,
    bin_edges_mm: Tuple[float, ...] = (0.5, 1.0, 2.0),
    crop_margin: int = 4,
) -> Dict[str, float]:
    """
    对单个二值区域计算扩展指标，返回扁平字典（可写入 summary JSON）。
    """
    m_ref = _apply_ignore(mask_ref, ignore_mask)
    m_pred = _apply_ignore(mask_pred, ignore_mask)
    union = m_ref | m_pred
    slc = _bbox_slices(union, margin=crop_margin)
    if slc is None:
        base = {
            "HD95_mm": float("nan"),
            "clDice": float("nan"),
            "Betti_beta0_ref": 0,
            "Betti_beta0_pred": 0,
            "Betti_beta0_error": 0,
            "Betti_chi_ref": float("nan"),
            "Betti_chi_pred": float("nan"),
            "Betti_beta1_proxy_ref": float("nan"),
            "Betti_beta1_proxy_pred": float("nan"),
            "Betti_beta1_proxy_error": float("nan"),
        }
        for k in _svr_keys(bin_edges_mm):
            base[k] = float("nan")
        return base

    r = _crop(m_ref, slc)
    p = _crop(m_pred, slc)

    metrics: Dict[str, float] = {}
    metrics.update(compute_hd95_diagnostics(r, p, spacing))
    metrics["clDice"] = compute_cl_dice(r, p)

    svr = compute_small_vessel_recall_bins(r, p, spacing, bin_edges_mm)
    metrics.update(svr)

    b0r, chir, b1r = compute_betti_proxy(r)
    b0p, chip, b1p = compute_betti_proxy(p)
    metrics["Betti_beta0_ref"] = float(b0r)
    metrics["Betti_beta0_pred"] = float(b0p)
    metrics["Betti_beta0_error"] = float(abs(b0p - b0r))
    metrics["Betti_chi_ref"] = chir
    metrics["Betti_chi_pred"] = chip
    metrics["Betti_beta1_proxy_ref"] = b1r
    metrics["Betti_beta1_proxy_pred"] = b1p
    metrics["Betti_beta1_proxy_error"] = (
        float(abs(b1p - b1r)) if not (np.isnan(b1p) or np.isnan(b1r)) else float("nan")
    )
    return metrics
