#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
infer_gnn.py

读取：
- 单个 case 的 nodes_with_gt.csv 或 nodes.csv
- edges.csv
- gnn_model_best.pt

输出：
- *_nodes_labeled_baseline.csv  (model top-1, 未结构化解码)
- *_nodes_labeled.csv             (最终部署标签；默认 gated_pooling+side)
- *_gnn_pred_summary.json
"""

from __future__ import annotations

import os
import json
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

from torch_geometric.data import Data
from torch_geometric.nn import GATConv, GCNConv, SAGEConv
from feature_factory import build_features_for_schema
from gated_decode_lib import decode_gated_pooling_side, load_id_to_name


def resolve_temperature(model_ckpt: str, explicit: float | None) -> tuple[float, dict]:
    if explicit is not None:
        t = max(float(explicit), 1e-6)
        return t, {
            "calibration_enabled": t != 1.0,
            "calibration_source": "cli",
            "calibration_temperature": round(t, 4),
        }
    calib_path = Path(model_ckpt).resolve().parent / "calibration.json"
    if calib_path.is_file():
        with open(calib_path, encoding="utf-8") as f:
            data = json.load(f)
        t = max(float(data.get("temperature_T", 1.0)), 1e-6)
        return t, {
            "calibration_enabled": True,
            "calibration_source": str(calib_path),
            "calibration_temperature": round(t, 4),
            "calibration_fit_split": data.get("fit_split"),
        }
    return 1.0, {
        "calibration_enabled": False,
        "calibration_source": None,
        "calibration_temperature": 1.0,
    }


def build_edge_index(node_df: pd.DataFrame, edge_df: pd.DataFrame) -> torch.Tensor:
    node_ids = node_df["node_id"].tolist()
    id_to_idx = {int(nid): i for i, nid in enumerate(node_ids)}
    edges = []
    for _, row in edge_df.iterrows():
        s = int(row["src_id"])
        d = int(row["dst_id"])
        if s not in id_to_idx or d not in id_to_idx:
            continue
        si = id_to_idx[s]
        di = id_to_idx[d]
        edges.append([si, di])
        edges.append([di, si])
    if len(edges) == 0:
        return torch.zeros((2, 0), dtype=torch.long)
    return torch.tensor(edges, dtype=torch.long).t().contiguous()


class GCNNet(torch.nn.Module):
    def __init__(
        self,
        in_channels: int,
        hidden_channels: int,
        num_classes: int,
        dropout: float = 0.2,
        num_layers: int = 2,
    ):
        super().__init__()
        self.convs = torch.nn.ModuleList()
        self.convs.append(GCNConv(in_channels, hidden_channels))
        for _ in range(max(num_layers - 1, 1)):
            self.convs.append(GCNConv(hidden_channels, hidden_channels))
        self.cls = torch.nn.Linear(hidden_channels, num_classes)
        self.dropout = dropout

    def forward(self, x, edge_index):
        for conv in self.convs:
            x = conv(x, edge_index)
            x = F.relu(x)
            x = F.dropout(x, p=self.dropout, training=self.training)
        return self.cls(x)


class SAGENet(torch.nn.Module):
    def __init__(
        self,
        in_channels: int,
        hidden_channels: int,
        num_classes: int,
        dropout: float = 0.2,
        num_layers: int = 2,
    ):
        super().__init__()
        self.convs = torch.nn.ModuleList()
        self.convs.append(SAGEConv(in_channels, hidden_channels))
        for _ in range(max(num_layers - 1, 1)):
            self.convs.append(SAGEConv(hidden_channels, hidden_channels))
        self.cls = torch.nn.Linear(hidden_channels, num_classes)
        self.dropout = dropout

    def forward(self, x, edge_index):
        for conv in self.convs:
            x = conv(x, edge_index)
            x = F.relu(x)
            x = F.dropout(x, p=self.dropout, training=self.training)
        return self.cls(x)


class GATNet(torch.nn.Module):
    def __init__(
        self,
        in_channels: int,
        hidden_channels: int,
        num_classes: int,
        num_heads: int = 4,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.gat1 = GATConv(in_channels, hidden_channels, heads=num_heads, concat=True, dropout=dropout)
        self.norm1 = torch.nn.LayerNorm(hidden_channels * num_heads)
        self.gat2 = GATConv(hidden_channels * num_heads, hidden_channels, heads=1, concat=False, dropout=dropout)
        self.norm2 = torch.nn.LayerNorm(hidden_channels)
        self.cls = torch.nn.Linear(hidden_channels, num_classes)
        self.dropout = dropout

    def forward(self, x, edge_index):
        x = self.gat1(x, edge_index)
        x = self.norm1(x)
        x = F.elu(x)
        x = F.dropout(x, p=self.dropout, training=self.training)
        x = self.gat2(x, edge_index)
        x = self.norm2(x)
        x = F.elu(x)
        x = F.dropout(x, p=self.dropout, training=self.training)
        return self.cls(x)


def build_model_from_ckpt(ckpt: dict, device: torch.device) -> torch.nn.Module:
    model_type = str(ckpt.get("model_type", "gcn")).lower()
    in_channels = int(ckpt["in_channels"])
    hidden_channels = int(ckpt["hidden_channels"])
    num_classes = int(ckpt["num_classes"])
    num_layers = int(ckpt.get("num_layers", 2))

    if model_type == "gat":
        model = GATNet(
            in_channels=in_channels,
            hidden_channels=hidden_channels,
            num_classes=num_classes,
            num_heads=int(ckpt.get("num_heads", 4)),
            dropout=0.0,
        ).to(device)
    elif model_type == "sage":
        model = SAGENet(
            in_channels=in_channels,
            hidden_channels=hidden_channels,
            num_classes=num_classes,
            dropout=0.0,
            num_layers=num_layers,
        ).to(device)
    else:
        model = GCNNet(
            in_channels=in_channels,
            hidden_channels=hidden_channels,
            num_classes=num_classes,
            dropout=0.0,
            num_layers=num_layers,
        ).to(device)
    return model


def _case_name_from_nodes_path(nodes_csv: str) -> str:
    case_name = Path(nodes_csv).name
    if case_name.endswith("_nodes_with_gt.csv"):
        return case_name[:-18]
    if case_name.endswith("_nodes.csv"):
        return case_name[:-10]
    return Path(nodes_csv).stem


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--nodes_csv", type=str, required=True)
    parser.add_argument("--edges_csv", type=str, required=True)
    parser.add_argument("--model_ckpt", type=str, required=True)
    parser.add_argument("--output_dir", type=str, required=True)
    parser.add_argument("--unknown_label", type=int, default=0)
    parser.add_argument("--topk", type=int, default=5, help="top-k candidates for structured decode")
    parser.add_argument("--structured_decode", type=str, default="gated_pooling_side",
                        choices=["none", "gated_pooling_side"],
                        help="final label decode mode; none keeps model top-1")
    parser.add_argument("--class_table", type=str,
                        default="data/fudan/lists/fudan_class_id_table.json")
    parser.add_argument("--decode_alpha", type=float, default=0.5)
    parser.add_argument("--decode_iters", type=int, default=2)
    parser.add_argument("--decode_gate_margin", type=float, default=0.5)
    parser.add_argument("--decode_side_min_abs_x_mm", type=float, default=1.0)
    parser.add_argument("--temperature", type=float, default=None,
                        help="softmax temperature; default loads calibration.json beside ckpt if present")
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    node_df = pd.read_csv(args.nodes_csv)
    edge_df = pd.read_csv(args.edges_csv)

    required_node_cols = {"node_id", "x", "y", "z"}
    miss = required_node_cols - set(node_df.columns)
    if miss:
        raise ValueError(f"nodes.csv 缺少列: {miss}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ckpt = torch.load(args.model_ckpt, map_location=device)

    feature_schema = ckpt.get("feature_schema")
    if isinstance(feature_schema, list):
        feature_schema = [str(v) for v in feature_schema]
    else:
        feature_schema = None
    node_df, x, used_schema = build_features_for_schema(node_df, edge_df, feature_schema=feature_schema)
    expected_in = int(ckpt.get("in_channels", x.shape[1]))
    if x.shape[1] != expected_in:
        raise RuntimeError(
            f"Feature dim mismatch: built={x.shape[1]} but ckpt.in_channels={expected_in}, schema={used_schema}"
        )
    edge_index = build_edge_index(node_df, edge_df)

    model = build_model_from_ckpt(ckpt, device)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    temperature, calib_meta = resolve_temperature(args.model_ckpt, args.temperature)

    with torch.no_grad():
        logits = model(
            torch.tensor(x, dtype=torch.float32, device=device),
            edge_index.to(device),
        )
        if isinstance(logits, (tuple, list)):
            logits = logits[0]
        prob = torch.softmax(logits / temperature, dim=1)
        pred_idx = logits.argmax(dim=1).cpu().numpy()
        conf = prob.max(dim=1).values.cpu().numpy()
        k = min(int(args.topk), prob.shape[1])
        topk_prob, topk_idx = torch.topk(prob, k=k, dim=1)
        topk_prob = topk_prob.cpu().numpy()
        topk_idx = topk_idx.cpu().numpy()
        if k >= 2:
            margin = topk_prob[:, 0] - topk_prob[:, 1]
        else:
            margin = topk_prob[:, 0]

    index_to_label = {int(k): int(v) for k, v in ckpt["index_to_label"].items()}
    pred_label_id = np.array([index_to_label[int(i)] for i in pred_idx], dtype=np.int32)

    out_df = node_df.copy()
    out_df["label_id"] = pred_label_id
    out_df["label_source"] = str(ckpt.get("model_type", "gnn")).lower()
    out_df["model_score"] = conf.astype(np.float32)
    out_df["model_margin"] = margin.astype(np.float32)
    out_df["margin_top1_top2"] = margin.astype(np.float32)

    for rank in range(k):
        out_df[f"top{rank + 1}_label_id"] = [
            index_to_label[int(topk_idx[i, rank])] for i in range(len(pred_idx))
        ]
        out_df[f"top{rank + 1}_prob"] = topk_prob[:, rank].astype(np.float32)

    case_name = _case_name_from_nodes_path(args.nodes_csv)
    baseline_csv = os.path.join(args.output_dir, f"{case_name}_nodes_labeled_baseline.csv")
    out_csv = os.path.join(args.output_dir, f"{case_name}_nodes_labeled.csv")
    out_json = os.path.join(args.output_dir, f"{case_name}_gnn_pred_summary.json")

    decode_stats = {"structured_decode": args.structured_decode}
    if args.structured_decode == "gated_pooling_side":
        class_table = Path(args.class_table)
        if not class_table.is_file():
            raise FileNotFoundError(f"class_table not found: {class_table}")
        id_to_name = load_id_to_name(class_table)
        final_labels, decode_stats = decode_gated_pooling_side(
            out_df,
            edge_df,
            id_to_name,
            topk=k,
            alpha=float(args.decode_alpha),
            iters=int(args.decode_iters),
            gate_margin=float(args.decode_gate_margin),
            side_min_abs_x_mm=float(args.decode_side_min_abs_x_mm),
        )
        out_df["label_id_baseline"] = out_df["label_id"].astype(np.int32)
        out_df["label_id"] = final_labels.astype(np.int32)
        out_df["label_source"] = "gated_pooling_side"
        decode_stats["n_changed"] = int((final_labels != pred_label_id).sum())

    if args.structured_decode != "none":
        base_df = out_df.copy()
        base_df["label_id"] = base_df["label_id_baseline"].astype(np.int32)
        base_df["label_source"] = str(ckpt.get("model_type", "gnn")).lower()
        base_df.to_csv(baseline_csv, index=False)
        out_df.to_csv(out_csv, index=False)
    else:
        out_df.to_csv(out_csv, index=False)

    summary = {
        "nodes_csv": args.nodes_csv,
        "edges_csv": args.edges_csv,
        "model_ckpt": args.model_ckpt,
        "num_nodes": int(len(out_df)),
        "feature_schema": used_schema,
        "feature_dim": int(x.shape[1]),
        "topk": k,
        "temperature": float(temperature),
        **calib_meta,
        "structured_decode": args.structured_decode,
        "decode_stats": decode_stats,
        "outputs": {
            "final_labeled_csv": out_csv,
            "baseline_labeled_csv": baseline_csv if args.structured_decode != "none" else out_csv,
        },
        "label_counts_final": {
            str(int(k)): int(v) for k, v in out_df["label_id"].value_counts().sort_index().items()
        },
        "label_counts_baseline": {
            str(int(k)): int(v)
            for k, v in (out_df.get("label_id_baseline", out_df["label_id"])).value_counts().sort_index().items()
        },
    }

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"Saved: {out_csv}")
    if args.structured_decode != "none":
        print(f"Saved: {baseline_csv}")
    print(f"Saved: {out_json}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
