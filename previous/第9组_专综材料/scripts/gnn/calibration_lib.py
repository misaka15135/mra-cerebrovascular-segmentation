#!/usr/bin/env python3
"""Calibration metrics and temperature scaling for GNN node classifiers."""
from __future__ import annotations

import numpy as np
import torch
import torch.nn.functional as F


def softmax_probs(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    t = max(float(temperature), 1e-6)
    z = torch.tensor(logits, dtype=torch.float32) / t
    return F.softmax(z, dim=1).cpu().numpy()


def nll_score(logits: np.ndarray, y_idx: np.ndarray, temperature: float = 1.0) -> float:
    probs = softmax_probs(logits, temperature)
    n = len(y_idx)
    p_true = probs[np.arange(n), y_idx.astype(int)]
    return float(-np.log(np.clip(p_true, 1e-12, 1.0)).mean())


def brier_score(logits: np.ndarray, y_idx: np.ndarray, temperature: float = 1.0) -> float:
    probs = softmax_probs(logits, temperature)
    n, c = probs.shape
    y_oh = np.zeros((n, c), dtype=np.float32)
    y_oh[np.arange(n), y_idx.astype(int)] = 1.0
    return float(np.mean(np.sum((probs - y_oh) ** 2, axis=1)))


def ece_score(logits: np.ndarray, y_idx: np.ndarray, temperature: float = 1.0, n_bins: int = 15) -> float:
    probs = softmax_probs(logits, temperature)
    conf = probs.max(axis=1)
    pred = probs.argmax(axis=1)
    correct = (pred == y_idx.astype(int)).astype(np.float32)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (conf > lo) & (conf <= hi) if i > 0 else (conf >= lo) & (conf <= hi)
        if not mask.any():
            continue
        ece += mask.mean() * abs(correct[mask].mean() - conf[mask].mean())
    return float(ece)


def fit_temperature(
    logits: np.ndarray,
    y_idx: np.ndarray,
    *,
    t_min: float = 0.05,
    t_max: float = 10.0,
    n_grid: int = 200,
) -> tuple[float, float]:
    """Grid-search temperature minimizing validation NLL. Returns (T, val_nll)."""
    grid = np.linspace(t_min, t_max, n_grid)
    best_t, best_nll = 1.0, float("inf")
    for t in grid:
        nll = nll_score(logits, y_idx, t)
        if nll < best_nll:
            best_nll, best_t = nll, float(t)
    return best_t, best_nll


def fit_temperature_lbfgs(logits: np.ndarray, y_idx: np.ndarray) -> tuple[float, float]:
    """Refine temperature with LBFGS after grid init."""
    t0, _ = fit_temperature(logits, y_idx)
    log_t = torch.tensor([np.log(t0)], dtype=torch.float32, requires_grad=True)
    x = torch.tensor(logits, dtype=torch.float32)
    y = torch.tensor(y_idx.astype(int), dtype=torch.long)

    opt = torch.optim.LBFGS([log_t], lr=0.1, max_iter=50)

    def closure():
        opt.zero_grad()
        t = torch.exp(log_t).clamp(min=1e-3, max=50.0)
        loss = F.cross_entropy(x / t, y)
        loss.backward()
        return loss

    opt.step(closure)
    t = float(torch.exp(log_t).clamp(min=1e-3, max=50.0).item())
    return t, nll_score(logits, y_idx, t)


def calibration_report(logits: np.ndarray, y_idx: np.ndarray, temperature: float = 1.0) -> dict:
    probs = softmax_probs(logits, temperature)
    pred = probs.argmax(axis=1)
    acc = float((pred == y_idx.astype(int)).mean())
    conf = probs.max(axis=1)
    margin = np.sort(probs, axis=1)[:, -1] - np.sort(probs, axis=1)[:, -2] if probs.shape[1] > 1 else conf
    return {
        "temperature": round(float(temperature), 4),
        "nll": round(nll_score(logits, y_idx, temperature), 4),
        "brier": round(brier_score(logits, y_idx, temperature), 4),
        "ece": round(ece_score(logits, y_idx, temperature), 4),
        "top1_acc": round(acc, 4),
        "mean_confidence": round(float(conf.mean()), 4),
        "mean_margin": round(float(margin.mean()), 4),
        "margin_error_corr": round(float(np.corrcoef(margin, (pred != y_idx.astype(int)).astype(float))[0, 1])
                                  if len(margin) > 1 else 0.0, 4),
    }
