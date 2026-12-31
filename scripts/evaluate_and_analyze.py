"""Standalone evaluation plotting & FP/FN error analysis CLI.

Loads already-trained artifacts (`artifacts/ml`, `artifacts/dl`, `artifacts/risk_config.json`)
and evaluates them on the exact same temporal holdout test split without retraining.
Generates:
- `reports/figures/pr_roc_curves.png`
- `reports/figures/confusion_matrices.png`
- `reports/figures/gru_reconstruction_error.png`
- `reports/figures/error_analysis_breakdown.png`
- `reports/error_analysis.md`
- `artifacts/error_analysis_summary.json`
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "backend"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from src.behavioral.feature_extractor import BehavioralFeatureExtractor
from src.behavioral.schema import get_default_feature_schema
from src.common.config import PROJECT_ROOT, get_settings
from src.common.logging_config import configure_logging
from src.common.progress import ConsoleProgress
from src.data.loader import PaySimDataLoader
from src.data.preprocessing import (
    TemporalSplitConfig,
    clean_transactions,
    temporal_train_val_test_split,
)
from src.detection.risk_engine import RiskAssessmentEngine
from src.detection.rule_engine import RuleEngine
from src.models.error_analysis import (
    build_error_analysis_frame,
    compute_error_analysis_summary,
    format_error_analysis_markdown,
    plot_confusion_matrices,
    plot_error_analysis_breakdown,
    plot_gru_reconstruction_error,
    plot_pr_roc_curves,
)
from src.models.evaluation import compare_detectors, select_threshold_on_validation
from src.models.gru_autoencoder import GRUAnomalyPredictor
from src.models.xgboost_model import XGBoostFraudPredictor


def run_error_analysis(
    input_csv: Path,
    artifact_dir: Path,
    figures_dir: Path,
    report_path: Path,
    dataset_label: str = "paysim",
    nrows: int | None = None,
    show_progress: bool = True,
) -> dict[str, Any]:
    """Run visual evaluation & FP/FN error analysis using persisted model artifacts."""
    settings = get_settings()
    configure_logging(settings.log_level)

    prog = ConsoleProgress(enabled=show_progress)
    prog.header(f"Evaluation & Error Analysis ({dataset_label}) | input={input_csv} | nrows={nrows or 'ALL'}")

    prog.stage(1, 4, "Loading dataset, temporal split & persisted model artifacts")
    loader = PaySimDataLoader(strict_types=True)
    raw_df, _integrity = loader.load_csv(input_csv, nrows=nrows)
    cleaned_df = clean_transactions(raw_df, include_target=True)
    del raw_df
    gc.collect()

    split = temporal_train_val_test_split(cleaned_df, config=TemporalSplitConfig())
    train_end_step = split.train_end_step
    val_end_step = split.val_end_step
    del split
    gc.collect()

    xgb_predictor = XGBoostFraudPredictor()
    xgb_predictor.load_artifacts(artifact_dir / "ml")

    gru_predictor = GRUAnomalyPredictor()
    gru_predictor.load_artifacts(artifact_dir / "dl")

    risk_engine = RiskAssessmentEngine.load_from_dir(artifact_dir)
    rule_engine = RuleEngine()

    prog.stage(2, 4, f"Extracting past-only features for {len(cleaned_df):,} transactions")
    schema = xgb_predictor.schema or get_default_feature_schema(sequence_length=settings.sequence_length)
    extractor = BehavioralFeatureExtractor(schema=schema)
    fe_bar = prog.make_bar_updater("Features", total=len(cleaned_df), unit="rows")
    full_batch = extractor.extract_batch(
        cleaned_df,
        progress_callback=lambda done, _total: fe_bar(done),
    )

    steps_arr = cleaned_df["step"].to_numpy(dtype=np.int64)
    n_train = int(np.searchsorted(steps_arr, train_end_step, side="right"))
    n_val_end = int(np.searchsorted(steps_arr, val_end_step, side="right"))

    y_all = cleaned_df["is_fraud"].to_numpy(dtype=int)
    X_val = full_batch.tabular_df.iloc[n_train:n_val_end]
    y_val = y_all[n_train:n_val_end]
    val_amounts = cleaned_df["amount"].to_numpy(dtype=np.float64)[n_train:n_val_end].copy()
    val_tx_types = cleaned_df["transaction_type"].to_numpy(dtype=str)[n_train:n_val_end].copy()

    X_test = full_batch.tabular_df.iloc[n_val_end:]
    y_test = y_all[n_val_end:]
    test_df = cleaned_df.iloc[n_val_end:].reset_index(drop=True)
    seq_test = full_batch.sequences[n_val_end:]
    msk_test = full_batch.sequence_masks[n_val_end:]
    hist_val = full_batch.history_counts[n_train:n_val_end]
    hist_test = full_batch.history_counts[n_val_end:]
    del cleaned_df, steps_arr
    gc.collect()

    prog.stage(3, 4, f"Scoring holdout test split ({len(y_test):,} rows) with XGBoost, GRU, Rules & Hybrid")
    val_rule_scores = rule_engine.score_batch(
        tabular_df=X_val,
        amounts=val_amounts,
        transaction_types=val_tx_types,
        history_counts=hist_val,
    )
    rule_val_thr, _ = select_threshold_on_validation(y_val, val_rule_scores)

    test_xgb_scores = xgb_predictor.predict(X_test)
    gru_bar = prog.make_bar_updater("GRU Score", total=len(seq_test), unit="seqs")
    test_gru_raw_errors = gru_predictor.predict_raw_error(
        seq_test,
        msk_test,
        progress_callback=lambda done, _total: gru_bar(done),
    )
    test_gru_scores = gru_predictor._normalize_errors(test_gru_raw_errors)
    test_rule_scores = rule_engine.score_batch(
        tabular_df=X_test,
        amounts=test_df["amount"].to_numpy(),
        transaction_types=test_df["transaction_type"].to_numpy(),
        history_counts=hist_test,
    )
    test_hybrid_scores = risk_engine.score_batch(
        test_xgb_scores, test_gru_scores, test_rule_scores
    )

    detector_outputs = {
        "xgboost_only": (test_xgb_scores, xgb_predictor.threshold),
        "gru_autoencoder_only": (test_gru_scores, 0.5),
        "rules_only": (test_rule_scores, rule_val_thr),
        "hybrid_risk_engine": (test_hybrid_scores, risk_engine.config.high_risk_threshold),
    }
    comparison_df = compare_detectors(y_true=y_test, detector_outputs=detector_outputs)

    analysis_df = build_error_analysis_frame(
        test_df=test_df,
        y_true=y_test,
        history_counts=hist_test,
        xgb_scores=test_xgb_scores,
        gru_scores=test_gru_scores,
        gru_raw_errors=test_gru_raw_errors,
        rule_scores=test_rule_scores,
        hybrid_scores=test_hybrid_scores,
        hybrid_threshold=risk_engine.config.high_risk_threshold,
    )
    summary = compute_error_analysis_summary(
        analysis_df=analysis_df,
        detector_name="hybrid_risk_engine",
        threshold=risk_engine.config.high_risk_threshold,
        top_k=10,
    )

    val_p95 = (
        gru_predictor.metadata.get("val_normal_error_stats", {}).get("p95")
        if isinstance(gru_predictor.metadata, dict)
        else None
    )

    prog.stage(4, 4, f"Rendering 4 evaluation PNG charts -> {figures_dir} & report -> {report_path}")
    figures_dir.mkdir(parents=True, exist_ok=True)
    figure_paths = {
        "pr_roc": plot_pr_roc_curves(
            y_true=y_test,
            detector_outputs=detector_outputs,
            output_path=figures_dir / "pr_roc_curves.png",
            dataset_label=dataset_label,
        ),
        "confusion_matrices": plot_confusion_matrices(
            y_true=y_test,
            detector_outputs=detector_outputs,
            output_path=figures_dir / "confusion_matrices.png",
            dataset_label=dataset_label,
        ),
        "gru_error": plot_gru_reconstruction_error(
            y_true=y_test,
            raw_errors=test_gru_raw_errors,
            raw_threshold=gru_predictor.raw_error_threshold,
            output_path=figures_dir / "gru_reconstruction_error.png",
            val_normal_p95=val_p95,
            dataset_label=dataset_label,
        ),
        "error_breakdown": plot_error_analysis_breakdown(
            analysis_df=analysis_df,
            hybrid_threshold=risk_engine.config.high_risk_threshold,
            output_path=figures_dir / "error_analysis_breakdown.png",
            dataset_label=dataset_label,
        ),
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    md = format_error_analysis_markdown(
        dataset_label=dataset_label,
        summary=summary,
        comparison_df=comparison_df,
        figure_paths=figure_paths,
        report_dir=report_path.parent,
    )
    report_path.write_text(md, encoding="utf-8")

    summary_json_path = artifact_dir / "error_analysis_summary.json"
    summary_json_path.write_text(json.dumps(summary.to_dict(), indent=2), encoding="utf-8")

    return {
        "dataset_label": dataset_label,
        "figures": {k: str(v) for k, v in figure_paths.items()},
        "report_path": str(report_path),
        "summary_path": str(summary_json_path),
        "summary": summary.to_dict(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate evaluation figures and FP/FN error analysis from trained artifacts."
    )
    parser.add_argument("--input", type=Path, required=True, help="Path to PaySim-schema CSV.")
    parser.add_argument(
        "--artifact-dir",
        type=Path,
        default=PROJECT_ROOT / "artifacts",
        help="Directory containing ml/, dl/, and risk_config.json.",
    )
    parser.add_argument(
        "--figures-dir",
        type=Path,
        default=PROJECT_ROOT / "reports" / "figures",
        help="Directory to write PNG evaluation charts.",
    )
    parser.add_argument(
        "--report-path",
        type=Path,
        default=PROJECT_ROOT / "reports" / "error_analysis.md",
        help="Path to write Markdown error analysis report.",
    )
    parser.add_argument("--dataset-label", type=str, default="paysim_500k")
    parser.add_argument("--nrows", type=int, default=None)
    parser.add_argument("--quiet", action="store_true", help="Disable live progress output.")
    args = parser.parse_args()

    result = run_error_analysis(
        input_csv=args.input,
        artifact_dir=args.artifact_dir,
        figures_dir=args.figures_dir,
        report_path=args.report_path,
        dataset_label=args.dataset_label,
        nrows=args.nrows,
        show_progress=not args.quiet,
    )
    print(
        json.dumps(
            {
                "dataset_label": result["dataset_label"],
                "figures": result["figures"],
                "report_path": result["report_path"],
                "tp": result["summary"]["tp_count"],
                "fp": result["summary"]["fp_count"],
                "fn": result["summary"]["fn_count"],
                "tn": result["summary"]["tn_count"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
