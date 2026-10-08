from __future__ import annotations

from collections import deque
from typing import Sequence

import numpy as np
import pandas as pd

DEFAULT_FEATURE_SCHEMA = ["x_norm", "y_norm", "z_norm", "degree_norm", "dist_norm"]
RECOMMENDED_V1_FEATURE_SCHEMA = [
    "x_norm",
    "y_norm",
    "z_norm",
    "degree_norm",
    "dist_norm",
    "is_leaf",
    "is_bifurcation",
    "mean_adj_edge_len_norm",
]
F0_TOPO_ONLY_SCHEMA = ["degree_norm", "is_leaf", "is_bifurcation", "mean_adj_edge_len_norm"]
F0_TOPO_ENHANCED_SCHEMA = [
    "degree_norm",
    "is_leaf",
    "is_bifurcation",
    "mean_adj_edge_len_norm",
    "neighbor_degree_mean_norm",
    "dist_to_leaf_hops_norm",
    "dist_to_bifurcation_hops_norm",
]
F1_SPATIAL_ONLY_SCHEMA = ["x_norm", "y_norm", "z_norm", "dist_norm"]
F2_SPATIAL_TOPO_SCHEMA = [
    "degree_norm",
    "is_leaf",
    "is_bifurcation",
    "mean_adj_edge_len_norm",
    "x_norm",
    "y_norm",
    "z_norm",
    "dist_norm",
]
F2_SPATIAL_TOPO_ENHANCED_SCHEMA = [
    "degree_norm",
    "is_leaf",
    "is_bifurcation",
    "mean_adj_edge_len_norm",
    "neighbor_degree_mean_norm",
    "dist_to_leaf_hops_norm",
    "dist_to_bifurcation_hops_norm",
    "x_norm",
    "y_norm",
    "z_norm",
    "dist_norm",
]


def compute_degree_from_edges(node_df: pd.DataFrame, edge_df: pd.DataFrame) -> pd.DataFrame:
    degree_map = {int(nid): 0 for nid in node_df["node_id"].tolist()}
    for _, row in edge_df.iterrows():
        s = int(row["src_id"])
        d = int(row["dst_id"])
        degree_map[s] = degree_map.get(s, 0) + 1
        degree_map[d] = degree_map.get(d, 0) + 1
    out = node_df.copy()
    out["degree"] = out["node_id"].map(degree_map).fillna(0).astype(int)
    return out


def normalize_xyz(node_df: pd.DataFrame) -> pd.DataFrame:
    out = node_df.copy()
    for axis in ["x", "y", "z"]:
        vals = out[axis].astype(np.float32).values
        vmin = vals.min()
        vmax = vals.max()
        if np.isclose(vmin, vmax):
            out[f"{axis}_norm"] = 0.5
        else:
            out[f"{axis}_norm"] = (vals - vmin) / (vmax - vmin)
    return out


