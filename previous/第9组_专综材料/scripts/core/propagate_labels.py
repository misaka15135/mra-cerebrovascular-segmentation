"""
propagate_labels.py (v2: edge densification + KDTree)

作用：
1. 读取二值血管 mask
2. 读取 nodes_labeled.csv
3. 读取 edges.csv
4. 用 edge densification 生成更稠密的带标签种子点
5. 用 KD-Tree 将稠密种子标签传播到整个血管 mask 体素
6. 可选：在血管内部做若干轮多数平滑，减少碎片感
7. 输出：
   - *_multiclass.nii.gz
   - *_multiclass_summary.json

说明：
- 只使用非 0 标签种子
- 边插值默认仅在“同标签的边”上 densify；若边两端标签不同则不插值，避免硬跨类
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

import nibabel as nib
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree


def _infer_xyz_columns(df: pd.DataFrame) -> Tuple[str, str, str]:
    candidates = [c.lower() for c in df.columns]
    if all(c in candidates for c in ["x", "y", "z"]):
        colmap = {c.lower(): c for c in df.columns}
        return colmap["x"], colmap["y"], colmap["z"]
    raise ValueError(f"未找到 x,y,z 列。当前列为：{list(df.columns)}")


def _infer_label_column(df: pd.DataFrame, requested: str | None = None) -> str:
    if requested and requested in df.columns:
        return requested
    for col in ["label_id", "gt_label", "label", "pred_label"]:
        if col in df.columns:
            return col
    raise ValueError(f"未找到标签列。当前列为：{list(df.columns)}")


def _round_coords(arr: np.ndarray) -> np.ndarray:
    return np.round(arr).astype(np.int32)


def _make_seed_mask(
    shape: Tuple[int, int, int],
    coords_xyz: np.ndarray,
    labels: np.ndarray,
) -> np.ndarray:
    seed = np.zeros(shape, dtype=np.int16)
    icoords = _round_coords(coords_xyz)
    for (x, y, z), lab in zip(icoords, labels):
        if 0 <= x < shape[0] and 0 <= y < shape[1] and 0 <= z < shape[2] and lab > 0:
            seed[x, y, z] = np.int16(lab)
    return seed


def _neighbor_offsets(connectivity: int = 6) -> List[Tuple[int, int, int]]:
    if connectivity == 6:
        return [
            (-1, 0, 0), (1, 0, 0),
            (0, -1, 0), (0, 1, 0),
            (0, 0, -1), (0, 0, 1),
        ]
    elif connectivity == 26:
        out = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    if dx == 0 and dy == 0 and dz == 0:
                        continue
                    out.append((dx, dy, dz))
        return out
    raise ValueError("connectivity 仅支持 6 或 26")


def _shift(arr: np.ndarray, dx: int, dy: int, dz: int, fill: int = 0) -> np.ndarray:
    out = np.full_like(arr, fill)
    xs_src = slice(max(0, -dx), min(arr.shape[0], arr.shape[0] - dx))
    ys_src = slice(max(0, -dy), min(arr.shape[1], arr.shape[1] - dy))
    zs_src = slice(max(0, -dz), min(arr.shape[2], arr.shape[2] - dz))

    xs_dst = slice(max(0, dx), min(arr.shape[0], arr.shape[0] + dx))
    ys_dst = slice(max(0, dy), min(arr.shape[1], arr.shape[1] + dy))
    zs_dst = slice(max(0, dz), min(arr.shape[2], arr.shape[2] + dz))

    out[xs_dst, ys_dst, zs_dst] = arr[xs_src, ys_src, zs_src]
    return out


def _majority_smooth_in_mask(
    labels: np.ndarray,
    vessel_mask: np.ndarray,
    anchor_mask: np.ndarray,
    num_iters: int = 2,
    connectivity: int = 6,
    min_votes: int = 3,
) -> np.ndarray:
    cur = labels.copy()
    offsets = _neighbor_offsets(connectivity)
    class_ids = [int(c) for c in np.unique(cur) if c > 0]
    if not class_ids:
        return cur

    for _ in range(num_iters):
        best_label = cur.copy()
        best_votes = np.zeros(cur.shape, dtype=np.int16)

        for cid in class_ids:
            cid_mask = (cur == cid).astype(np.int16)
            votes = np.zeros(cur.shape, dtype=np.int16)
            for dx, dy, dz in offsets:
                votes += _shift(cid_mask, dx, dy, dz, fill=0)

            better = votes > best_votes
            best_votes[better] = votes[better]
            best_label[better] = cid

        can_update = vessel_mask & (~anchor_mask) & (best_votes >= min_votes) & (best_label > 0)
        cur[can_update] = best_label[can_update]

    return cur


def _densify_segment(p0: np.ndarray, p1: np.ndarray, step_voxel: float = 1.0) -> np.ndarray:
    vec = p1 - p0
    dist = float(np.linalg.norm(vec))
    if dist < 1e-8:
        return p0[None, :]
    n_steps = max(int(np.ceil(dist / max(step_voxel, 1e-6))), 1)
    ts = np.linspace(0.0, 1.0, n_steps + 1, dtype=np.float32)
    pts = p0[None, :] + ts[:, None] * vec[None, :]
    return pts


def _build_dense_seed_points(
    node_df: pd.DataFrame,
    edge_df: pd.DataFrame,
    xcol: str,
    ycol: str,
    zcol: str,
    lcol: str,
    unknown_label: int,
    densify_step: float,
    densify_mode: str,
) -> tuple[np.ndarray, np.ndarray, Dict[str, int]]:
    node_map = {}
    for _, row in node_df.iterrows():
        nid = int(row["node_id"])
        xyz = np.array([float(row[xcol]), float(row[ycol]), float(row[zcol])], dtype=np.float32)
        lab = int(row[lcol])
        node_map[nid] = (xyz, lab)

    seed_points = []
    seed_labels = []

    # 先放入原始节点种子
    original_node_seeds = 0
    for nid, (xyz, lab) in node_map.items():
        if lab != int(unknown_label):
            seed_points.append(xyz)
            seed_labels.append(lab)
            original_node_seeds += 1

    dense_edge_seeds = 0
    used_edges = 0
    skipped_cross_label_edges = 0
    skipped_unknown_edges = 0

    required_edge_cols = {"src_id", "dst_id"}
    miss = required_edge_cols - set(edge_df.columns)
    if miss:
        raise ValueError(f"edges.csv missing columns: {miss}")

    for _, row in edge_df.iterrows():
        s = int(row["src_id"])
        d = int(row["dst_id"])
        if s not in node_map or d not in node_map:
            continue

        p0, l0 = node_map[s]
        p1, l1 = node_map[d]

        if l0 == int(unknown_label) or l1 == int(unknown_label):
            skipped_unknown_edges += 1
            continue

        use_this_edge = False
        chosen_label = None

        if densify_mode == "same_label_only":
            if l0 == l1:
                use_this_edge = True
                chosen_label = l0
            else:
                skipped_cross_label_edges += 1

        elif densify_mode == "endpoint_majority":
            use_this_edge = True
            chosen_label = l0 if l0 == l1 else l0  # 简单保守：不等时偏向 src
        else:
            raise ValueError("densify_mode 仅支持 same_label_only 或 endpoint_majority")

        if not use_this_edge:
            continue

        pts = _densify_segment(p0, p1, step_voxel=densify_step)
        # 跳过首尾，避免重复节点太多
        if len(pts) > 2:
            pts_mid = pts[1:-1]
            for pt in pts_mid:
                seed_points.append(pt.astype(np.float32))
                seed_labels.append(int(chosen_label))
                dense_edge_seeds += 1
        used_edges += 1

    if len(seed_points) == 0:
        raise ValueError("有效种子数为 0；无法传播。请先检查 make_node_gt.py 或 label_graph.py 输出。")

    stats = {
        "original_node_seeds": int(original_node_seeds),
        "dense_edge_seeds": int(dense_edge_seeds),
        "used_edges_for_densify": int(used_edges),
        "skipped_unknown_edges": int(skipped_unknown_edges),
        "skipped_cross_label_edges": int(skipped_cross_label_edges),
    }
    return np.asarray(seed_points, dtype=np.float32), np.asarray(seed_labels, dtype=np.int16), stats


def build_argparser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser()
    p.add_argument("--mask_nii", type=str, required=True, help="二值血管 mask nii.gz")
    p.add_argument("--nodes_labeled_csv", type=str, required=True, help="含节点标签的 csv")
    p.add_argument("--edges_csv", type=str, required=True, help="graph_builder 导出的 edges.csv")
    p.add_argument("--output_dir", type=str, required=True, help="输出目录")
    p.add_argument("--label_col", type=str, default=None, help="标签列名；默认自动识别")
    p.add_argument("--unknown_label", type=int, default=0, help="unknown 标签 id，默认 0")
    p.add_argument("--densify_step", type=float, default=1.0, help="边插值步长（单位：voxel）")
    p.add_argument("--densify_mode", type=str, default="same_label_only",
                   choices=["same_label_only", "endpoint_majority"],
                   help="same_label_only 更保守，推荐默认")
    p.add_argument("--smooth_iters", type=int, default=2, help="血管内多数平滑迭代次数")
    p.add_argument("--smooth_connectivity", type=int, default=6, choices=[6, 26], help="平滑邻接方式")
    p.add_argument("--smooth_min_votes", type=int, default=3, help="多数平滑最少票数")
    # P2 low-confidence fallback (additive; defaults keep legacy behavior)
    p.add_argument("--score_col", type=str, default=None,
                   help="节点置信度列名；默认自动识别 model_score/score")
    p.add_argument("--min_seed_score", type=float, default=0.0,
                   help="低于该置信度的节点不作为种子（回退为 unknown，由高置信邻域填充）；默认 0.0=不过滤")
    p.add_argument("--max_nn_dist_voxel", type=float, default=float("inf"),
                   help="体素到最近种子距离超过该值则留 unknown，不硬填；默认 inf=不留空")
    return p


def _infer_score_column(df: pd.DataFrame, requested: str | None = None) -> str | None:
    if requested and requested in df.columns:
        return requested
    for c in ["model_score", "score", "prob", "confidence"]:
        if c in df.columns:
            return c
    return None


def main() -> None:
    args = build_argparser().parse_args()

    mask_nii = Path(args.mask_nii)
    nodes_labeled_csv = Path(args.nodes_labeled_csv)
    edges_csv = Path(args.edges_csv)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    mask_img = nib.load(str(mask_nii))
    mask = np.asarray(mask_img.get_fdata()) > 0

    node_df = pd.read_csv(nodes_labeled_csv)
    edge_df = pd.read_csv(edges_csv)

    xcol, ycol, zcol = _infer_xyz_columns(node_df)
    lcol = _infer_label_column(node_df, args.label_col)

    # P2 low-confidence fallback: drop low-score nodes as seeds (set to unknown)
    n_low_conf_seeds = 0
    if args.min_seed_score > 0.0:
        scol = _infer_score_column(node_df, args.score_col)
        if scol is not None:
            node_df = node_df.copy()
            low = node_df[scol].astype(float) < args.min_seed_score
            n_low_conf_seeds = int(low.sum())
            node_df.loc[low, lcol] = args.unknown_label

    dense_coords, dense_labels, densify_stats = _build_dense_seed_points(
        node_df=node_df,
        edge_df=edge_df,
        xcol=xcol,
        ycol=ycol,
        zcol=zcol,
        lcol=lcol,
        unknown_label=args.unknown_label,
        densify_step=args.densify_step,
        densify_mode=args.densify_mode,
    )

    tree = cKDTree(dense_coords)

    vessel_xyz = np.argwhere(mask).astype(np.float32)
    dists, nn_idx = tree.query(vessel_xyz, k=1)

    multiclass = np.zeros(mask.shape, dtype=np.int16)
    assigned_labels = dense_labels[nn_idx].astype(np.int16)
    # P2: voxels too far from any seed stay unknown instead of hard-filling
    n_far_unknown = 0
    if np.isfinite(args.max_nn_dist_voxel):
        far = dists > float(args.max_nn_dist_voxel)
        n_far_unknown = int(far.sum())
        assigned_labels[far] = np.int16(args.unknown_label)
    vx = vessel_xyz[:, 0].astype(np.int32)
    vy = vessel_xyz[:, 1].astype(np.int32)
    vz = vessel_xyz[:, 2].astype(np.int32)
    multiclass[vx, vy, vz] = assigned_labels

    anchor_mask = _make_seed_mask(mask.shape, dense_coords, dense_labels) > 0

    multiclass_smoothed = _majority_smooth_in_mask(
        labels=multiclass,
        vessel_mask=mask,
        anchor_mask=anchor_mask,
        num_iters=args.smooth_iters,
        connectivity=args.smooth_connectivity,
        min_votes=args.smooth_min_votes,
    )

    out_of_mask_labeled = int(((multiclass_smoothed > 0) & (~mask)).sum())
    unique_labels = sorted([int(v) for v in np.unique(multiclass_smoothed) if v >= 0])

    stem = mask_nii.name
    if stem.endswith(".nii.gz"):
        stem = stem[:-7]
    else:
        stem = mask_nii.stem
    if stem.endswith("_mask"):
        stem = stem[:-5]

    out_nii = output_dir / f"{stem}_multiclass.nii.gz"
    out_img = nib.Nifti1Image(multiclass_smoothed.astype(np.int16), affine=mask_img.affine, header=mask_img.header)
    nib.save(out_img, str(out_nii))

    label_counts = Counter(multiclass_smoothed[mask].astype(int).tolist())
    summary = {
        "mask_nii": str(mask_nii),
        "nodes_labeled_csv": str(nodes_labeled_csv),
        "edges_csv": str(edges_csv),
        "num_nodes_total": int(len(node_df)),
        "num_mask_voxels": int(mask.sum()),
        "num_labeled_voxels": int(((multiclass_smoothed > 0) & mask).sum()),
        "num_unknown_voxels_in_mask": int(((multiclass_smoothed == 0) & mask).sum()),
        "out_of_mask_labeled_voxels": out_of_mask_labeled,
        "unique_labels": unique_labels,
        "label_counts_in_mask": {str(k): int(v) for k, v in sorted(label_counts.items(), key=lambda kv: kv[0])},
        "nearest_distance_mean": float(np.mean(dists)) if len(dists) else None,
        "nearest_distance_max": float(np.max(dists)) if len(dists) else None,
        "densify_step": float(args.densify_step),
        "densify_mode": str(args.densify_mode),
        "smooth_iters": int(args.smooth_iters),
        "smooth_connectivity": int(args.smooth_connectivity),
        "smooth_min_votes": int(args.smooth_min_votes),
        "min_seed_score": float(args.min_seed_score),
        "n_low_conf_seeds_dropped": int(n_low_conf_seeds),
        "max_nn_dist_voxel": (None if not np.isfinite(args.max_nn_dist_voxel) else float(args.max_nn_dist_voxel)),
        "n_far_voxels_left_unknown": int(n_far_unknown),
        **densify_stats,
    }

    out_json = output_dir / f"{stem}_multiclass_summary.json"
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Saved: {out_nii}")
    print(f"Saved: {out_json}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
