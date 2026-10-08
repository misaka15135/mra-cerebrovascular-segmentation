#!/usr/bin/env python3
"""Reusable gated branch probability pooling + side rule for single-case E2E inference.

Leakage-free: uses only node logits/top-k candidates and graph geometry.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

SIDE_RE = re.compile(r"^([LR])([A-Za-z].*)$")
EPS = 1e-6


def load_id_to_name(class_table: Path) -> dict[int, str]:
    obj = json.loads(class_table.read_text(encoding="utf-8"))
    fwd = obj.get("label_to_fudan_class_id") or obj.get("fudan_class_id_to_label")
    out: dict[int, str] = {}
    for k, v in fwd.items():
        if isinstance(v, int) or (isinstance(v, str) and str(v).isdigit()):
            out[int(v)] = str(k)
        else:
            out[int(k)] = str(v)
    return out


def split_side_base(name: str) -> tuple[str, str]:
    if not isinstance(name, str):
        return "", ""
    m = SIDE_RE.match(name)
    return (m.group(1), m.group(2)) if m else ("", name)


def _infer_x_series(node_df: pd.DataFrame) -> tuple[pd.Series, str]:
    if "x_mm" in node_df.columns:
        return node_df["x_mm"].astype(float), "x_mm"
    return node_df["x"].astype(float), "x"


def build_neighbours(edge_df: pd.DataFrame) -> dict[int, list[int]]:
    neigh: dict[int, list[int]] = {}
    for _, r in edge_df.iterrows():
        s, d = int(r["src_id"]), int(r["dst_id"])
        neigh.setdefault(s, []).append(d)
        neigh.setdefault(d, []).append(s)
    return neigh


def decode_gated_pooling_side(
    node_df: pd.DataFrame,
    edge_df: pd.DataFrame,
    id_to_name: dict[int, str],
    *,
    topk: int = 5,
    alpha: float = 0.5,
    iters: int = 2,
    gate_margin: float = 0.5,
    side_min_abs_x_mm: float = 1.0,
) -> tuple[np.ndarray, dict]:
    """Return final label_id per node (same order as node_df) and decode stats."""
    n = len(node_df)
    node_ids = node_df["node_id"].astype(int).to_numpy()
    id_to_row = {int(nid): i for i, nid in enumerate(node_ids)}

    # candidate sets keyed by node_id
    cand_set: dict[int, list[tuple[int, float]]] = {}
    prob_map: dict[int, dict[int, float]] = {}
    conf: dict[int, float] = {}
    baseline = np.zeros(n, dtype=np.int32)
    margins = np.zeros(n, dtype=np.float32)

    for i, r in node_df.iterrows():
        nid = int(r["node_id"])
        cands = []
        for k in range(1, topk + 1):
            lid_col, prob_col = f"top{k}_label_id", f"top{k}_prob"
            if lid_col in r.index and prob_col in r.index and not pd.isna(r[lid_col]):
                cands.append((int(r[lid_col]), float(r[prob_col])))
        if not cands:
            cands = [(int(r["top1_label_id"]), float(r.get("top1_prob", r.get("model_score", 0.5))))]
        cand_set[nid] = cands
        prob_map[nid] = {c: p for c, p in cands}
        conf[nid] = float(cands[0][1])
        baseline[id_to_row[nid]] = int(cands[0][0])
        margins[id_to_row[nid]] = float(r.get("margin_top1_top2", r.get("model_margin", 1.0)))

    neigh = build_neighbours(edge_df)

    # iterative prob pooling
    cur_prob = {nid: dict(pm) for nid, pm in prob_map.items()}
    for _ in range(iters):
        nxt: dict[int, dict[int, float]] = {}
        for nid, pm in cur_prob.items():
            pooled = {c: alpha * p for c, p in pm.items()}
            wsum = alpha
            for nb in neigh.get(nid, []):
                npm = cur_prob.get(nb)
                if not npm:
                    continue
                w = (1.0 - alpha) * conf.get(nb, 0.5)
                wsum += w
                for c, p in npm.items():
                    pooled[c] = pooled.get(c, 0.0) + w * p
            nxt[nid] = {c: v / max(wsum, EPS) for c, v in pooled.items()}
        cur_prob = nxt

    pool_labels = np.zeros(n, dtype=np.int32)
    for i, nid in enumerate(node_ids):
        own = [c for c, _ in cand_set[int(nid)]]
        scores = {c: cur_prob[int(nid)].get(c, 0.0) for c in own}
        pool_labels[i] = max(scores.items(), key=lambda kv: kv[1])[0] if scores else baseline[i]

    # side rule
    x_series, xcol = _infer_x_series(node_df)
    midline = float(np.median(x_series.to_numpy()))
    side_labels = pool_labels.copy()
    for i, (_, r) in enumerate(node_df.iterrows()):
        nid = int(r["node_id"])
        lab = int(pool_labels[i])
        name = id_to_name.get(lab, "")
        s, b = split_side_base(name)
        x = float(r[xcol])
        if s in ("L", "R") and abs(x - midline) >= side_min_abs_x_mm:
            geom = "L" if x >= midline else "R"
            if geom != s:
                for c, _p in cand_set[nid]:
                    cs, cb = split_side_base(id_to_name.get(c, ""))
                    if cb == b and cs == geom:
                        side_labels[i] = c
                        break

    # gated: only rewrite low-margin nodes
    final = baseline.copy()
    changed = 0
    for i in range(n):
        if margins[i] < gate_margin:
            final[i] = side_labels[i]
            if final[i] != baseline[i]:
                changed += 1

    stats = {
        "decode_mode": "gated_pooling_side",
        "topk": topk,
        "alpha": alpha,
        "iters": iters,
        "gate_margin": gate_margin,
        "side_min_abs_x_mm": side_min_abs_x_mm,
        "n_nodes": n,
        "n_changed_from_baseline": changed,
        "x_col_used": xcol,
        "midline_x": midline,
    }
    return final, stats