def add_topology_features(node_df: pd.DataFrame, edge_df: pd.DataFrame) -> pd.DataFrame:
    out = node_df.copy()
    if "degree" not in out.columns:
        out = compute_degree_from_edges(out, edge_df)

    out["is_leaf"] = (out["degree"] <= 1).astype(np.float32)
    out["is_bifurcation"] = (out["degree"] >= 3).astype(np.float32)

    # Prefer precomputed physical edge length; fallback to coordinate-derived length.
    length_col = "length_mm" if "length_mm" in edge_df.columns else None
    acc = {int(nid): [] for nid in out["node_id"].tolist()}
    if length_col is not None:
        for _, row in edge_df.iterrows():
            s = int(row["src_id"])
            d = int(row["dst_id"])
            l = float(row[length_col])
            if s in acc:
                acc[s].append(l)
            if d in acc:
                acc[d].append(l)
    else:
        coord_cols = ["x_mm", "y_mm", "z_mm"] if set(["x_mm", "y_mm", "z_mm"]).issubset(out.columns) else ["x", "y", "z"]
        coord_map = {
            int(r["node_id"]): np.asarray([float(r[coord_cols[0]]), float(r[coord_cols[1]]), float(r[coord_cols[2]])], dtype=np.float32)
            for _, r in out[["node_id", *coord_cols]].iterrows()
        }
        for _, row in edge_df.iterrows():
            s = int(row["src_id"])
            d = int(row["dst_id"])
            if s not in coord_map or d not in coord_map:
                continue
            l = float(np.linalg.norm(coord_map[s] - coord_map[d]))
            if s in acc:
                acc[s].append(l)
            if d in acc:
                acc[d].append(l)
    out["mean_adj_edge_len"] = out["node_id"].map(lambda nid: float(np.mean(acc[int(nid)])) if acc[int(nid)] else 0.0)

    max_len = max(float(out["mean_adj_edge_len"].max()), 1.0)
    out["mean_adj_edge_len_norm"] = out["mean_adj_edge_len"].astype(np.float32) / max_len

    # Build undirected adjacency for graph-structure features.
    node_ids = [int(v) for v in out["node_id"].tolist()]
    adj = {nid: set() for nid in node_ids}
    for _, row in edge_df.iterrows():
        s = int(row["src_id"])
        d = int(row["dst_id"])
        if s in adj and d in adj:
            adj[s].add(d)
            adj[d].add(s)

    degree_map = {int(r["node_id"]): int(r["degree"]) for _, r in out[["node_id", "degree"]].iterrows()}
    neigh_deg_mean = []
    for nid in node_ids:
        neigh = adj[nid]
        if not neigh:
            neigh_deg_mean.append(0.0)
            continue
        vals = [float(degree_map.get(v, 0)) for v in neigh]
        neigh_deg_mean.append(float(np.mean(vals)))
    out["neighbor_degree_mean"] = np.asarray(neigh_deg_mean, dtype=np.float32)
    max_neigh_deg = max(float(out["neighbor_degree_mean"].max()), 1.0)
    out["neighbor_degree_mean_norm"] = out["neighbor_degree_mean"] / max_neigh_deg

    def _multi_source_hops(sources: set[int]) -> dict[int, int]:
        dist = {nid: -1 for nid in node_ids}
        if not sources:
            return {nid: 0 for nid in node_ids}
        q = deque()
        for s in sources:
            if s in dist:
                dist[s] = 0
                q.append(s)
        while q:
            cur = q.popleft()
            for nb in adj[cur]:
                if dist[nb] != -1:
                    continue
                dist[nb] = dist[cur] + 1
                q.append(nb)
        for nid, v in list(dist.items()):
            if v < 0:
                dist[nid] = 0
        return dist

    leaf_nodes = {nid for nid, deg in degree_map.items() if deg <= 1}
    bif_nodes = {nid for nid, deg in degree_map.items() if deg >= 3}
    leaf_dist = _multi_source_hops(leaf_nodes)
    bif_dist = _multi_source_hops(bif_nodes)
    out["dist_to_leaf_hops"] = out["node_id"].map(lambda x: float(leaf_dist.get(int(x), 0)))
    out["dist_to_bifurcation_hops"] = out["node_id"].map(lambda x: float(bif_dist.get(int(x), 0)))
    max_leaf_hops = max(float(out["dist_to_leaf_hops"].max()), 1.0)
    max_bif_hops = max(float(out["dist_to_bifurcation_hops"].max()), 1.0)
    out["dist_to_leaf_hops_norm"] = out["dist_to_leaf_hops"].astype(np.float32) / max_leaf_hops
    out["dist_to_bifurcation_hops_norm"] = out["dist_to_bifurcation_hops"].astype(np.float32) / max_bif_hops
    return out


def _resolve_dist_to_center(node_df: pd.DataFrame) -> pd.DataFrame:
    """
    Ensure dist_to_center exists with a meaningful value.

    Priority:
    1) existing dist_to_center
    2) dist_to_center_voxel
    3) dist_to_center_mm
    4) compute from (x, y, z) to geometric centroid
    """
    out = node_df.copy()
    if "dist_to_center" in out.columns:
        out["dist_to_center_source"] = "dist_to_center"
        return out

    if "dist_to_center_voxel" in out.columns:
        out["dist_to_center"] = out["dist_to_center_voxel"]
        out["dist_to_center_source"] = "dist_to_center_voxel"
        return out

    if "dist_to_center_mm" in out.columns:
        out["dist_to_center"] = out["dist_to_center_mm"]
        out["dist_to_center_source"] = "dist_to_center_mm"
        return out

    coords = out[["x", "y", "z"]].astype(np.float32).values
    center = coords.mean(axis=0, keepdims=True)
    out["dist_to_center"] = np.linalg.norm(coords - center, axis=1)
    out["dist_to_center_source"] = "computed_from_xyz_centroid"
    return out


def _ensure_base_columns(node_df: pd.DataFrame, edge_df: pd.DataFrame) -> pd.DataFrame:
    out = node_df.copy()
    if "degree" not in out.columns:
        out = compute_degree_from_edges(out, edge_df)
    out = _resolve_dist_to_center(out)
    out["degree"] = out["degree"].astype(np.float32)
    out["dist_to_center"] = out["dist_to_center"].astype(np.float32)
    out = normalize_xyz(out)

    deg_max = max(float(out["degree"].max()), 1.0)
    out["degree_norm"] = out["degree"] / deg_max
    dist_max = max(float(out["dist_to_center"].max()), 1.0)
    out["dist_norm"] = out["dist_to_center"] / dist_max
    return out


def build_features_for_schema(
    node_df: pd.DataFrame,
    edge_df: pd.DataFrame,
    feature_schema: Sequence[str] | None,
) -> tuple[pd.DataFrame, np.ndarray, list[str]]:
    schema = [str(v) for v in (feature_schema or DEFAULT_FEATURE_SCHEMA)]
    out = _ensure_base_columns(node_df, edge_df)
    out = add_topology_features(out, edge_df)

    missing = [c for c in schema if c not in out.columns]
    if missing:
        raise ValueError(f"feature columns missing for schema: {missing}")

    feats = np.stack([out[c].values.astype(np.float32) for c in schema], axis=1)
    return out, feats, schema
