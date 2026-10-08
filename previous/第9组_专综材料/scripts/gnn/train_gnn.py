#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
train_gnn.py

鏈€灏忓彲璁粌鐗堬細
1. 璇诲彇澶氫釜 case 鐨?nodes_with_gt.csv + edges.csv
2. 鏋勫缓 PyTorch Geometric Data
3. 杩囨护 gt_label=0 鐨?unknown 鑺傜偣
4. 璁粌涓€涓畝鍗?GCN 鍋氳妭鐐瑰垎绫?
5. 淇濆瓨妯″瀷銆佺被鍒俊鎭€佽瘎浼扮粨鏋?

鐢ㄦ硶绀轰緥锛?
python train_gnn.py \
  --nodes_dir outputs/week2_labeling \
  --edges_dir outputs/week1_graph \
  --train_cases data/splits/train_cases.txt \
  --val_cases data/splits/val_cases.txt \
  --test_cases data/splits/test_cases.txt \
  --output_dir outputs/week3_gnn/checkpoints/run01 \
  --epochs 200
"""

from __future__ import annotations

import os
import json
import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Tuple

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

from sklearn.metrics import accuracy_score, classification_report, f1_score
from torch_geometric.data import Data
from torch_geometric.loader import DataLoader
from torch_geometric.nn import GCNConv, SAGEConv, GATConv
from feature_factory import (
    DEFAULT_FEATURE_SCHEMA,
    RECOMMENDED_V1_FEATURE_SCHEMA,
    build_features_for_schema,
)


@dataclass
class AuxTargets:
    role: Dict[int, int] | None = None
    edge_family: Dict[int, int] | None = None


def read_case_list(txt_path: str) -> List[str]:
    with open(txt_path, "r", encoding="utf-8") as f:
        lines = [x.strip() for x in f.readlines()]
    return [x for x in lines if x]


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
        edges.append([di, si])  # 鏃犲悜鍥惧弻鍚戝寲

    if len(edges) == 0:
        return torch.zeros((2, 0), dtype=torch.long)

    edge_index = torch.tensor(edges, dtype=torch.long).t().contiguous()
    return edge_index


def load_node_aux(case_name: str, aux_nodes_dir: str | None) -> AuxTargets:
    if not aux_nodes_dir:
        return AuxTargets()
    path = Path(aux_nodes_dir) / "cases" / f"{case_name}_node_aux.csv"
    if not path.exists():
        return AuxTargets()
    df = pd.read_csv(path)
    role_map = {int(r["node_id"]): int(r["topology_role_id"]) for _, r in df.iterrows()}
    edge_family_map = {}
    if "edge_family_major_id" in df.columns:
        edge_family_map = {int(r["node_id"]): int(r["edge_family_major_id"]) for _, r in df.iterrows()}
    return AuxTargets(role=role_map, edge_family=edge_family_map)


def load_single_case(nodes_csv: str, edges_csv: str, feature_schema: list[str], aux_nodes_dir: str | None = None) -> Data:
    node_df = pd.read_csv(nodes_csv)
    edge_df = pd.read_csv(edges_csv)
    case_name = Path(nodes_csv).name.replace("_nodes_with_gt.csv", "")

    required_node_cols = {"node_id", "x", "y", "z"}
    miss = required_node_cols - set(node_df.columns)
    if miss:
        raise ValueError(f"{nodes_csv} 缂哄皯鍒? {miss}")

    # 可选列 semantic_label_id：由本数据集语义管线写入的整数监督（如由 VesNet markup 映射），非外源约定表。
    if "semantic_label_id" in node_df.columns:
        label_col = "semantic_label_id"
    elif "gt_label" in node_df.columns:
        label_col = "gt_label"
    else:
        raise ValueError(f"{nodes_csv} 缺少监督列：semantic_label_id / gt_label")

    node_df, x, _ = build_features_for_schema(node_df, edge_df, feature_schema)
    y = node_df[label_col].fillna(0).astype(int).values

    # 璁粌鏃跺拷鐣?gt_label=0
    trainable_mask = y != 0

    aux = load_node_aux(case_name, aux_nodes_dir)
    if aux.role is not None:
        role_y = np.asarray([int(aux.role.get(int(nid), 0)) for nid in node_df["node_id"].tolist()], dtype=np.int64)
    else:
        role_y = np.zeros(len(node_df), dtype=np.int64)
    if aux.edge_family is not None:
        edge_family_y = np.asarray([int(aux.edge_family.get(int(nid), 0)) for nid in node_df["node_id"].tolist()], dtype=np.int64)
    else:
        edge_family_y = np.zeros(len(node_df), dtype=np.int64)

    data = Data(
        x=torch.tensor(x, dtype=torch.float32),
        edge_index=build_edge_index(node_df, edge_df),
        y=torch.tensor(y, dtype=torch.long),
        trainable_mask=torch.tensor(trainable_mask, dtype=torch.bool),
        node_id=torch.tensor(node_df["node_id"].values.astype(int), dtype=torch.long),
    )
    data.role_y = torch.tensor(role_y, dtype=torch.long)
    data.role_trainable_mask = torch.tensor(role_y > 0, dtype=torch.bool)
    data.edge_family_y = torch.tensor(edge_family_y, dtype=torch.long)
    data.edge_family_trainable_mask = torch.tensor(edge_family_y > 0, dtype=torch.bool)
    data.case_name = case_name
    return data


def build_dataset(case_names: List[str], nodes_dir: str, edges_dir: str, feature_schema: list[str], aux_nodes_dir: str | None = None) -> List[Data]:
    dataset = []
    for case_name in case_names:
        nodes_csv = os.path.join(nodes_dir, f"{case_name}_nodes_with_gt.csv")
        edges_csv = os.path.join(edges_dir, f"{case_name}_edges.csv")
        if not os.path.exists(nodes_csv):
            raise FileNotFoundError(f"鎵句笉鍒?{nodes_csv}")
        if not os.path.exists(edges_csv):
            raise FileNotFoundError(f"鎵句笉鍒?{edges_csv}")
        dataset.append(load_single_case(nodes_csv, edges_csv, feature_schema, aux_nodes_dir=aux_nodes_dir))
    return dataset


class GCNNet(nn.Module):
    def __init__(
        self,
        in_channels: int,
        hidden_channels: int,
        num_classes: int,
        dropout: float = 0.2,
        num_layers: int = 3,
    ):
        super().__init__()
        if num_layers < 2:
            raise ValueError("num_layers must be >= 2")
        self.convs = nn.ModuleList()
        self.convs.append(GCNConv(in_channels, hidden_channels))
        for _ in range(num_layers - 1):
            self.convs.append(GCNConv(hidden_channels, hidden_channels))
        self.cls = nn.Linear(hidden_channels, num_classes)
        self.role_cls = None
        self.edge_family_cls = None
        self.dropout = dropout

    def forward(self, x, edge_index):
        for conv in self.convs:
            x = conv(x, edge_index)
            x = F.relu(x)
            x = F.dropout(x, p=self.dropout, training=self.training)
        logits = self.cls(x)
        role_logits = self.role_cls(x) if self.role_cls is not None else None
        edge_family_logits = self.edge_family_cls(x) if self.edge_family_cls is not None else None
        return logits, role_logits, edge_family_logits


class SAGENet(nn.Module):
    def __init__(
        self,
        in_channels: int,
        hidden_channels: int,
        num_classes: int,
        dropout: float = 0.2,
        num_layers: int = 3,
    ):
        super().__init__()
        if num_layers < 2:
            raise ValueError("num_layers must be >= 2")
        self.convs = nn.ModuleList()
        self.convs.append(SAGEConv(in_channels, hidden_channels))
        for _ in range(num_layers - 1):
            self.convs.append(SAGEConv(hidden_channels, hidden_channels))
        self.cls = nn.Linear(hidden_channels, num_classes)
        self.role_cls = None
        self.edge_family_cls = None
        self.dropout = dropout

    def forward(self, x, edge_index):
        for conv in self.convs:
            x = conv(x, edge_index)
            x = F.relu(x)
            x = F.dropout(x, p=self.dropout, training=self.training)

        logits = self.cls(x)
        role_logits = self.role_cls(x) if self.role_cls is not None else None
        edge_family_logits = self.edge_family_cls(x) if self.edge_family_cls is not None else None
        return logits, role_logits, edge_family_logits


class GATNet(nn.Module):
    def __init__(
        self,
        in_channels: int,
        hidden_channels: int,
        num_classes: int,
        dropout: float = 0.2,
        num_layers: int = 3,
        heads: int = 4,
    ):
        super().__init__()
        if num_layers < 2:
            raise ValueError("num_layers must be >= 2")
        self.convs = nn.ModuleList()
        self.convs.append(GATConv(in_channels, hidden_channels, heads=heads, concat=False, dropout=dropout))
        for _ in range(num_layers - 1):
            self.convs.append(GATConv(hidden_channels, hidden_channels, heads=heads, concat=False, dropout=dropout))
        self.cls = nn.Linear(hidden_channels, num_classes)
        self.role_cls = None
        self.edge_family_cls = None
        self.dropout = dropout

    def forward(self, x, edge_index):
        for conv in self.convs:
            x = conv(x, edge_index)
            x = F.elu(x)
            x = F.dropout(x, p=self.dropout, training=self.training)
        logits = self.cls(x)
        role_logits = self.role_cls(x) if self.role_cls is not None else None
        edge_family_logits = self.edge_family_cls(x) if self.edge_family_cls is not None else None
        return logits, role_logits, edge_family_logits


def collect_valid_labels(datasets: List[Data]) -> List[int]:
    labels = set()
    for data in datasets:
        arr = data.y[data.trainable_mask].cpu().numpy().tolist()
        labels.update(arr)
    labels = sorted(list(labels))
    return labels


def remap_labels(data: Data, label_to_index: Dict[int, int]) -> Data:
    out = data.clone()
    y_np = out.y.cpu().numpy()
    y_new = np.full_like(y_np, fill_value=-100)  # ignore_index
    for raw_label, cls_idx in label_to_index.items():
        y_new[y_np == raw_label] = cls_idx
    out.y = torch.tensor(y_new, dtype=torch.long)
    return out


def apply_reliability_sample_weights(
    datasets: List[Data],
    csv_path: str,
    power: float = 1.0,
) -> None:
    df = pd.read_csv(csv_path)
    if "sample_weight" not in df.columns:
        if "reliability_score" not in df.columns:
            raise ValueError(f"{csv_path} needs sample_weight or reliability_score column")
        score = df["reliability_score"].astype(float).clip(0.05, 1.0)
        df = df.copy()
        df["sample_weight"] = (score ** float(power)) / (score ** float(power)).mean()
    weight_map = {
        (str(r["case"]), int(r["node_id"])): float(r["sample_weight"])
        for _, r in df.iterrows()
    }
    for data in datasets:
        case = str(data.case_name)
        weights = torch.tensor(
            [weight_map.get((case, int(nid)), 1.0) for nid in data.node_id.cpu().numpy()],
            dtype=torch.float32,
        )
        data.sample_weight = weights


def compute_class_weights(datasets: List[Data], num_classes: int, power: float = 1.0) -> torch.Tensor:
    counts = np.zeros(num_classes, dtype=np.float32)
    for data in datasets:
        y = data.y.cpu().numpy()
        mask = y >= 0
        vals = y[mask]
        for v in vals:
            counts[v] += 1.0
    counts[counts == 0] = 1.0
    # tempered inverse-frequency: power=1.0 -> full inverse-freq (legacy),
    # power=0.5 -> sqrt (gentler), power=0.0 -> uniform.
    weights = (counts.sum() / counts) ** float(power)
    weights = weights / weights.mean()
    return torch.tensor(weights, dtype=torch.float32)


def collect_valid_role_labels(datasets: List[Data]) -> List[int]:
    labels = set()
    for data in datasets:
        if not hasattr(data, "role_y"):
            continue
        arr = data.role_y[data.role_trainable_mask].cpu().numpy().tolist()
        labels.update(arr)
    return sorted(list(labels))


def remap_role_labels(data: Data, role_to_index: Dict[int, int]) -> Data:
    out = data.clone()
    if not hasattr(out, "role_y"):
        return out
    y_np = out.role_y.cpu().numpy()
    y_new = np.full_like(y_np, fill_value=-100)
    for raw_label, cls_idx in role_to_index.items():
        y_new[y_np == raw_label] = cls_idx
    out.role_y = torch.tensor(y_new, dtype=torch.long)
    out.role_trainable_mask = torch.tensor(y_new >= 0, dtype=torch.bool)
    return out


def compute_role_weights(datasets: List[Data], num_classes: int) -> torch.Tensor:
    counts = np.zeros(num_classes, dtype=np.float32)
    for data in datasets:
        if not hasattr(data, "role_y"):
            continue
        y = data.role_y.cpu().numpy()
        mask = y >= 0
        vals = y[mask]
        for v in vals:
            counts[v] += 1.0
    counts[counts == 0] = 1.0
    weights = counts.sum() / counts
    weights = weights / weights.mean()
    return torch.tensor(weights, dtype=torch.float32)


def collect_valid_edge_family_labels(datasets: List[Data]) -> List[int]:
    labels = set()
    for data in datasets:
        if not hasattr(data, "edge_family_y"):
            continue
        arr = data.edge_family_y[data.edge_family_trainable_mask].cpu().numpy().tolist()
        labels.update(arr)
    return sorted(list(labels))


def remap_edge_family_labels(data: Data, family_to_index: Dict[int, int]) -> Data:
    out = data.clone()
    if not hasattr(out, "edge_family_y"):
        return out
    y_np = out.edge_family_y.cpu().numpy()
    y_new = np.full_like(y_np, fill_value=-100)
    for raw_label, cls_idx in family_to_index.items():
        y_new[y_np == raw_label] = cls_idx
    out.edge_family_y = torch.tensor(y_new, dtype=torch.long)
    out.edge_family_trainable_mask = torch.tensor(y_new >= 0, dtype=torch.bool)
    return out


def compute_edge_family_weights(datasets: List[Data], num_classes: int) -> torch.Tensor:
    counts = np.zeros(num_classes, dtype=np.float32)
    for data in datasets:
        if not hasattr(data, "edge_family_y"):
            continue
        y = data.edge_family_y.cpu().numpy()
        mask = y >= 0
        vals = y[mask]
        for v in vals:
            counts[v] += 1.0
    counts[counts == 0] = 1.0
    weights = counts.sum() / counts
    weights = weights / weights.mean()
    return torch.tensor(weights, dtype=torch.float32)


def train_one_epoch(
    model,
    loader,
    optimizer,
    criterion,
    device,
    role_criterion=None,
    aux_role_weight: float = 0.0,
    edge_family_criterion=None,
    aux_edge_family_weight: float = 0.0,
    class_weights: torch.Tensor | None = None,
    use_sample_weight: bool = False,
):
    model.train()
    total_loss = 0.0
    total_nodes = 0

    for batch in loader:
        batch = batch.to(device)
        optimizer.zero_grad()

        logits, role_logits, edge_family_logits = model(batch.x, batch.edge_index)
        valid_mask = batch.y >= 0
        if valid_mask.sum() == 0:
            continue

        if use_sample_weight and hasattr(batch, "sample_weight") and class_weights is not None:
            logits_v = logits[valid_mask]
            y_v = batch.y[valid_mask]
            w_v = batch.sample_weight[valid_mask]
            ce = F.cross_entropy(logits_v, y_v, weight=class_weights, reduction="none")
            loss = (ce * w_v).sum() / w_v.sum().clamp(min=1e-6)
        else:
            loss = criterion(logits[valid_mask], batch.y[valid_mask])
        if role_criterion is not None and role_logits is not None and hasattr(batch, "role_y"):
            role_mask = batch.role_y >= 0
            if role_mask.sum() > 0:
                role_loss = role_criterion(role_logits[role_mask], batch.role_y[role_mask])
                loss = loss + float(aux_role_weight) * role_loss
        if edge_family_criterion is not None and edge_family_logits is not None and hasattr(batch, "edge_family_y"):
            fam_mask = batch.edge_family_y >= 0
            if fam_mask.sum() > 0:
                fam_loss = edge_family_criterion(edge_family_logits[fam_mask], batch.edge_family_y[fam_mask])
                loss = loss + float(aux_edge_family_weight) * fam_loss
        loss.backward()
        optimizer.step()

        n = int(valid_mask.sum().item())
        total_loss += float(loss.item()) * n
        total_nodes += n

    return total_loss / max(total_nodes, 1)


def focal_loss(
    logits: torch.Tensor,
    targets: torch.Tensor,
    class_weights: torch.Tensor | None = None,
    gamma: float = 2.0,
) -> torch.Tensor:
    ce = F.cross_entropy(logits, targets, reduction="none", weight=class_weights)
    pt = torch.exp(-ce)
    loss = ((1.0 - pt) ** gamma) * ce
    return loss.mean()


@torch.no_grad()
def evaluate(model, loader, device):
    model.eval()

    ys_true = []
    ys_pred = []

    for batch in loader:
        batch = batch.to(device)
        logits, _, _ = model(batch.x, batch.edge_index)
        pred = logits.argmax(dim=1)

        valid_mask = batch.y >= 0
        if valid_mask.sum() == 0:
            continue

        ys_true.extend(batch.y[valid_mask].cpu().numpy().tolist())
        ys_pred.extend(pred[valid_mask].cpu().numpy().tolist())

    if len(ys_true) == 0:
        return {"acc": 0.0, "macro_f1": 0.0, "report": {}}

    acc = accuracy_score(ys_true, ys_pred)
    macro_f1 = f1_score(ys_true, ys_pred, average="macro", zero_division=0)
    report = classification_report(ys_true, ys_pred, output_dict=True, zero_division=0)
    return {"acc": float(acc), "macro_f1": float(macro_f1), "report": report}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--nodes_dir", type=str, required=True)
    parser.add_argument("--edges_dir", type=str, required=True)
    parser.add_argument("--train_cases", type=str, required=True)
    parser.add_argument("--val_cases", type=str, required=True)
    parser.add_argument("--test_cases", type=str, required=True)
    parser.add_argument("--output_dir", type=str, required=True)
    parser.add_argument("--aux_nodes_dir", type=str, default=None)
    parser.add_argument("--aux_role_weight", type=float, default=0.2)
    parser.add_argument("--aux_edge_family_weight", type=float, default=0.1)

    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--lr", type=float, default=1e-2)
    parser.add_argument("--weight_decay", type=float, default=1e-4)
    parser.add_argument("--hidden_channels", type=int, default=32)
    parser.add_argument("--dropout", type=float, default=0.2)
    parser.add_argument("--num_layers", type=int, default=3)
    parser.add_argument("--batch_size", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--model_type", type=str, default="gcn", choices=["gcn", "sage", "gat"])
    parser.add_argument("--selection_metric", type=str, default="macro_f1", choices=["acc", "macro_f1"])
    parser.add_argument("--loss_type", type=str, default="ce", choices=["ce", "focal"])
    parser.add_argument("--focal_gamma", type=float, default=2.0)
    parser.add_argument("--class_weight_power", type=float, default=1.0,
                        help="tempered inverse-freq exponent: 1.0=legacy full inv-freq, 0.5=sqrt(gentler), 0.0=uniform")
    parser.add_argument("--reliability_csv", type=str, default=None,
                        help="CSV with case,node_id,reliability_score or sample_weight for train down-weighting")
    parser.add_argument("--reliability_power", type=float, default=1.0,
                        help="exponent on reliability_score when building sample_weight from CSV")
    parser.add_argument(
        "--feature_schema",
        type=str,
        default="default_v1",
        help="default_v1 | recommended_v1 | comma-separated feature columns",
    )
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    os.makedirs(args.output_dir, exist_ok=True)

    train_cases = read_case_list(args.train_cases)
    val_cases = read_case_list(args.val_cases)
    test_cases = read_case_list(args.test_cases)

    if args.feature_schema == "default_v1":
        feature_schema = list(DEFAULT_FEATURE_SCHEMA)
        feature_version = "default_v1"
    elif args.feature_schema == "recommended_v1":
        feature_schema = list(RECOMMENDED_V1_FEATURE_SCHEMA)
        feature_version = "recommended_v1"
    else:
        feature_schema = [s.strip() for s in args.feature_schema.split(",") if s.strip()]
        feature_version = "custom"
        if not feature_schema:
            raise ValueError("Empty feature_schema.")

    train_dataset_raw = build_dataset(train_cases, args.nodes_dir, args.edges_dir, feature_schema, aux_nodes_dir=args.aux_nodes_dir)
    val_dataset_raw = build_dataset(val_cases, args.nodes_dir, args.edges_dir, feature_schema, aux_nodes_dir=args.aux_nodes_dir)
    test_dataset_raw = build_dataset(test_cases, args.nodes_dir, args.edges_dir, feature_schema, aux_nodes_dir=args.aux_nodes_dir)

    all_labels = collect_valid_labels(train_dataset_raw + val_dataset_raw + test_dataset_raw)
    if len(all_labels) == 0:
        raise ValueError(
            "No trainable labels found. Check semantic_label_id / gt_label: all unknown (0) or missing column."
        )

    label_to_index = {lab: i for i, lab in enumerate(all_labels)}
    index_to_label = {i: lab for lab, i in label_to_index.items()}
    role_to_index = {}
    index_to_role = {}
    edge_family_to_index = {}
    index_to_edge_family = {}
    role_aux_enabled = args.aux_nodes_dir is not None
    edge_family_aux_enabled = args.aux_nodes_dir is not None
    if role_aux_enabled:
        all_role_labels = collect_valid_role_labels(train_dataset_raw + val_dataset_raw + test_dataset_raw)
        if all_role_labels:
            role_to_index = {lab: i for i, lab in enumerate(all_role_labels)}
            index_to_role = {i: lab for lab, i in role_to_index.items()}
        else:
            role_aux_enabled = False
    if edge_family_aux_enabled:
        all_family_labels = collect_valid_edge_family_labels(train_dataset_raw + val_dataset_raw + test_dataset_raw)
        if all_family_labels:
            edge_family_to_index = {lab: i for i, lab in enumerate(all_family_labels)}
            index_to_edge_family = {i: lab for lab, i in edge_family_to_index.items()}
        else:
            edge_family_aux_enabled = False

    train_dataset = [remap_labels(d, label_to_index) for d in train_dataset_raw]
    val_dataset = [remap_labels(d, label_to_index) for d in val_dataset_raw]
    test_dataset = [remap_labels(d, label_to_index) for d in test_dataset_raw]
    if role_aux_enabled:
        train_dataset = [remap_role_labels(d, role_to_index) for d in train_dataset]
        val_dataset = [remap_role_labels(d, role_to_index) for d in val_dataset]
        test_dataset = [remap_role_labels(d, role_to_index) for d in test_dataset]
    if edge_family_aux_enabled:
        train_dataset = [remap_edge_family_labels(d, edge_family_to_index) for d in train_dataset]
        val_dataset = [remap_edge_family_labels(d, edge_family_to_index) for d in val_dataset]
        test_dataset = [remap_edge_family_labels(d, edge_family_to_index) for d in test_dataset]

    use_sample_weight = bool(args.reliability_csv)
    if args.reliability_csv:
        apply_reliability_sample_weights(
            train_dataset, args.reliability_csv, power=float(args.reliability_power)
        )

    train_loader = DataLoader(train_dataset, batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=args.batch_size, shuffle=False)
    test_loader = DataLoader(test_dataset, batch_size=args.batch_size, shuffle=False)

    in_channels = train_dataset[0].x.shape[1]
    num_classes = len(all_labels)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if args.model_type == "sage":
        model = SAGENet(
            in_channels=in_channels,
            hidden_channels=args.hidden_channels,
            num_classes=num_classes,
            dropout=args.dropout,
            num_layers=args.num_layers,
        ).to(device)
    elif args.model_type == "gat":
        model = GATNet(
            in_channels=in_channels,
            hidden_channels=args.hidden_channels,
            num_classes=num_classes,
            dropout=args.dropout,
            num_layers=args.num_layers,
        ).to(device)
    else:
        model = GCNNet(
            in_channels=in_channels,
            hidden_channels=args.hidden_channels,
            num_classes=num_classes,
            dropout=args.dropout,
            num_layers=args.num_layers,
        ).to(device)
    if role_aux_enabled:
        model.role_cls = nn.Linear(args.hidden_channels, len(role_to_index)).to(device)
    if edge_family_aux_enabled:
        model.edge_family_cls = nn.Linear(args.hidden_channels, len(edge_family_to_index)).to(device)

    class_weights = compute_class_weights(train_dataset, num_classes, power=float(args.class_weight_power)).to(device)
    role_weights = compute_role_weights(train_dataset, len(role_to_index)).to(device) if role_aux_enabled else None
    edge_family_weights = compute_edge_family_weights(train_dataset, len(edge_family_to_index)).to(device) if edge_family_aux_enabled else None
    if args.loss_type == "focal":
        def criterion(logits, labels):
            return focal_loss(logits, labels, class_weights=class_weights, gamma=float(args.focal_gamma))
    else:
        ce_criterion = nn.CrossEntropyLoss(weight=class_weights, ignore_index=-100)

        def criterion(logits, labels):
            return ce_criterion(logits, labels)
    role_criterion = None
    if role_aux_enabled:
        role_criterion = nn.CrossEntropyLoss(weight=role_weights, ignore_index=-100)
    edge_family_criterion = None
    if edge_family_aux_enabled:
        edge_family_criterion = nn.CrossEntropyLoss(weight=edge_family_weights, ignore_index=-100)

    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)

    best_val_score = -1.0
    best_ckpt_path = os.path.join(args.output_dir, "gnn_model_best.pt")
    history = []

    for epoch in range(1, args.epochs + 1):
        train_loss = train_one_epoch(
            model,
            train_loader,
            optimizer,
            criterion,
            device,
            role_criterion=role_criterion,
            aux_role_weight=float(args.aux_role_weight),
            edge_family_criterion=edge_family_criterion,
            aux_edge_family_weight=float(args.aux_edge_family_weight),
            class_weights=class_weights if use_sample_weight else None,
            use_sample_weight=use_sample_weight,
        )
        val_metrics = evaluate(model, val_loader, device)
        test_metrics = evaluate(model, test_loader, device)

        row = {
            "epoch": epoch,
            "train_loss": train_loss,
            "val_acc": val_metrics["acc"],
            "val_macro_f1": val_metrics["macro_f1"],
            "test_acc": test_metrics["acc"],
            "test_macro_f1": test_metrics["macro_f1"],
        }
        history.append(row)

        print(
            f"Epoch {epoch:03d} | "
            f"Loss {train_loss:.4f} | "
            f"Val Acc {val_metrics['acc']:.4f} | "
            f"Val Macro-F1 {val_metrics['macro_f1']:.4f} | "
            f"Test Acc {test_metrics['acc']:.4f} | "
            f"Test Macro-F1 {test_metrics['macro_f1']:.4f}"
        )

        score = val_metrics["macro_f1"] if args.selection_metric == "macro_f1" else val_metrics["acc"]
        if score > best_val_score:
            best_val_score = score
            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "in_channels": in_channels,
                    "hidden_channels": args.hidden_channels,
                    "num_layers": args.num_layers,
                    "num_classes": num_classes,
                    "label_to_index": label_to_index,
                    "index_to_label": index_to_label,
                    "feature_dim": in_channels,
                    "model_type": args.model_type,
                    "feature_schema": feature_schema,
                    "feature_version": feature_version,
                },
                best_ckpt_path,
            )

    history_path = os.path.join(args.output_dir, "train_history.json")
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

    # 鏈€缁堝姞杞?best 妯″瀷鍐嶈瘎浼颁竴娆?
    ckpt = torch.load(best_ckpt_path, map_location=device)
    model.load_state_dict(ckpt["model_state_dict"])

    final_val = evaluate(model, val_loader, device)
    final_test = evaluate(model, test_loader, device)

    summary = {
        "best_val_score": best_val_score,
        "selection_metric": args.selection_metric,
        "final_val_acc": final_val["acc"],
        "final_val_macro_f1": final_val["macro_f1"],
        "final_test_acc": final_test["acc"],
        "final_test_macro_f1": final_test["macro_f1"],
        "label_to_index": {str(k): int(v) for k, v in label_to_index.items()},
        "index_to_label": {str(k): int(v) for k, v in index_to_label.items()},
        "model_type": args.model_type,
        "num_layers": args.num_layers,
        "feature_schema": feature_schema,
        "loss_type": args.loss_type,
        "focal_gamma": float(args.focal_gamma),
        "class_weight_power": float(args.class_weight_power),
        "reliability_csv": args.reliability_csv,
        "reliability_power": float(args.reliability_power),
        "reliability_weighted_training": bool(args.reliability_csv),
        "aux_nodes_dir": args.aux_nodes_dir,
        "aux_role_weight": float(args.aux_role_weight),
        "aux_edge_family_weight": float(args.aux_edge_family_weight),
        "role_aux_enabled": bool(role_aux_enabled),
        "role_to_index": {str(k): int(v) for k, v in role_to_index.items()},
        "index_to_role": {str(k): int(v) for k, v in index_to_role.items()},
        "edge_family_aux_enabled": bool(edge_family_aux_enabled),
        "edge_family_to_index": {str(k): int(v) for k, v in edge_family_to_index.items()},
        "index_to_edge_family": {str(k): int(v) for k, v in index_to_edge_family.items()},
        "num_train_cases": len(train_cases),
        "num_val_cases": len(val_cases),
        "num_test_cases": len(test_cases),
    }
    with open(os.path.join(args.output_dir, "train_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    with open(os.path.join(args.output_dir, "test_report.json"), "w", encoding="utf-8") as f:
        json.dump(final_test["report"], f, ensure_ascii=False, indent=2)

    print("Training finished.")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
