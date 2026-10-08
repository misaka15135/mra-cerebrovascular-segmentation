#!/usr/bin/env python3
"""Evaluate baseline vs gated_pooling+side on val/test for a trained GNN run."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from torch_geometric.loader import DataLoader

ROOT = Path(__file__).resolve().parents[2]
GNN_DIR = Path(__file__).resolve().parent
import sys
for p in (str(ROOT), str(GNN_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from gated_decode_lib import load_id_to_name, split_side_base
from train_gnn import GATNet, GCNNet, SAGENet, build_dataset, read_case_list, remap_labels

SIDE_RE = re.compile(r"^([LR])([A-Za-z].*)$")
EPS = 1e-6

DEFAULT_NODES = Path("data/fudan/fudan_nnunet_staging/nodes_with_gt_centerline_native")
DEFAULT_EDGES = Path("data/fudan/fudan_nnunet_staging/graph_native")
DEFAULT_SPLITS = Path("data/splits/fudan_centerline_62_10_10")
DEFAULT_CLASS_TABLE = Path("data/fudan/lists/fudan_class_id_table.json")


def _load_model(run_dir: Path):
    summary = json.loads((run_dir / "train_summary.json").read_text(encoding="utf-8"))
    ckpt = torch.load(run_dir / "gnn_model_best.pt", map_location="cpu")
    model_type = summary["model_type"]
    kwargs = dict(
        in_channels=ckpt["in_channels"],
        hidden_channels=ckpt["hidden_channels"],
        num_classes=ckpt["num_classes"],
        dropout=0.0,
        num_layers=ckpt.get("num_layers", 3),
    )
    if model_type == "sage":
        model = SAGENet(**kwargs)
    elif model_type == "gat":
        model = GATNet(**kwargs)
    else:
        model = GCNNet(**kwargs)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()
    label_to_index = {int(k): int(v) for k, v in summary["label_to_index"].items()}
    index_to_label = {int(k): int(v) for k, v in summary["index_to_label"].items()}
    return model, summary["feature_schema"], label_to_index, index_to_label, summary


@torch.no_grad()
def collect_logit_arrays(
    run_dir: Path,
    split: str,
    nodes_dir: Path,
    edges_dir: Path,
    splits_dir: Path,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, pd.DataFrame, dict[int, int]]:
    """Return logits (N,C), y_idx (N,), y_label_id (N,), meta df, index_to_label."""
    model, feature_schema, label_to_index, index_to_label, _ = _load_model(run_dir)
    cases = read_case_list(str(splits_dir / f"{split}_cases.txt"))
    raw_ds = build_dataset(cases, str(nodes_dir), str(edges_dir), feature_schema)
    ds = [remap_labels(d, label_to_index) for d in raw_ds]
    loader = DataLoader(ds, batch_size=1, shuffle=False)
    logits_list, y_list, label_id_list = [], [], []
    meta_rows = []
    for case, batch in zip(cases, loader):
        logits = model(batch.x, batch.edge_index)
        if isinstance(logits, (tuple, list)):
            logits = logits[0]
        log_np = logits.cpu().numpy()
        valid = (batch.y >= 0).cpu().numpy()
        y_idx = batch.y.cpu().numpy()
        node_ids = batch.node_id.cpu().numpy() if hasattr(batch, "node_id") else np.arange(len(y_idx))
        for i in np.where(valid)[0]:
            logits_list.append(log_np[i])
            yi = int(y_idx[i])
            y_list.append(yi)
            label_id_list.append(int(index_to_label[yi]))
            meta_rows.append({"case": case, "node_id": int(node_ids[i])})
    return (
        np.stack(logits_list, axis=0),
        np.array(y_list, dtype=np.int64),
        np.array(label_id_list, dtype=np.int64),
        pd.DataFrame(meta_rows),
        index_to_label,
    )


def logits_to_pred_df(
    logits: np.ndarray,
    y_label_id: np.ndarray,
    meta: pd.DataFrame,
    index_to_label: dict[int, int],
    temperature: float = 1.0,
    topk: int = 5,
) -> pd.DataFrame:
    from calibration_lib import softmax_probs

    label_to_index = {v: k for k, v in index_to_label.items()}
    probs = softmax_probs(logits, temperature)
    k = min(topk, probs.shape[1])
    top = np.argsort(-probs, axis=1)[:, :k]
    rows = []
    for i in range(len(meta)):
        pred_idx = int(top[i, 0])
        margin = float(probs[i, top[i, 0]] - probs[i, top[i, 1]]) if k >= 2 else float(probs[i, top[i, 0]])
        row = {
            "case": meta.iloc[i]["case"],
            "node_id": int(meta.iloc[i]["node_id"]),
            "true_label_id": int(y_label_id[i]),
            "top1_label_id": int(index_to_label[pred_idx]),
            "top1_prob": float(probs[i, top[i, 0]]),
            "margin_top1_top2": margin,
        }
        for r in range(k):
            idx = int(top[i, r])
            row[f"top{r + 1}_label_id"] = int(index_to_label[idx])
            row[f"top{r + 1}_prob"] = float(probs[i, idx])
        rows.append(row)
    return pd.DataFrame(rows)


def lr_error_rate(true: np.ndarray, pred: np.ndarray, id_to_name: dict[int, str]) -> float:
    n = err = 0
    for t, p in zip(true, pred):
        tn, pn = id_to_name.get(int(t), ""), id_to_name.get(int(p), "")
        ts, tb = split_side_base(tn)
        ps, pb = split_side_base(pn)
        if ts in ("L", "R"):
            n += 1
            if tb == pb and ps in ("L", "R") and ps != ts:
                err += 1
    return round(err / max(n, 1), 4)


@torch.no_grad()
def collect_pred_df(
    run_dir: Path,
    split: str,
    nodes_dir: Path,
    edges_dir: Path,
    splits_dir: Path,
) -> pd.DataFrame:
    model, feature_schema, label_to_index, index_to_label, _ = _load_model(run_dir)
    cases = read_case_list(str(splits_dir / f"{split}_cases.txt"))
    raw_ds = build_dataset(cases, str(nodes_dir), str(edges_dir), feature_schema)
    ds = [remap_labels(d, label_to_index) for d in raw_ds]
    loader = DataLoader(ds, batch_size=1, shuffle=False)
    rows = []
    for case, batch in zip(cases, loader):
        logits = model(batch.x, batch.edge_index)
        if isinstance(logits, (tuple, list)):
            logits = logits[0]
        probs = torch.softmax(logits, dim=1).cpu().numpy()
        pred = probs.argmax(axis=1)
        valid = (batch.y >= 0).cpu().numpy()
        y_idx = batch.y.cpu().numpy()
        node_ids = batch.node_id.cpu().numpy() if hasattr(batch, "node_id") else np.arange(len(y_idx))
        top = np.argsort(-probs, axis=1)[:, : min(5, probs.shape[1])]
        for i in np.where(valid)[0]:
            true_idx, pred_idx = int(y_idx[i]), int(pred[i])
            row = {
                "case": case,
                "node_id": int(node_ids[i]),
                "true_label_id": int(index_to_label[true_idx]),
                "top1_label_id": int(index_to_label[pred_idx]),
                "margin_top1_top2": float(probs[i, top[i, 0]] - probs[i, top[i, 1]]) if probs.shape[1] > 1 else 1.0,
                "top1_prob": float(probs[i, top[i, 0]]),
            }
            for rank in range(top.shape[1]):
                idx = int(top[i, rank])
                row[f"top{rank + 1}_label_id"] = int(index_to_label[idx])
                row[f"top{rank + 1}_prob"] = float(probs[i, idx])
            rows.append(row)
    return pd.DataFrame(rows)


def decode_gated_on_pred_df(
    df: pd.DataFrame,
    edges_dir: Path,
    nodes_dir: Path,
    id_to_name: dict[int, str],
    *,
    topk: int = 5,
    alpha: float = 0.5,
    iters: int = 2,
    gate_margin: float = 0.5,
    side_min_abs_x_mm: float = 1.0,
) -> np.ndarray:
    """Batch gated_pooling+side (same logic as branch_level_decode)."""
    neigh: dict[tuple[str, int], list[int]] = {}
    for case in df["case"].unique():
        ep = edges_dir / f"{case}_edges.csv"
        if not ep.exists():
            continue
        e = pd.read_csv(ep)
        for _, r in e.iterrows():
            s, d = int(r["src_id"]), int(r["dst_id"])
            neigh.setdefault((case, s), []).append(d)
            neigh.setdefault((case, d), []).append(s)

    cand_set: dict[tuple[str, int], list[tuple[int, float]]] = {}
    prob_map: dict[tuple[str, int], dict[int, float]] = {}
    conf: dict[tuple[str, int], float] = {}
    baseline: list[int] = []
    margins: list[float] = []
    keys: list[tuple[str, int]] = []

    for _, r in df.iterrows():
        key = (r["case"], int(r["node_id"]))
        keys.append(key)
        cands = []
        for k in range(1, topk + 1):
            col, pcol = f"top{k}_label_id", f"top{k}_prob"
            if col in r.index and not pd.isna(r[col]):
                cands.append((int(r[col]), float(r[pcol])))
        if not cands:
            cands = [(int(r["top1_label_id"]), float(r.get("top1_prob", 0.5)))]
        cand_set[key] = cands
        prob_map[key] = {c: p for c, p in cands}
        conf[key] = float(cands[0][1])
        baseline.append(int(cands[0][0]))
        margins.append(float(r["margin_top1_top2"]))

    cur_prob = {k: dict(v) for k, v in prob_map.items()}
    for _ in range(iters):
        nxt = {}
        for key, pm in cur_prob.items():
            case, _n = key
            pooled = {c: alpha * p for c, p in pm.items()}
            wsum = alpha
            for nb in neigh.get(key, []):
                nbkey = (case, nb)
                npm = cur_prob.get(nbkey)
                if not npm:
                    continue
                w = (1.0 - alpha) * conf.get(nbkey, 0.5)
                wsum += w
                for c, p in npm.items():
                    pooled[c] = pooled.get(c, 0.0) + w * p
            nxt[key] = {c: v / max(wsum, EPS) for c, v in pooled.items()}
        cur_prob = nxt

    pool_labels: list[int] = []
    for key in keys:
        own = [c for c, _ in cand_set[key]]
        scores = {c: cur_prob[key].get(c, 0.0) for c in own}
        pool_labels.append(max(scores.items(), key=lambda kv: kv[1])[0] if scores else baseline[len(pool_labels)])

    node_x: dict[tuple[str, int], float] = {}
    for case in df["case"].unique():
        np_ = nodes_dir / f"{case}_nodes_with_gt.csv"
        if np_.exists():
            nd = pd.read_csv(np_, usecols=lambda c: c in {"node_id", "x", "x_mm"})
            xcol = "x_mm" if "x_mm" in nd.columns else "x"
            for _, r in nd.iterrows():
                node_x[(case, int(r["node_id"]))] = float(r[xcol])
    midline = {
        case: float(np.median([v for (c, _n), v in node_x.items() if c == case] or [0.0]))
        for case in df["case"].unique()
    }

    side_labels = pool_labels.copy()
    for i, key in enumerate(keys):
        lab = pool_labels[i]
        name = id_to_name.get(lab, "")
        s, b = split_side_base(name)
        x = node_x.get(key)
        if s in ("L", "R") and x is not None and abs(x - midline[key[0]]) >= side_min_abs_x_mm:
            geom = "L" if x >= midline[key[0]] else "R"
            if geom != s:
                for c, _p in cand_set[key]:
                    cs, cb = split_side_base(id_to_name.get(c, ""))
                    if cb == b and cs == geom:
                        side_labels[i] = c
                        break

    final = list(baseline)
    for i, m in enumerate(margins):
        if m < gate_margin:
            final[i] = side_labels[i]
    return np.array(final, dtype=np.int32)


def metrics_from_pred(true: np.ndarray, pred: np.ndarray) -> dict:
    return {
        "accuracy": round(float(accuracy_score(true, pred)), 4),
        "macro_f1": round(float(f1_score(true, pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(true, pred, average="weighted", zero_division=0)), 4),
        "balanced_acc": round(float(balanced_accuracy_score(true, pred)), 4),
    }


def eval_run_pipeline(
    run_dir: Path,
    split: str,
    nodes_dir: Path = DEFAULT_NODES,
    edges_dir: Path = DEFAULT_EDGES,
    splits_dir: Path = DEFAULT_SPLITS,
    class_table: Path = DEFAULT_CLASS_TABLE,
) -> dict:
    df = collect_pred_df(run_dir, split, nodes_dir, edges_dir, splits_dir)
    id_to_name = load_id_to_name(class_table)
    true = df["true_label_id"].astype(int).to_numpy()
    base = df["top1_label_id"].astype(int).to_numpy()
    gated = decode_gated_on_pred_df(df, edges_dir, nodes_dir, id_to_name)
    return {
        "split": split,
        "n_nodes": int(len(df)),
        "baseline": metrics_from_pred(true, base),
        "gated_pooling_side": metrics_from_pred(true, gated),
        "gated_gain_acc": round(float((gated == true).mean() - (base == true).mean()), 4),
        "gated_gain_macro_f1": round(
            metrics_from_pred(true, gated)["macro_f1"] - metrics_from_pred(true, base)["macro_f1"], 4
        ),
    }
