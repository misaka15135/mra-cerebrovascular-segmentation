"""
graph_builder.py (接口修正版)

修正目标：
1. 明确输出两套坐标：
   - x, y, z            : voxel / array index 坐标（给 Week2/GT 对齐/KDTree 用）
   - x_mm, y_mm, z_mm   : mm 坐标（展示/后续扩展用）
2. 明确输出两套中心距离：
   - dist_to_center_voxel
   - dist_to_center_mm
3. 与下游 make_node_gt.py / propagate_labels.py 完全对齐

说明：
- skan 在 Skeleton(..., spacing=spacing) 后，summarize(sk) 里的 coord-src-* / coord-dst-* 已带 spacing。
- 因此需要除以 spacing 才能还原 voxel index。
"""

from __future__ import annotations

import os
import argparse
import time
import json
import numpy as np
import pandas as pd
import nibabel as nib

from skimage.morphology import skeletonize, remove_small_objects
from skan import Skeleton, summarize
import networkx as nx


def load_nifti(path: str):
    path = path.strip()
    nii = nib.load(path)
    data = nii.get_fdata()
    affine = nii.affine
    header = nii.header.copy()
    spacing = tuple(float(v) for v in nii.header.get_zooms()[:3])
    return data, affine, header, spacing


def save_nifti(data, affine, header, path: str):
    out = nib.Nifti1Image(data.astype(np.uint8), affine, header=header)
    nib.save(out, path)


def clean_mask(mask: np.ndarray, min_size: int = 20) -> np.ndarray:
    mask = mask > 0
    mask = remove_small_objects(mask, min_size=max(int(min_size), 1))
    return mask


def compute_center_voxel(mask: np.ndarray, skeleton: np.ndarray, mode: str = "skeleton_centroid") -> np.ndarray:
    if mode == "mask_centroid":
        coords = np.argwhere(mask).astype(np.float64)
        if len(coords) == 0:
            raise ValueError("mask is empty")
        return coords.mean(axis=0)

    if mode == "bbox_center":
        coords = np.argwhere(mask).astype(np.float64)
        if len(coords) == 0:
            raise ValueError("mask is empty")
        min_c = coords.min(axis=0)
        max_c = coords.max(axis=0)
        return (min_c + max_c) / 2.0

    if mode == "skeleton_centroid":
        coords = np.argwhere(skeleton).astype(np.float64)
        if len(coords) == 0:
            raise ValueError("skeleton is empty")
        return coords.mean(axis=0)

    raise ValueError(f"Unknown center mode: {mode}")


def scaled_to_voxel(coords_scaled: np.ndarray, spacing: tuple[float, float, float]) -> np.ndarray:
    spacing_arr = np.asarray(spacing, dtype=np.float64)
    return coords_scaled / spacing_arr[None, :]


def voxel_to_mm(coords_voxel: np.ndarray, spacing: tuple[float, float, float]) -> np.ndarray:
    spacing_arr = np.asarray(spacing, dtype=np.float64)
    return coords_voxel * spacing_arr[None, :]


def extract_nodes_edges(branch_data: pd.DataFrame, spacing: tuple[float, float, float]):
    node_dict = {}
    edges = []

    for _, row in branch_data.iterrows():
        src_id = int(row["node-id-src"])
        dst_id = int(row["node-id-dst"])

        src_scaled = np.array([
            float(row["coord-src-0"]),
            float(row["coord-src-1"]),
            float(row["coord-src-2"]),
        ], dtype=np.float64)
        dst_scaled = np.array([
            float(row["coord-dst-0"]),
            float(row["coord-dst-1"]),
            float(row["coord-dst-2"]),
        ], dtype=np.float64)

        src_voxel = scaled_to_voxel(src_scaled[None, :], spacing)[0]
        dst_voxel = scaled_to_voxel(dst_scaled[None, :], spacing)[0]

        if src_id not in node_dict:
            node_dict[src_id] = {
                "node_id": src_id,
                "x": float(src_voxel[0]),
                "y": float(src_voxel[1]),
                "z": float(src_voxel[2]),
                "x_mm": float(src_scaled[0]),
                "y_mm": float(src_scaled[1]),
                "z_mm": float(src_scaled[2]),
            }

        if dst_id not in node_dict:
            node_dict[dst_id] = {
                "node_id": dst_id,
                "x": float(dst_voxel[0]),
                "y": float(dst_voxel[1]),
                "z": float(dst_voxel[2]),
                "x_mm": float(dst_scaled[0]),
                "y_mm": float(dst_scaled[1]),
                "z_mm": float(dst_scaled[2]),
            }

        edges.append({
            "src_id": src_id,
            "dst_id": dst_id,
            "length_mm": float(row.get("branch-distance", 0.0))
        })

    node_df = pd.DataFrame(sorted(node_dict.values(), key=lambda d: d["node_id"]))
    edge_df = pd.DataFrame(edges)
    return node_df, edge_df


