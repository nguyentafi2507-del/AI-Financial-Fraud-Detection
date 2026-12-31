"""Unit tests for evaluation plotting and FP/FN error analysis utilities."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.models.error_analysis import (
    build_error_analysis_frame,
    compute_error_analysis_summary,
    format_error_analysis_markdown,
    plot_confusion_matrices,
    plot_error_analysis_breakdown,
    plot_gru_reconstruction_error,
    plot_pr_roc_curves,
)
from src.models.evaluation import compare_detectors


def _make_sample_inputs() -> tuple[pd.DataFrame, np.ndarray, np.ndarray, dict[str, tuple[np.ndarray, float]]]:
    n = 40
    rng = np.random.default_rng(42)
    y = np.zeros(n, dtype=int)
    y[[3, 12, 25, 31, 38]] = 1

    test_df = pd.DataFrame(
        {
            "step": np.arange(1, n + 1),
            "account_id": [f"C{i:04d}" for i in range(n)],
            "recipient_id": [f"M{i % 7:04d}" for i in range(n)],
            "transaction_type": np.where(y == 1, "TRANSFER", rng.choice(["PAYMENT", "CASH_OUT", "TRANSFER"], size=n)),
            "amount": np.where(y == 1, rng.uniform(200_000, 1_500_000, size=n), rng.uniform(500, 300_000, size=n)),
        }
    )
    history_counts = np.where(np.arange(n) % 4 == 0, 0, rng.integers(1, 10, size=n))

    xgb = np.clip(rng.uniform(0.05, 0.55, size=n) + y * 0.40, 0.0, 1.0)
    gru = np.clip(rng.uniform(0.05, 0.50, size=n) + y * 0.35, 0.0, 1.0)
    rule = np.clip(rng.uniform(0.0, 0.45, size=n) + y * 0.30, 0.0, 1.0)
    hybrid = np.clip(0.6 * xgb + 0.25 * gru + 0.15 * rule, 0.0, 1.0)

    detector_outputs = {
        "xgboost_only": (xgb, 0.55),
        "gru_autoencoder_only": (gru, 0.50),
        "rules_only": (rule, 0.35),
        "hybrid_risk_engine": (hybrid, 0.52),
    }
    return test_df, y, history_counts, detector_outputs


def test_error_analysis_summary_and_plots(tmp_path: Path) -> None:
    test_df, y, hist, detector_outputs = _make_sample_inputs()
    xgb, _ = detector_outputs["xgboost_only"]
    gru, _ = detector_outputs["gru_autoencoder_only"]
    rule, _ = detector_outputs["rules_only"]
    hybrid, hybrid_thr = detector_outputs["hybrid_risk_engine"]
    gru_raw = np.exp(gru * 2.0) * 1e-4

    frame = build_error_analysis_frame(
        test_df=test_df,
        y_true=y,
        history_counts=hist,
        xgb_scores=xgb,
        gru_scores=gru,
        gru_raw_errors=gru_raw,
        rule_scores=rule,
        hybrid_scores=hybrid,
        hybrid_threshold=hybrid_thr,
    )
    assert len(frame) == len(test_df)
    assert set(frame["outcome"].unique()).issubset({"TP", "FP", "FN", "TN"})

    summary = compute_error_analysis_summary(frame, threshold=hybrid_thr, top_k=5)
    assert summary.total_count == len(test_df)
    assert summary.tp_count + summary.fn_count == int(y.sum())
    assert summary.fp_count + summary.tn_count == int((y == 0).sum())
    assert 0.0 <= summary.cold_start_rate_overall <= 1.0

    fig_dir = tmp_path / "figures"
    p1 = plot_pr_roc_curves(y, detector_outputs, fig_dir / "pr_roc.png", dataset_label="unit_test")
    p2 = plot_confusion_matrices(y, detector_outputs, fig_dir / "cm.png", dataset_label="unit_test")
    p3 = plot_gru_reconstruction_error(
        y, gru_raw, raw_threshold=float(np.percentile(gru_raw, 90)), output_path=fig_dir / "gru.png", val_normal_p95=1e-4
    )
    p4 = plot_error_analysis_breakdown(frame, hybrid_thr, fig_dir / "breakdown.png", dataset_label="unit_test")

    for p in (p1, p2, p3, p4):
        assert p.exists()
        assert p.stat().st_size > 1000

    comp_df = compare_detectors(y, detector_outputs)
    md = format_error_analysis_markdown(
        dataset_label="unit_test",
        summary=summary,
        comparison_df=comp_df,
        figure_paths={
            "pr_roc": p1,
            "confusion_matrices": p2,
            "gru_error": p3,
            "error_breakdown": p4,
        },
        report_dir=tmp_path,
    )
    assert "# Error Analysis & Visual Evaluation Report" in md
    assert "figures/pr_roc.png" in md
    assert "Top False Positives" in md
    assert "Top False Negatives" in md
