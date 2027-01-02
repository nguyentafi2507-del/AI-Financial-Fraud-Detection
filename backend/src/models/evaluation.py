"""Imbalanced classification evaluation utilities and validation threshold selection."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)


@dataclass(frozen=True)
class ClassificationMetrics:
    """Comprehensive imbalanced-data metrics for a detector at a fixed threshold."""

    threshold: float
    precision: float
    recall: float
    f1: float
    pr_auc: float
    roc_auc: float | None
    positive_count: int
    total_count: int
    prevalence: float
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    alert_rate: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_scores(
    y_true: np.ndarray,
    scores: np.ndarray,
    threshold: float,
) -> ClassificationMetrics:
    """Evaluate continuous detector scores against binary ground truth at `threshold`."""
    y = np.asarray(y_true, dtype=int).ravel()
    s = np.asarray(scores, dtype=np.float64).ravel()

    if len(y) != len(s):
        raise ValueError(f"Length mismatch: y_true ({len(y)}) != scores ({len(s)}).")
    if len(y) == 0:
        raise ValueError("Cannot evaluate empty arrays.")
    if not np.all(np.isfinite(s)):
        raise ValueError("Scores contain NaN or Inf values.")

    preds = (s >= float(threshold)).astype(int)
    pos_count = int(np.sum(y == 1))
    total = int(len(y))
    prevalence = float(pos_count / total)
    alert_rate = float(np.mean(preds == 1))

    tn, fp, fn, tp = confusion_matrix(y, preds, labels=[0, 1]).ravel()
    prec = float(precision_score(y, preds, zero_division=0))
    rec = float(recall_score(y, preds, zero_division=0))
    f1 = float(f1_score(y, preds, zero_division=0))

    if 0 < pos_count < total:
        pr_auc = float(average_precision_score(y, s))
        roc_auc: float | None = float(roc_auc_score(y, s))
    else:
        pr_auc = 0.0
        roc_auc = None

    return ClassificationMetrics(
        threshold=float(threshold),
        precision=prec,
        recall=rec,
        f1=f1,
        pr_auc=pr_auc,
        roc_auc=roc_auc,
        positive_count=pos_count,
        total_count=total,
        prevalence=prevalence,
        true_positives=int(tp),
        false_positives=int(fp),
        true_negatives=int(tn),
        false_negatives=int(fn),
        alert_rate=alert_rate,
    )


def select_threshold_on_validation(
    y_true: np.ndarray,
    scores: np.ndarray,
    min_precision: float | None = None,
) -> tuple[float, ClassificationMetrics]:
    """Select decision threshold strictly on validation set maximizing F1 (with optional precision floor)."""
    y = np.asarray(y_true, dtype=int).ravel()
    s = np.asarray(scores, dtype=np.float64).ravel()

    if np.sum(y == 1) == 0 or np.sum(y == 0) == 0:
        default_thr = float(np.percentile(s, 95))
        return default_thr, evaluate_scores(y, s, default_thr)

    precisions, recalls, thresholds = precision_recall_curve(y, s)
    if len(thresholds) == 0:
        default_thr = float(np.median(s))
        return default_thr, evaluate_scores(y, s, default_thr)

    # Align arrays with thresholds (precision_recall_curve returns len(thresholds) + 1)
    p = precisions[:-1]
    r = recalls[:-1]
    denom = np.where((p + r) > 0, p + r, 1.0)
    f1s = np.where((p + r) > 0, 2.0 * p * r / denom, 0.0)

    valid_mask = np.ones_like(f1s, dtype=bool)
    if min_precision is not None:
        floor_mask = p >= float(min_precision)
        if np.any(floor_mask):
            valid_mask = floor_mask

    masked_f1 = np.where(valid_mask, f1s, -1.0)
    best_idx = int(np.argmax(masked_f1))
    best_thr = float(thresholds[best_idx])
    return best_thr, evaluate_scores(y, s, best_thr)


def compare_detectors(
    y_true: np.ndarray,
    detector_outputs: dict[str, tuple[np.ndarray, float]],
) -> pd.DataFrame:
    """Compare multiple detectors on the exact same test split and protocol."""
    rows: list[dict[str, Any]] = []
    for name, (scores, threshold) in detector_outputs.items():
        metrics = evaluate_scores(y_true, scores, threshold)
        row = {"detector": name, **metrics.to_dict()}
        rows.append(row)
    return pd.DataFrame(rows)


def compute_business_metrics(
    y_true: np.ndarray,
    scores: np.ndarray,
    amounts: np.ndarray,
    threshold: float,
    top_k_values: tuple[int, ...] = (50, 100, 500),
) -> dict[str, Any]:
    """Compute operational banking metrics: Fraud Amount Recall and Precision@Top-K."""
    y = np.asarray(y_true, dtype=int).ravel()
    s = np.asarray(scores, dtype=np.float64).ravel()
    amt = np.asarray(amounts, dtype=np.float64).ravel()
    preds = (s >= float(threshold)).astype(int)

    fraud_mask = y == 1
    caught_mask = fraud_mask & (preds == 1)
    total_fraud_amount = float(np.sum(amt[fraud_mask])) if np.any(fraud_mask) else 0.0
    caught_fraud_amount = float(np.sum(amt[caught_mask])) if np.any(caught_mask) else 0.0
    amount_recall = (
        float(caught_fraud_amount / total_fraud_amount) if total_fraud_amount > 0.0 else 0.0
    )

    order = np.argsort(s)[::-1]
    y_sorted = y[order]
    precision_at_k: dict[str, float] = {}
    for k in top_k_values:
        eff_k = min(int(k), len(y_sorted))
        if eff_k > 0:
            precision_at_k[f"top_{k}"] = round(float(np.mean(y_sorted[:eff_k] == 1)), 4)

    return {
        "total_fraud_amount": round(total_fraud_amount, 2),
        "caught_fraud_amount": round(caught_fraud_amount, 2),
        "fraud_amount_recall": round(amount_recall, 4),
        "precision_at_k": precision_at_k,
    }
