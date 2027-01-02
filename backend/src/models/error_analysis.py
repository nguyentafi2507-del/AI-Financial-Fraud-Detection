"""Evaluation plotting and structured FP/FN error analysis utilities.

Generates publication-ready figures (`reports/figures/`) and structured
False Positive / False Negative breakdowns for imbalanced fraud detection:
- Precision-Recall and ROC curves comparing all detectors on the same test split.
- 2x2 Confusion Matrix grid for all 4 detectors.
- GRU Autoencoder raw reconstruction error distribution (Normal vs Fraud).
- Error analysis breakdown by transaction type, amount tier, cold-start status,
  and Hybrid risk score separation.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)

from src.models.evaluation import compute_business_metrics


DETECTOR_LABELS: dict[str, str] = {
    "xgboost_only": "XGBoost (Supervised)",
    "gru_autoencoder_only": "GRU Autoencoder",
    "rules_only": "Rule Engine",
    "hybrid_risk_engine": "Hybrid Risk Engine",
}

DETECTOR_COLORS: dict[str, str] = {
    "xgboost_only": "#2563EB",
    "gru_autoencoder_only": "#7C3AED",
    "rules_only": "#D97706",
    "hybrid_risk_engine": "#059669",
}

AMOUNT_BINS = [-0.01, 10_000.0, 100_000.0, 500_000.0, 1_000_000.0, float("inf")]
AMOUNT_LABELS = ["<10k", "10k-100k", "100k-500k", "500k-1M", ">=1M"]


@dataclass(frozen=True)
class ErrorAnalysisSummary:
    """Structured FP/FN and slice breakdown for a detector on a test split."""

    detector_name: str
    threshold: float
    total_count: int
    positive_count: int
    tp_count: int
    fp_count: int
    fn_count: int
    tn_count: int
    cold_start_rate_overall: float
    cold_start_rate_fp: float
    cold_start_rate_fn: float
    by_transaction_type: list[dict[str, Any]]
    by_amount_bucket: list[dict[str, Any]]
    by_history_bucket: list[dict[str, Any]]
    top_false_positives: list[dict[str, Any]]
    top_false_negatives: list[dict[str, Any]]
    business_metrics: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _apply_clean_style() -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "#FAFAFA",
            "axes.edgecolor": "#CBD5E1",
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.alpha": 0.7,
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
        }
    )


def build_error_analysis_frame(
    test_df: pd.DataFrame,
    y_true: np.ndarray,
    history_counts: np.ndarray,
    xgb_scores: np.ndarray,
    gru_scores: np.ndarray,
    gru_raw_errors: np.ndarray,
    rule_scores: np.ndarray,
    hybrid_scores: np.ndarray,
    hybrid_threshold: float,
) -> pd.DataFrame:
    """Assemble row-level evaluation DataFrame for slicing FP/FN/TP/TN."""
    y = np.asarray(y_true, dtype=int).ravel()
    preds = (np.asarray(hybrid_scores, dtype=np.float64) >= float(hybrid_threshold)).astype(int)

    outcomes = np.where(
        (y == 1) & (preds == 1),
        "TP",
        np.where(
            (y == 0) & (preds == 1),
            "FP",
            np.where((y == 1) & (preds == 0), "FN", "TN"),
        ),
    )

    hist = np.asarray(history_counts, dtype=int).ravel()
    history_bucket = np.where(
        hist == 0,
        "0 (Cold-start)",
        np.where(hist < 5, "1-4 (Low)", ">=5 (Warm)"),
    )

    amounts = test_df["amount"].to_numpy(dtype=np.float64)
    amount_bucket = pd.cut(
        amounts,
        bins=AMOUNT_BINS,
        labels=AMOUNT_LABELS,
        right=False,
    ).astype(str)

    frame = pd.DataFrame(
        {
            "step": test_df["step"].to_numpy(dtype=int),
            "account_id": test_df["account_id"].astype(str).to_numpy(),
            "recipient_id": test_df["recipient_id"].astype(str).to_numpy(),
            "transaction_type": test_df["transaction_type"].astype(str).to_numpy(),
            "amount": amounts,
            "amount_bucket": amount_bucket,
            "history_count": hist,
            "history_bucket": history_bucket,
            "is_fraud": y,
            "predicted_high_risk": preds,
            "outcome": outcomes,
            "xgb_score": np.asarray(xgb_scores, dtype=np.float64),
            "gru_score": np.asarray(gru_scores, dtype=np.float64),
            "gru_raw_error": np.asarray(gru_raw_errors, dtype=np.float64),
            "rule_score": np.asarray(rule_scores, dtype=np.float64),
            "hybrid_score": np.asarray(hybrid_scores, dtype=np.float64),
        }
    )
    return frame


def _slice_outcome_table(df: pd.DataFrame, group_col: str, order: list[str] | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    groups = order if order is not None else sorted(df[group_col].dropna().unique().tolist())
    for val in groups:
        sub = df[df[group_col] == val]
        if len(sub) == 0:
            continue
        tp = int((sub["outcome"] == "TP").sum())
        fp = int((sub["outcome"] == "FP").sum())
        fn = int((sub["outcome"] == "FN").sum())
        tn = int((sub["outcome"] == "TN").sum())
        pos = tp + fn
        alerts = tp + fp
        precision = float(tp / alerts) if alerts > 0 else 0.0
        recall = float(tp / pos) if pos > 0 else 0.0
        rows.append(
            {
                group_col: str(val),
                "total": int(len(sub)),
                "fraud_count": pos,
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "precision": round(precision, 4),
                "recall": round(recall, 4),
                "alert_rate": round(float(alerts / len(sub)), 4),
                "mean_hybrid_score": round(float(sub["hybrid_score"].mean()), 4),
            }
        )
    return rows


def compute_error_analysis_summary(
    analysis_df: pd.DataFrame,
    detector_name: str = "hybrid_risk_engine",
    threshold: float = 0.5,
    top_k: int = 10,
) -> ErrorAnalysisSummary:
    """Compute structured FP/FN slices and top error exemplars."""
    total = int(len(analysis_df))
    tp_df = analysis_df[analysis_df["outcome"] == "TP"]
    fp_df = analysis_df[analysis_df["outcome"] == "FP"]
    fn_df = analysis_df[analysis_df["outcome"] == "FN"]
    tn_df = analysis_df[analysis_df["outcome"] == "TN"]

    cold_overall = float((analysis_df["history_count"] == 0).mean()) if total > 0 else 0.0
    cold_fp = float((fp_df["history_count"] == 0).mean()) if len(fp_df) > 0 else 0.0
    cold_fn = float((fn_df["history_count"] == 0).mean()) if len(fn_df) > 0 else 0.0

    cols = [
        "step",
        "account_id",
        "recipient_id",
        "transaction_type",
        "amount",
        "history_count",
        "xgb_score",
        "gru_score",
        "rule_score",
        "hybrid_score",
    ]
    top_fp = (
        fp_df.sort_values("hybrid_score", ascending=False)
        .head(top_k)[cols]
        .to_dict(orient="records")
    )
    top_fn = (
        fn_df.sort_values("hybrid_score", ascending=True)
        .head(top_k)[cols]
        .to_dict(orient="records")
    )
    biz_metrics = compute_business_metrics(
        y_true=analysis_df["is_fraud"].to_numpy(dtype=int),
        scores=analysis_df["hybrid_score"].to_numpy(dtype=np.float64),
        amounts=analysis_df["amount"].to_numpy(dtype=np.float64),
        threshold=float(threshold),
    )

    return ErrorAnalysisSummary(
        detector_name=detector_name,
        threshold=float(threshold),
        total_count=total,
        positive_count=int(len(tp_df) + len(fn_df)),
        tp_count=int(len(tp_df)),
        fp_count=int(len(fp_df)),
        fn_count=int(len(fn_df)),
        tn_count=int(len(tn_df)),
        cold_start_rate_overall=round(cold_overall, 4),
        cold_start_rate_fp=round(cold_fp, 4),
        cold_start_rate_fn=round(cold_fn, 4),
        by_transaction_type=_slice_outcome_table(analysis_df, "transaction_type"),
        by_amount_bucket=_slice_outcome_table(analysis_df, "amount_bucket", order=AMOUNT_LABELS),
        by_history_bucket=_slice_outcome_table(
            analysis_df,
            "history_bucket",
            order=["0 (Cold-start)", "1-4 (Low)", ">=5 (Warm)"],
        ),
        top_false_positives=top_fp,
        top_false_negatives=top_fn,
        business_metrics=biz_metrics,
    )


def plot_pr_roc_curves(
    y_true: np.ndarray,
    detector_outputs: dict[str, tuple[np.ndarray, float]],
    output_path: Path,
    dataset_label: str = "paysim",
) -> Path:
    """Plot side-by-side Precision-Recall and ROC curves for all detectors."""
    _apply_clean_style()
    y = np.asarray(y_true, dtype=int).ravel()
    prevalence = float(np.mean(y == 1)) if len(y) > 0 else 0.0
    has_both_classes = (np.sum(y == 1) > 0) and (np.sum(y == 0) > 0)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), dpi=160)

    # Panel 1: Precision-Recall Curve
    ax_pr = axes[0]
    for name, (scores, thr) in detector_outputs.items():
        s = np.asarray(scores, dtype=np.float64).ravel()
        label = DETECTOR_LABELS.get(name, name)
        color = DETECTOR_COLORS.get(name, "#334155")
        if has_both_classes:
            prec, rec, _ = precision_recall_curve(y, s)
            ap = average_precision_score(y, s)
            ax_pr.plot(rec, prec, lw=2.2, color=color, label=f"{label} (PR-AUC={ap:.4f})")
            # Mark operating point
            preds = (s >= float(thr)).astype(int)
            tp = int(np.sum((y == 1) & (preds == 1)))
            fp = int(np.sum((y == 0) & (preds == 1)))
            fn = int(np.sum((y == 1) & (preds == 0)))
            op_p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            op_r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            ax_pr.scatter([op_r], [op_p], color=color, s=48, zorder=5, edgecolors="white", linewidth=1.0)
    ax_pr.axhline(
        prevalence,
        color="#94A3B8",
        linestyle=":",
        lw=1.5,
        label=f"No-skill baseline (prevalence={prevalence:.4f})",
    )
    ax_pr.set_title("Precision-Recall Curve (Holdout Test)")
    ax_pr.set_xlabel("Recall")
    ax_pr.set_ylabel("Precision")
    ax_pr.set_xlim(-0.02, 1.02)
    ax_pr.set_ylim(-0.02, 1.05)
    ax_pr.legend(loc="upper right", fontsize=8.5, frameon=True)

    # Panel 2: ROC Curve
    ax_roc = axes[1]
    for name, (scores, _thr) in detector_outputs.items():
        s = np.asarray(scores, dtype=np.float64).ravel()
        label = DETECTOR_LABELS.get(name, name)
        color = DETECTOR_COLORS.get(name, "#334155")
        if has_both_classes:
            fpr, tpr, _ = roc_curve(y, s)
            auc = roc_auc_score(y, s)
            ax_roc.plot(fpr, tpr, lw=2.2, color=color, label=f"{label} (ROC-AUC={auc:.4f})")
    ax_roc.plot([0, 1], [0, 1], color="#94A3B8", linestyle=":", lw=1.5, label="Random (AUC=0.5000)")
    ax_roc.set_title("ROC Curve (Holdout Test)")
    ax_roc.set_xlabel("False Positive Rate")
    ax_roc.set_ylabel("True Positive Rate (Recall)")
    ax_roc.set_xlim(-0.02, 1.02)
    ax_roc.set_ylim(-0.02, 1.05)
    ax_roc.legend(loc="lower right", fontsize=8.5, frameon=True)

    fig.suptitle(
        f"Detector Comparison Curves — {dataset_label} (n={len(y):,}, fraud={int(np.sum(y == 1)):,})",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_confusion_matrices(
    y_true: np.ndarray,
    detector_outputs: dict[str, tuple[np.ndarray, float]],
    output_path: Path,
    dataset_label: str = "paysim",
) -> Path:
    """Plot 2x2 grid of confusion matrices for all detectors at their validation thresholds."""
    _apply_clean_style()
    y = np.asarray(y_true, dtype=int).ravel()
    items = list(detector_outputs.items())
    ncols = 2
    nrows = max(1, (len(items) + 1) // 2)

    fig, axes = plt.subplots(nrows, ncols, figsize=(11.5, 4.8 * nrows), dpi=160)
    axes_flat = np.atleast_1d(axes).ravel()

    for idx, (name, (scores, thr)) in enumerate(items):
        ax = axes_flat[idx]
        s = np.asarray(scores, dtype=np.float64).ravel()
        preds = (s >= float(thr)).astype(int)
        cm = confusion_matrix(y, preds, labels=[0, 1])
        tn, fp, fn, tp = cm.ravel()

        # Log-scaled color intensity so TN doesn't wash out TP/FP/FN on imbalanced data
        log_cm = np.log1p(cm.astype(np.float64))
        annot = np.array(
            [
                [f"TN\n{tn:,}", f"FP\n{fp:,}"],
                [f"FN\n{fn:,}", f"TP\n{tp:,}"],
            ]
        )
        sns.heatmap(
            log_cm,
            annot=annot,
            fmt="",
            cmap="Blues",
            cbar=False,
            ax=ax,
            linewidths=1.2,
            linecolor="white",
            annot_kws={"fontsize": 11, "fontweight": "bold"},
        )
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        title = DETECTOR_LABELS.get(name, name)
        ax.set_title(f"{title}\nthr={thr:.4f} | P={prec:.3f} | R={rec:.3f}")
        ax.set_xticklabels(["Pred: Normal (0)", "Pred: Alert (1)"])
        ax.set_yticklabels(["Actual: Normal (0)", "Actual: Fraud (1)"], rotation=0)

    for extra_idx in range(len(items), len(axes_flat)):
        axes_flat[extra_idx].axis("off")

    fig.suptitle(
        f"Confusion Matrices on Holdout Test Split — {dataset_label}",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_gru_reconstruction_error(
    y_true: np.ndarray,
    raw_errors: np.ndarray,
    raw_threshold: float,
    output_path: Path,
    val_normal_p95: float | None = None,
    dataset_label: str = "paysim",
) -> Path:
    """Plot log10 GRU reconstruction error distribution for Normal vs Fraud transactions."""
    _apply_clean_style()
    y = np.asarray(y_true, dtype=int).ravel()
    errs = np.maximum(np.asarray(raw_errors, dtype=np.float64).ravel(), 1e-9)
    log_errs = np.log10(errs)

    normal_log = log_errs[y == 0]
    fraud_log = log_errs[y == 1]

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), dpi=160)

    # Panel 1: Histogram / density on log10 scale
    ax1 = axes[0]
    bins = np.linspace(float(np.min(log_errs)), float(np.max(log_errs)) + 0.1, 45)
    if len(normal_log) > 0:
        ax1.hist(
            normal_log,
            bins=bins,
            density=True,
            alpha=0.55,
            color="#3B82F6",
            label=f"Normal (n={len(normal_log):,})",
        )
    if len(fraud_log) > 0:
        ax1.hist(
            fraud_log,
            bins=bins,
            density=True,
            alpha=0.65,
            color="#EF4444",
            label=f"Fraud (n={len(fraud_log):,})",
        )
    thr_log = np.log10(max(float(raw_threshold), 1e-9))
    ax1.axvline(
        thr_log,
        color="#111827",
        linestyle="--",
        lw=2.0,
        label=f"Val threshold ({raw_threshold:.6f})",
    )
    if val_normal_p95 is not None and val_normal_p95 > 0:
        p95_log = np.log10(max(float(val_normal_p95), 1e-9))
        ax1.axvline(
            p95_log,
            color="#D97706",
            linestyle=":",
            lw=1.8,
            label=f"Val normal p95 ({val_normal_p95:.6f})",
        )
    ax1.set_title("GRU Reconstruction Error Density (log10)")
    ax1.set_xlabel("log10(raw_reconstruction_error)")
    ax1.set_ylabel("Density")
    ax1.legend(loc="upper right", fontsize=8.5, frameon=True)

    # Panel 2: Box/strip comparison
    ax2 = axes[1]
    plot_df = pd.DataFrame(
        {
            "Class": np.where(y == 1, "Fraud (1)", "Normal (0)"),
            "log10_error": log_errs,
        }
    )
    sns.boxplot(
        data=plot_df,
        x="Class",
        y="log10_error",
        hue="Class",
        palette={"Normal (0)": "#93C5FD", "Fraud (1)": "#FCA5A5"},
        legend=False,
        width=0.45,
        showfliers=False,
        ax=ax2,
    )
    if len(fraud_log) > 0:
        sns.stripplot(
            data=plot_df[plot_df["Class"] == "Fraud (1)"],
            x="Class",
            y="log10_error",
            color="#B91C1C",
            size=5,
            alpha=0.85,
            jitter=0.15,
            ax=ax2,
        )
    ax2.axhline(thr_log, color="#111827", linestyle="--", lw=1.8, label="Val threshold")
    ax2.set_title("Normal vs Fraud Reconstruction Error Spread")
    ax2.set_xlabel("")
    ax2.set_ylabel("log10(raw_reconstruction_error)")
    ax2.legend(loc="upper left", fontsize=8.5, frameon=True)

    fig.suptitle(
        f"GRU Autoencoder Reconstruction Error Analysis — {dataset_label}",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path


def plot_error_analysis_breakdown(
    analysis_df: pd.DataFrame,
    hybrid_threshold: float,
    output_path: Path,
    dataset_label: str = "paysim",
) -> Path:
    """Plot 3-panel Error Analysis: FP/FN by type, by amount tier, and Hybrid score by outcome."""
    _apply_clean_style()
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8), dpi=160)

    # Panel 1: FP vs FN vs TP by transaction type
    ax1 = axes[0]
    err_df = analysis_df[analysis_df["outcome"].isin(["TP", "FP", "FN"])]
    type_counts = (
        err_df.groupby(["transaction_type", "outcome"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=["TP", "FP", "FN"], fill_value=0)
    )
    if len(type_counts) > 0:
        type_counts.plot(
            kind="bar",
            ax=ax1,
            color={"TP": "#10B981", "FP": "#F59E0B", "FN": "#EF4444"},
            width=0.72,
        )
    ax1.set_title("TP / FP / FN by Transaction Type")
    ax1.set_xlabel("Transaction Type")
    ax1.set_ylabel("Count")
    ax1.tick_params(axis="x", rotation=25)
    ax1.legend(title="Outcome", fontsize=8.5)

    # Panel 2: FP vs FN vs TP by amount bucket
    ax2 = axes[1]
    amt_counts = (
        err_df.groupby(["amount_bucket", "outcome"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=AMOUNT_LABELS, columns=["TP", "FP", "FN"], fill_value=0)
    )
    amt_counts.plot(
        kind="bar",
        ax=ax2,
        color={"TP": "#10B981", "FP": "#F59E0B", "FN": "#EF4444"},
        width=0.72,
    )
    ax2.set_title("TP / FP / FN by Amount Tier")
    ax2.set_xlabel("Amount Bucket")
    ax2.set_ylabel("Count")
    ax2.tick_params(axis="x", rotation=20)
    ax2.legend(title="Outcome", fontsize=8.5)

    # Panel 3: Hybrid score distribution across outcomes
    ax3 = axes[2]
    outcome_order = [o for o in ["TN", "FN", "FP", "TP"] if (analysis_df["outcome"] == o).any()]
    palette = {"TN": "#94A3B8", "FN": "#EF4444", "FP": "#F59E0B", "TP": "#10B981"}
    if outcome_order:
        sns.boxplot(
            data=analysis_df,
            x="outcome",
            y="hybrid_score",
            hue="outcome",
            order=outcome_order,
            palette=palette,
            legend=False,
            width=0.5,
            showfliers=False,
            ax=ax3,
        )
    ax3.axhline(
        float(hybrid_threshold),
        color="#111827",
        linestyle="--",
        lw=1.8,
        label=f"HIGH_RISK thr ({hybrid_threshold:.4f})",
    )
    ax3.set_title("Hybrid Risk Score by Outcome")
    ax3.set_xlabel("Outcome")
    ax3.set_ylabel("Hybrid Risk Score")
    ax3.set_ylim(-0.02, 1.05)
    ax3.legend(loc="upper left", fontsize=8.5, frameon=True)

    fig.suptitle(
        f"Hybrid Risk Engine Error Analysis — {dataset_label}",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path


def format_error_analysis_markdown(
    dataset_label: str,
    summary: ErrorAnalysisSummary,
    comparison_df: pd.DataFrame,
    figure_paths: dict[str, Path],
    report_dir: Path,
) -> str:
    """Render a detailed Vietnamese+English Error Analysis report embedding all figures."""

    def _rel(p: Path) -> str:
        try:
            return p.relative_to(report_dir).as_posix()
        except ValueError:
            return p.as_posix()

    lines: list[str] = [
        "# Error Analysis & Visual Evaluation Report",
        "",
        f"> **Generated UTC:** {datetime.now(timezone.utc).isoformat()}  ",
        f"> **Dataset Label:** `{dataset_label}`  ",
        f"> **Primary Detector Analyzed:** `{summary.detector_name}` (threshold = `{summary.threshold:.4f}`)",
        "",
        "## 1. Tổng quan kết quả Holdout Test",
        "",
        f"- **Tổng số giao dịch test:** `{summary.total_count:,}` | **Số ca Fraud thật:** `{summary.positive_count:,}` "
        f"(`{(summary.positive_count / max(summary.total_count, 1)) * 100:.4f}%`)",
        f"- **Hybrid Outcomes:** `TP = {summary.tp_count}` | `FP = {summary.fp_count}` | "
        f"`FN = {summary.fn_count}` | `TN = {summary.tn_count:,}`",
        f"- **Tỷ lệ Cold-Start (`history_count == 0`):** Toàn tập test = `{summary.cold_start_rate_overall * 100:.2f}%` | "
        f"Trong nhóm FP = `{summary.cold_start_rate_fp * 100:.2f}%` | Trong nhóm FN = `{summary.cold_start_rate_fn * 100:.2f}%`",
        *(
            [
                f"- **Chỉ số nghiệp vụ ngân hàng (Business Metrics):** "
                f"Tỷ lệ bảo vệ giá trị gian lận (`Fraud Amount Recall`) = "
                f"`{summary.business_metrics['fraud_amount_recall'] * 100:.2f}%` "
                f"(`{summary.business_metrics['caught_fraud_amount']:,.0f}` / `{summary.business_metrics['total_fraud_amount']:,.0f}`), "
                f"Precision@Top-K = `{summary.business_metrics['precision_at_k']}`"
            ]
            if summary.business_metrics
            else []
        ),
        "",
        "| Detector | Threshold | Precision | Recall | F1-score | PR-AUC | ROC-AUC | TP | FP | FN | Alert Rate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for row in comparison_df.itertuples(index=False):
        roc_str = f"{row.roc_auc:.4f}" if row.roc_auc is not None and not pd.isna(row.roc_auc) else "N/A"
        lines.append(
            f"| `{row.detector}` | {row.threshold:.4f} | {row.precision:.4f} | {row.recall:.4f} "
            f"| {row.f1:.4f} | {row.pr_auc:.4f} | {roc_str} | {row.true_positives} "
            f"| {row.false_positives} | {row.false_negatives} | {row.alert_rate * 100:.2f}% |"
        )

    lines.extend(
        [
            "",
            "## 2. Biểu đồ đánh giá mô hình",
            "",
            "### 2.1 Precision-Recall & ROC Curves",
            f"![Precision-Recall and ROC Curves]({_rel(figure_paths['pr_roc'])})",
            "",
            "### 2.2 Confusion Matrices (4 Detectors)",
            f"![Confusion Matrices]({_rel(figure_paths['confusion_matrices'])})",
            "",
            "### 2.3 GRU Autoencoder Reconstruction Error Distribution",
            f"![GRU Reconstruction Error]({_rel(figure_paths['gru_error'])})",
            "",
            "### 2.4 Hybrid Error Analysis Breakdown (FP / FN)",
            f"![Error Analysis Breakdown]({_rel(figure_paths['error_breakdown'])})",
            "",
            "## 3. Phân tích lỗi chi tiết (Error Analysis Slices)",
            "",
            "### 3.1 Theo loại giao dịch (`transaction_type`)",
            "",
            "| Transaction Type | Total | Fraud | TP | FP | FN | Precision | Recall | Alert Rate | Mean Hybrid Score |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in summary.by_transaction_type:
        lines.append(
            f"| `{r['transaction_type']}` | {r['total']:,} | {r['fraud_count']} | {r['tp']} | {r['fp']} | {r['fn']} "
            f"| {r['precision']:.4f} | {r['recall']:.4f} | {r['alert_rate'] * 100:.2f}% | {r['mean_hybrid_score']:.4f} |"
        )

    lines.extend(
        [
            "",
            "### 3.2 Theo bậc giá trị giao dịch (`amount_bucket`)",
            "",
            "| Amount Bucket | Total | Fraud | TP | FP | FN | Precision | Recall | Alert Rate | Mean Hybrid Score |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in summary.by_amount_bucket:
        lines.append(
            f"| `{r['amount_bucket']}` | {r['total']:,} | {r['fraud_count']} | {r['tp']} | {r['fp']} | {r['fn']} "
            f"| {r['precision']:.4f} | {r['recall']:.4f} | {r['alert_rate'] * 100:.2f}% | {r['mean_hybrid_score']:.4f} |"
        )

    lines.extend(
        [
            "",
            "### 3.3 Theo độ dày lịch sử tài khoản (`history_bucket` — Cold-Start Check)",
            "",
            "| History Bucket | Total | Fraud | TP | FP | FN | Precision | Recall | Alert Rate | Mean Hybrid Score |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in summary.by_history_bucket:
        lines.append(
            f"| `{r['history_bucket']}` | {r['total']:,} | {r['fraud_count']} | {r['tp']} | {r['fp']} | {r['fn']} "
            f"| {r['precision']:.4f} | {r['recall']:.4f} | {r['alert_rate'] * 100:.2f}% | {r['mean_hybrid_score']:.4f} |"
        )

    lines.extend(
        [
            "",
            "## 4. Top False Positives (Báo nhầm điểm cao nhất)",
            "",
            "| Step | Account | Recipient | Type | Amount | History | XGB | GRU | Rule | Hybrid |",
            "|---:|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in summary.top_false_positives:
        lines.append(
            f"| {r['step']} | `{r['account_id']}` | `{r['recipient_id']}` | `{r['transaction_type']}` "
            f"| {r['amount']:,.2f} | {r['history_count']} | {r['xgb_score']:.4f} | {r['gru_score']:.4f} "
            f"| {r['rule_score']:.4f} | {r['hybrid_score']:.4f} |"
        )

    lines.extend(
        [
            "",
            "## 5. Top False Negatives (Bỏ sót Fraud điểm thấp nhất)",
            "",
            "| Step | Account | Recipient | Type | Amount | History | XGB | GRU | Rule | Hybrid |",
            "|---:|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in summary.top_false_negatives:
        lines.append(
            f"| {r['step']} | `{r['account_id']}` | `{r['recipient_id']}` | `{r['transaction_type']}` "
            f"| {r['amount']:,.2f} | {r['history_count']} | {r['xgb_score']:.4f} | {r['gru_score']:.4f} "
            f"| {r['rule_score']:.4f} | {r['hybrid_score']:.4f} |"
        )

    lines.extend(
        [
            "",
            "## 6. Tóm tắt chẩn đoán tự động từ tập Test",
            "",
            f"- **Độ bao phủ lịch sử (Cold-Start):** `{summary.cold_start_rate_overall * 100:.2f}%` giao dịch test có `history_count == 0` (`FP cold-start: {summary.cold_start_rate_fp * 100:.2f}%`, `FN cold-start: {summary.cold_start_rate_fn * 100:.2f}%`).",
            f"- **Cân bằng cảnh báo giả / bỏ sót:** `TP = {summary.tp_count}`, `FP = {summary.fp_count}`, `FN = {summary.fn_count}` trên tổng `{summary.positive_count:,}` ca fraud thật (ngưỡng `HIGH_RISK = {summary.threshold:.4f}`).",
            "- **Lưu ý diễn giải PaySim:** Các đặc trưng số dư trước giao dịch (`old_balance_org`, `is_emptying_account`) và hành vi quá khứ phía người nhận (`RecipientRollingState`) hoàn toàn hợp lệ trước giao dịch (không dùng `newbalanceOrig`/`newbalanceDest`/`oldbalanceDest`), tuy nhiên trong PaySim giả lập kịch bản gian lận có xu hướng rút cạn số dư nên cần theo dõi lại phân phối khi áp dụng dữ liệu thực tế.",
            "- **Khuyến nghị bước tiếp theo:** Chạy train chính trên nhiều dữ liệu hơn (`2,000,000` dòng hoặc toàn bộ `6,362,620` dòng PaySim) để tập test có hàng nghìn ca fraud, giúp đường PR-Curve và ước lượng Precision/Recall ổn định thống kê hơn.",
            "",
        ]
    )
    return "\n".join(lines)