def add_spatial_features(node_df: pd.DataFrame, center_voxel: np.ndarray, spacing: tuple[float, float, float]) -> pd.DataFrame:
    coords_voxel = node_df[["x", "y", "z"]].values.astype(np.float64)
    coords_mm = node_df[["x_mm", "y_mm", "z_mm"]].values.astype(np.float64)

    center_voxel = np.asarray(center_voxel, dtype=np.float64)
    center_mm = center_voxel * np.asarray(spacing, dtype=np.float64)

    node_df = node_df.copy()
    node_df["dist_to_center_voxel"] = np.linalg.norm(coords_voxel - center_voxel, axis=1)
    node_df["dist_to_center_mm"] = np.linalg.norm(coords_mm - center_mm, axis=1)

    # 为兼容旧版 label_graph.py，这里保留 dist_to_center，但明确采用 voxel 距离
    node_df["dist_to_center"] = node_df["dist_to_center_voxel"]
    return node_df


def process_case(input_path: str, output_dir: str, args) -> dict:
    case_name = os.path.basename(input_path).replace(".nii.gz", "")
    print(f"\nProcessing: {case_name}")

    t0 = time.time()

    data, affine, header, spacing = load_nifti(input_path)
    mask = clean_mask(data, args.min_object_size)

    skeleton = skeletonize(mask)

    skel_path = os.path.join(output_dir, f"{case_name}_skeleton.nii.gz")
    save_nifti(skeleton, affine, header, skel_path)

    sk = Skeleton(skeleton, spacing=spacing)
    branch_data = summarize(sk, separator='-')

    branch_csv = os.path.join(output_dir, f"{case_name}_branch_data.csv")
    branch_data.to_csv(branch_csv, index=False)

    node_df, edge_df = extract_nodes_edges(branch_data, spacing=spacing)

    center_voxel = compute_center_voxel(mask, skeleton, args.center_mode)
    node_df = add_spatial_features(node_df, center_voxel=center_voxel, spacing=spacing)

    node_csv = os.path.join(output_dir, f"{case_name}_nodes.csv")
    edge_csv = os.path.join(output_dir, f"{case_name}_edges.csv")
    node_df.to_csv(node_csv, index=False)
    edge_df.to_csv(edge_csv, index=False)

    if args.save_graphml:
        G = nx.Graph()
        for _, row in node_df.iterrows():
            G.add_node(
                int(row["node_id"]),
                x=float(row["x"]),
                y=float(row["y"]),
                z=float(row["z"]),
                x_mm=float(row["x_mm"]),
                y_mm=float(row["y_mm"]),
                z_mm=float(row["z_mm"]),
                dist_to_center=float(row["dist_to_center"]),
            )
        for _, row in edge_df.iterrows():
            G.add_edge(
                int(row["src_id"]),
                int(row["dst_id"]),
                weight=float(row["length_mm"]),
            )
        nx.write_graphml(G, os.path.join(output_dir, f"{case_name}.graphml"))

    summary = {
        "case": case_name,
        "spacing": [float(v) for v in spacing],
        "nodes": int(len(node_df)),
        "edges": int(len(edge_df)),
        "branches": int(len(branch_data)),
        "skeleton_voxels": int(np.count_nonzero(skeleton)),
        "time_sec": round(time.time() - t0, 2),
    }
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input_file", type=str, default=None)
    parser.add_argument("--input_dir", type=str, default=None)
    parser.add_argument("--output_dir", type=str, required=True)
    parser.add_argument("--min_object_size", type=int, default=20)
    parser.add_argument("--center_mode", type=str, default="skeleton_centroid")
    parser.add_argument("--save_graphml", action="store_true")
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)
    summaries = []

    if args.input_file:
        summaries.append(process_case(args.input_file, args.output_dir, args))
    elif args.input_dir:
        files = sorted([f for f in os.listdir(args.input_dir) if f.endswith(".nii.gz")])
        for f in files:
            summaries.append(process_case(os.path.join(args.input_dir, f), args.output_dir, args))
    else:
        raise ValueError("Provide --input_file or --input_dir")

    pd.DataFrame(summaries).to_csv(os.path.join(args.output_dir, "batch_summary.csv"), index=False)
    print("\nDone.")


if __name__ == "__main__":
    main()
