#!/usr/bin/env python3
"""Branch-level structured decoding over node-level GNN candidates.

Hypothesis (from oracle diagnosis): the true label is in top-5 for ~95.6% of
node errors, so the bottleneck is *picking* the right candidate, not generating
it. This script pools confidence over the branch graph (graph neighbours) so
that connected vessel nodes agree, while RESTRICTING the final pick to each
node's own top-k candidates (never invents a label outside candidates).

Variants compared (all leakage-free, no GT used for decoding):
  - baseline           : model top-1
  - neighbor_majority  : majority of neighbours' top-1, restricted to own top-k
  - prob_pooling       : confidence-weighted neighbour prob pooling (1-2 iters)
  - prob_pooling+side  : + geometric left/right rule on same-base candidates

Metrics: accuracy, macro-F1, branch consistency (edge label-agreement rate),
left/right error rate, changed / wrong->right / right->wrong.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path.cwd()
DEFAULT_PRED = ROOT / "artifacts/gnn_centerline_native_20260514/evaluation_sage_ce/node_predictions_test.csv"
DEFAULT_EDGES_DIR = ROOT / "data/fudan/fudan_nnunet_staging/graph_native"
DEFAULT_NODES_DIR = ROOT / "data/fudan/fudan_nnunet_staging/nodes_with_gt_centerline_native"
DEFAULT_CLASS_TABLE = ROOT / "data/fudan/lists/fudan_class_id_table.json"
DEFAULT_OUT = ROOT / "artifacts/gnn_centerline_native_20260514/branch_decode"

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


def candidates_of(row: pd.Series, topk: int) -> list[tuple[int, float]]:
    out = []
    for r in range(1, topk + 1):
        col = f"top{r}_label_id"
        if col in row.index and not pd.isna(row[col]):
            out.append((int(row[col]), float(row[f"top{r}_prob"])))
    return out


def branch_consistency(node_label: dict[int, int], edges: list[tuple[int, int]]) -> float:
    if not edges:
        return float("nan")
    agree = sum(1 for s, d in edges if node_label.get(s) is not None
                and node_label.get(s) == node_label.get(d))
    return agree / len(edges)


def lr_error_rate(df: pd.DataFrame, pred_col: str, id_to_name: dict[int, str]) -> float:
    """same-vessel opposite-side error rate among L/R nodes."""
    n = 0
    err = 0
    for _, r in df.iterrows():
        tn = id_to_name.get(int(r["true_label_id"]), "")
        pn = id_to_name.get(int(r[pred_col]), "")
        ts, tb = split_side_base(tn)
        ps, pb = split_side_base(pn)
        if ts in ("L", "R"):
            n += 1
            if tb == pb and ps in ("L", "R") and ps != ts:
                err += 1
    return err / max(n, 1)


def evaluate(df: pd.DataFrame, pred_col: str, id_to_name: dict, edges_by_case: dict) -> dict:
    y_true = df["true_label_id"].astype(int).to_numpy()
    y_pred = df[pred_col].astype(int).to_numpy()
    # branch consistency over all cases
    cons = []
    for case, g in df.groupby("case"):
        nl = dict(zip(g["node_id"].astype(int), g[pred_col].astype(int)))
        c = branch_consistency(nl, edges_by_case.get(case, []))
        if not np.isnan(c):
            cons.append(c)
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        "branch_consistency": round(float(np.mean(cons)), 4) if cons else None,
        "lr_error_rate": round(lr_error_rate(df, pred_col, id_to_name), 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictions", type=Path, default=DEFAULT_PRED)
    ap.add_argument("--edges_dir", type=Path, default=DEFAULT_EDGES_DIR)
    ap.add_argument("--nodes_dir", type=Path, default=DEFAULT_NODES_DIR)
    ap.add_argument("--class_table", type=Path, default=DEFAULT_CLASS_TABLE)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--topk", type=int, default=5)
    ap.add_argument("--alpha", type=float, default=0.5, help="self weight in prob pooling")
    ap.add_argument("--iters", type=int, default=2)
    ap.add_argument("--side_min_abs_x_mm", type=float, default=1.0)
    ap.add_argument("--gate_margin", type=float, default=0.5,
                    help="only rewrite nodes whose top1-top2 margin is below this")
    args = ap.parse_args()

    df = pd.read_csv(args.predictions)
    id_to_name = load_id_to_name(args.class_table)

    # neighbours per case
    edges_by_case: dict[str, list[tuple[int, int]]] = {}
    neigh: dict[tuple[str, int], list[int]] = {}
    for case in df["case"].unique():
        ep = args.edges_dir / f"{case}_edges.csv"
        edges = []
        if ep.exists():
            e = pd.read_csv(ep)
            for _, r in e.iterrows():
                s, d = int(r["src_id"]), int(r["dst_id"])
                edges.append((s, d))
                neigh.setdefault((case, s), []).append(d)
                neigh.setdefault((case, d), []).append(s)
        edges_by_case[case] = edges

    # node confidence (top1 prob) and candidate probs, keyed by (case,node)
    conf: dict[tuple[str, int], float] = {}
    prob_map: dict[tuple[str, int], dict[int, float]] = {}
    cand_set: dict[tuple[str, int], list[tuple[int, float]]] = {}
    for _, r in df.iterrows():
        key = (r["case"], int(r["node_id"]))
        cands = candidates_of(r, args.topk)
        cand_set[key] = cands
        prob_map[key] = {c: p for c, p in cands}
        conf[key] = float(r["top1_prob"])

    df = df.copy()
    df["baseline_pred"] = df["top1_label_id"].astype(int)

    # ---- variant: neighbor majority (restricted to own candidates) ----
    maj_pred = []
    for _, r in df.iterrows():
        key = (r["case"], int(r["node_id"]))
        own = [c for c, _ in cand_set[key]]
        votes = {}
        for nb in neigh.get(key, []):
            nbkey = (r["case"], nb)
            lab = prob_map.get(nbkey)
            if not lab:
                continue
            top1 = max(lab.items(), key=lambda kv: kv[1])[0]
            votes[top1] = votes.get(top1, 0.0) + conf.get(nbkey, 0.5)
        best = int(r["top1_label_id"])
        cand_votes = {c: votes.get(c, 0.0) for c in own}
        if cand_votes and max(cand_votes.values()) > conf[key]:
            best = max(cand_votes.items(), key=lambda kv: kv[1])[0]
        maj_pred.append(best)
    df["neighbor_majority_pred"] = maj_pred

    # ---- variant: confidence-weighted prob pooling (iterative) ----
    cur_prob = {k: dict(v) for k, v in prob_map.items()}
    for _ in range(args.iters):
        nxt = {}
        for key, pm in cur_prob.items():
            case, _node = key
            pooled = {c: args.alpha * p for c, p in pm.items()}
            wsum = args.alpha
            for nb in neigh.get(key, []):
                nbkey = (case, nb)
                npm = cur_prob.get(nbkey)
                if not npm:
                    continue
                w = (1.0 - args.alpha) * conf.get(nbkey, 0.5)
                wsum += w
                for c, p in npm.items():
                    pooled[c] = pooled.get(c, 0.0) + w * p
            nxt[key] = {c: v / max(wsum, EPS) for c, v in pooled.items()}
        cur_prob = nxt

    pool_pred = []
    for _, r in df.iterrows():
        key = (r["case"], int(r["node_id"]))
        own = [c for c, _ in cand_set[key]]
        pooled = cur_prob[key]
        scores = {c: pooled.get(c, 0.0) for c in own}  # restrict to own candidates
        pool_pred.append(max(scores.items(), key=lambda kv: kv[1])[0] if scores else int(r["top1_label_id"]))
    df["prob_pooling_pred"] = pool_pred

    # ---- variant: prob pooling + side rule ----
    # case midline from node x
    node_x = {}
    for case in df["case"].unique():
        np_ = args.nodes_dir / f"{case}_nodes_with_gt.csv"
        if np_.exists():
            nd = pd.read_csv(np_, usecols=lambda c: c in {"node_id", "x", "x_mm"})
            xcol = "x_mm" if "x_mm" in nd.columns else "x"
            for _, r in nd.iterrows():
                node_x[(case, int(r["node_id"]))] = float(r[xcol])
    midline = {case: np.median([v for (c, _n), v in node_x.items() if c == case] or [0.0])
               for case in df["case"].unique()}

    side_pred = []
    for _, r in df.iterrows():
        key = (r["case"], int(r["node_id"]))
        lab = int(r["prob_pooling_pred"])
        name = id_to_name.get(lab, "")
        s, b = split_side_base(name)
        x = node_x.get(key)
        if s in ("L", "R") and x is not None:
            mid = midline[r["case"]]
            if abs(x - mid) >= args.side_min_abs_x_mm:
                geom = "L" if x >= mid else "R"   # native: L_x > R_x
                if geom != s:
                    # look for same-base opposite-side candidate in own top-k
                    for c, _p in cand_set[key]:
                        cs, cb = split_side_base(id_to_name.get(c, ""))
                        if cb == b and cs == geom:
                            lab = c
                            break
        side_pred.append(lab)
    df["prob_pooling_side_pred"] = side_pred

    # ---- variant: gated (apply pooling+side only on low-confidence nodes) ----
    # Uses oracle insight: low-margin nodes concentrate errors; keep confident ones.
    gated = []
    for _, r in df.iterrows():
        if float(r["margin_top1_top2"]) < args.gate_margin:
            gated.append(int(r["prob_pooling_side_pred"]))
        else:
            gated.append(int(r["baseline_pred"]))
    df["gated_pooling_side_pred"] = gated

    # ---- evaluate all ----
    variants = {
        "baseline": "baseline_pred",
        "neighbor_majority": "neighbor_majority_pred",
        "prob_pooling": "prob_pooling_pred",
        "prob_pooling_side": "prob_pooling_side_pred",
        "gated_pooling_side": "gated_pooling_side_pred",
    }
    base = df["baseline_pred"].astype(int).to_numpy()
    true = df["true_label_id"].astype(int).to_numpy()
    results = {}
    for name, col in variants.items():
        m = evaluate(df, col, id_to_name, edges_by_case)
        pred = df[col].astype(int).to_numpy()
        changed = int((pred != base).sum())
        w2r = int(((base != true) & (pred == true) & (pred != base)).sum())
        r2w = int(((base == true) & (pred != true) & (pred != base)).sum())
        m.update({"changed": changed, "wrong_to_right": w2r, "right_to_wrong": r2w})
        results[name] = m

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "branch_decode_compare.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    df.to_csv(args.out / "node_predictions_branch_decoded.csv", index=False)

    # pretty table
    cols = ["accuracy", "macro_f1", "weighted_f1", "branch_consistency", "lr_error_rate",
            "changed", "wrong_to_right", "right_to_wrong"]
    print(f"{'variant':<22}" + "".join(f"{c:>16}" for c in cols))
    for name in variants:
        row = results[name]
        print(f"{name:<22}" + "".join(f"{str(row.get(c)):>16}" for c in cols))
    print(f"\n[written] {args.out}/branch_decode_compare.json")
    print(f"[written] {args.out}/node_predictions_branch_decoded.csv")


if __name__ == "__main__":
    main()
