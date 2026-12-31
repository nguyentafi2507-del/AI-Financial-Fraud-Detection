"""Reproducible baseline training, validation tuning, test comparison, and artifact export CLI.

Supports both real PaySim (`data/raw/paysim.csv`) and synthetic smoke datasets
(`data/processed/synthetic_paysim_smoke.csv`). Strictly enforces:
- Chronological temporal train / validation / test splitting.
- Past-only behavioral feature extraction (no future leakage, no post-hoc balance columns).
- Threshold and risk-fusion weight selection strictly on the validation set.
- Honest comparison of XGBoost-only, GRU-only, Rules-only, and Hybrid on the SAME test split.
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "backend"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np
import pandas as pd

from src.behavioral.feature_extractor import BehavioralFeatureExtractor
from src.behavioral.schema import get_default_feature_schema
from src.common.config import PROJECT_ROOT, get_settings
from src.common.logging_config import configure_logging, get_logger
from src.common.progress import ConsoleProgress, format_duration
from src.data.loader import PaySimDataLoader
from src.data.preprocessing import (
    TemporalSplitConfig,
    clean_transactions,
    temporal_train_val_test_split,
)
from src.detection.risk_engine import RiskAssessmentEngine
from src.detection.rule_engine import RuleEngine
from src.models.evaluation import (
    compare_detectors,
    evaluate_scores,
    select_threshold_on_validation,
)
from src.models.gru_autoencoder import GRUAnomalyPredictor, GRUTrainingConfig
from src.models.xgboost_model import XGBoostFraudPredictor, XGBoostTrainingConfig

logger = get_logger(__name__)


def _format_markdown_evaluation_report(
    dataset_label: str,
    integrity_dict: dict[str, Any],
    split_meta: dict[str, Any],
    comparison_df: pd.DataFrame,
    risk_config_dict: dict[str, Any],
    xgb_meta: dict[str, Any],
    gru_meta: dict[str, Any],
    val_grid: list[dict[str, Any]],
    elapsed_sec: float,
) -> str:
    lines: list[str] = [
        "# Baseline Model Evaluation Report",
        "",
        f"> **Generated UTC:** {datetime.now(timezone.utc).isoformat()}  ",
        f"> **Dataset Source Label:** `{dataset_label}`  ",
        f"> **Pipeline Runtime:** {elapsed_sec:.2f}s",
        "",
    ]

    if "synthetic_smoke" in dataset_label.lower():
        lines.extend(
            [
                "> [!IMPORTANT]",
                "> Kết quả dưới đây được đo trên **dữ liệu synthetic smoke chuẩn schema PaySim** "
                "(`scripts/generate_synthetic_paysim.py`) nhằm kiểm chứng toàn bộ pipeline end-to-end "
                "khi chưa có file `data/raw/paysim.csv` thật từ Kaggle. **Không** dùng các chỉ số này "
                "để báo cáo như kết quả thực nghiệm trên tập PaySim gốc.",
                "",
            ]
        )

    lines.extend(
        [
            "## 1. Dataset & Temporal Split Summary",
            "",
            f"- **File:** `{integrity_dict['source_path']}` (SHA-256 prefix: `{integrity_dict['sha256_prefix']}`)",
            f"- **Total rows:** {integrity_dict['row_count']:,} | **Fraud count:** {integrity_dict['fraud_count']:,} "
            f"({integrity_dict['fraud_rate'] * 100:.2f}%)",
            f"- **Unique accounts:** {integrity_dict['unique_accounts']:,} | "
            f"**Unique recipients:** {integrity_dict['unique_recipients']:,}",
            f"- **Step range:** `{integrity_dict['min_step']}` → `{integrity_dict['max_step']}`",
            f"- **Temporal cutoffs:** `train_end_step = {split_meta['train_end_step']}`, "
            f"`val_end_step = {split_meta['val_end_step']}` (zero step overlap between splits)",
            "",
            "| Split | Rows | Step Range | Positive (Fraud) | Prevalence |",
            "|---|---:|---|---:|---:|",
        ]
    )

    for split_name in ("train", "val", "test"):
        s = split_meta["splits"][split_name]
        lines.append(
            f"| `{split_name}` | {s['row_count']:,} | {s['min_step']}–{s['max_step']} "
            f"| {s['fraud_count']:,} | {s['fraud_rate'] * 100:.2f}% |"
        )

    lines.extend(
        [
            "",
            "## 2. Model Comparison on Holdout Test Split",
            "",
            "Tất cả 4 cấu hình được đánh giá trên **cùng tập test theo thời gian**, với threshold "
            "chọn hoàn toàn trên tập validation (không điều chỉnh theo tập test).",
            "",
            "| Detector | Threshold | Precision | Recall | F1-score | PR-AUC | ROC-AUC | TP | FP | FN | Alert Rate |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )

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
            "## 3. Model & Risk Fusion Configuration",
            "",
            "### XGBoost Fraud Classifier",
            f"- **Schema version:** `{xgb_meta['feature_schema_version']}`",
            f"- **scale_pos_weight (train only):** `{xgb_meta['scale_pos_weight']:.3f}`",
            f"- **Best iteration:** `{xgb_meta.get('best_iteration', 'N/A')}`",
            f"- **Validation-selected threshold:** `{xgb_meta['threshold']:.4f}` (`{xgb_meta['threshold_selection_protocol']}`)",
            f"- **Probability calibrated:** `{xgb_meta['probability_calibrated']}`",
            "",
            "### GRU Sequence Autoencoder",
            f"- **Sequence length:** `{gru_meta['sequence_length']}` | **Normal train sequences:** `{gru_meta['normal_train_sequences']:,}`",
            f"- **Reconstruction loss formula:** `{gru_meta['reconstruction_error_definition']}`",
            f"- **Normalization mode:** `{gru_meta.get('normalization_mode', 'linear_sigmoid')}` (scale=`{gru_meta['error_scale']:.4f}`)",
            f"- **Validation raw threshold:** `{gru_meta['raw_error_threshold']:.6f}` (`{gru_meta['threshold_selection_protocol']}`)",
            f"- **Validation normal error stats:** median=`{gru_meta['val_normal_error_stats']['median']:.5f}`, "
            f"p95=`{gru_meta['val_normal_error_stats']['p95']:.5f}`, p99=`{gru_meta['val_normal_error_stats']['p99']:.5f}`",
            "",
            "### Risk Fusion Weights (Validation Grid Search)",
            f"- **Selected weights:** `w_fraud={risk_config_dict['w_fraud']}`, "
            f"`w_anomaly={risk_config_dict['w_anomaly']}`, `w_rules={risk_config_dict['w_rules']}`",
            f"- **Thresholds:** `UNUSUAL >= {risk_config_dict['unusual_threshold']:.4f}`, "
            f"`HIGH_RISK >= {risk_config_dict['high_risk_threshold']:.4f}`",
            "",
            "| w_fraud | w_anomaly | w_rules | Val PR-AUC | Val F1 | Val Precision | Val Recall |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for rec in val_grid:
        lines.append(
            f"| {rec['w_fraud']:.2f} | {rec['w_anomaly']:.2f} | {rec['w_rules']:.2f} "
            f"| {rec['val_pr_auc']:.4f} | {rec['val_f1']:.4f} | {rec['val_precision']:.4f} | {rec['val_recall']:.4f} |"
        )

    lines.extend(
        [
            "",
            "## 4. Limitations & Honest Interpretation",
            "",
            "- `fraud_score` từ XGBoost chưa qua post-hoc probability calibration.",
            "- `anomaly_score` từ GRU Autoencoder đo độ lệch chuỗi hành vi so với mẫu bình thường, **không đồng nghĩa** giao dịch là gian lận.",
            "- `risk_score` là điểm hỗ trợ xếp hạng rủi ro cho con người kiểm tra, **không phải** xác suất gian lận hay kết luận pháp lý.",
            "- Khi thay bằng file PaySim thật (`data/raw/paysim.csv`), cần chạy lại pipeline này để sinh artifact và bảng metric thực tế mới.",
            "",
        ]
    )
    return "\n".join(lines)


def run_training_pipeline(
    input_csv: Path,
    artifact_dir: Path,
    report_path: Path | None = None,
    dataset_label: str = "paysim",
    nrows: int | None = None,
    gru_epochs: int = 12,
    xgb_estimators: int = 300,
    gru_max_train_seqs: int | None = 1_000_000,
    show_progress: bool = True,
) -> dict[str, Any]:
    """Execute full reproducible baseline training and evaluation pipeline."""
    start = time.perf_counter()
    settings = get_settings()
    configure_logging(settings.log_level)

    prog = ConsoleProgress(enabled=show_progress)
    prog.header(
        f"Training Pipeline ({dataset_label}) | input={input_csv} | nrows={nrows or 'ALL'} "
        f"| xgb_estimators={xgb_estimators} | gru_epochs={gru_epochs}"
    )

    prog.stage(1, 7, "Loading CSV, cleaning leakage columns & creating temporal split")
    loader = PaySimDataLoader(strict_types=True)
    raw_df, integrity = loader.load_csv(input_csv, nrows=nrows)

    cleaned_df = clean_transactions(raw_df, include_target=True)
    del raw_df
    gc.collect()

    split = temporal_train_val_test_split(cleaned_df, config=TemporalSplitConfig())
    split_meta = split.metadata()
    train_end_step = split.train_end_step
    val_end_step = split.val_end_step
    split_summaries = split.summaries
    del split
    gc.collect()

    prog.info(
        f"Loaded {integrity.row_count:,} rows ({integrity.fraud_count:,} fraud, "
        f"steps {integrity.min_step}->{integrity.max_step})"
    )
    for s_name in ("train", "val", "test"):
        sm = split_summaries[s_name]
        prog.info(
            f"Split [{s_name:5s}]: {sm.row_count:>9,} rows | steps {sm.min_step}..{sm.max_step} "
            f"| fraud={sm.fraud_count:,} ({sm.fraud_rate * 100:.3f}%)"
        )

    prog.stage(2, 7, "Extracting past-only behavioral features (37 tabular + 8x13 sequences)")
    schema = get_default_feature_schema(sequence_length=settings.sequence_length)
    extractor = BehavioralFeatureExtractor(schema=schema)

    fe_bar = prog.make_bar_updater("Features", total=len(cleaned_df), unit="rows")
    # Extract past-only features sequentially over the chronologically ordered full timeline.
    # Because each transaction at step T ONLY accesses rows strictly before it (and never
    # reads labels or future steps), computing along the timeline preserves realistic prior
    # account history across split boundaries without any future leakage!
    full_batch = extractor.extract_batch(
        cleaned_df,
        progress_callback=lambda done, _total: fe_bar(done),
    )

    # `cleaned_df` is strictly sorted by `step`, so temporal splits are contiguous slices!
    # Using contiguous slice views avoids copying multi-GB sequence tensors in RAM.
    steps_arr = cleaned_df["step"].to_numpy(dtype=np.int64)
    n_train = int(np.searchsorted(steps_arr, train_end_step, side="right"))
    n_val_end = int(np.searchsorted(steps_arr, val_end_step, side="right"))

    y_all = cleaned_df["is_fraud"].to_numpy(dtype=int)
    val_amounts = cleaned_df["amount"].to_numpy(dtype=np.float64)[n_train:n_val_end].copy()
    test_amounts = cleaned_df["amount"].to_numpy(dtype=np.float64)[n_val_end:].copy()
    val_tx_types = cleaned_df["transaction_type"].to_numpy(dtype=str)[n_train:n_val_end].copy()
    test_tx_types = cleaned_df["transaction_type"].to_numpy(dtype=str)[n_val_end:].copy()
    del cleaned_df, steps_arr
    gc.collect()

    X_train = full_batch.tabular_df.iloc[:n_train]
    y_train = y_all[:n_train]
    X_val = full_batch.tabular_df.iloc[n_train:n_val_end]
    y_val = y_all[n_train:n_val_end]
    X_test = full_batch.tabular_df.iloc[n_val_end:]
    y_test = y_all[n_val_end:]

    seq_train, msk_train = full_batch.sequences[:n_train], full_batch.sequence_masks[:n_train]
    seq_val, msk_val = full_batch.sequences[n_train:n_val_end], full_batch.sequence_masks[n_train:n_val_end]
    seq_test, msk_test = full_batch.sequences[n_val_end:], full_batch.sequence_masks[n_val_end:]
    hist_val = full_batch.history_counts[n_train:n_val_end]
    hist_test = full_batch.history_counts[n_val_end:]

    dataset_info = {
        "dataset_label": dataset_label,
        "source_file": integrity.source_path,
        "sha256_prefix": integrity.sha256_prefix,
        "split": split_meta,
    }

    # 1. Train XGBoost supervised baseline
    prog.stage(3, 7, f"Training XGBoost Fraud Classifier (max {xgb_estimators} trees, early stopping=30)")
    xgb_bar = prog.make_bar_updater("XGBoost", total=xgb_estimators, unit="trees", min_interval_sec=0.25)

    def _on_xgb_round(done: int, _total: int, val_aucpr: float | None) -> None:
        extra = f"val_aucpr={val_aucpr:.4f}" if val_aucpr is not None else ""
        xgb_bar(done, extra=extra)

    xgb_predictor = XGBoostFraudPredictor()
    xgb_meta = xgb_predictor.fit(
        X_train=X_train,
        y_train=y_train,
        X_val=X_val,
        y_val=y_val,
        schema=schema,
        config=XGBoostTrainingConfig(n_estimators=xgb_estimators),
        dataset_info=dataset_info,
        progress_callback=_on_xgb_round,
    )
    # Finish bar line cleanly if early stopping halted before xgb_estimators
    if prog.enabled and prog._is_tty:
        prog.stream.write("\n")
        prog.stream.flush()
    xgb_predictor.save_artifacts(artifact_dir / "ml")
    val_m = xgb_meta["validation_metrics"]
    prog.info(
        f"XGBoost done [device={xgb_meta.get('device', 'cpu')}] | best_iter={xgb_meta['best_iteration']} "
        f"| val_thr={xgb_meta['threshold']:.4f} | val_PR-AUC={val_m['pr_auc']:.4f} | val_F1={val_m['f1']:.4f}"
    )

    # 2. Train GRU Autoencoder on normal training sequences only
    gru_predictor = GRUAnomalyPredictor()
    normal_cnt = int(np.sum(y_train == 0))
    eff_gru_cap = gru_max_train_seqs if (gru_max_train_seqs is not None and gru_max_train_seqs > 0) else None
    used_normal_cnt = min(normal_cnt, eff_gru_cap) if eff_gru_cap is not None else normal_cnt
    dev_label = str(gru_predictor.device)
    if gru_predictor.device.type == "cuda":
        import torch

        dev_label = f"cuda ({torch.cuda.get_device_name(0)})"
    prog.stage(
        4,
        7,
        f"Training GRU Sequence Autoencoder ({gru_epochs} epochs on {used_normal_cnt:,}/{normal_cnt:,} normal seqs, device={dev_label})",
    )
    gru_start = time.perf_counter()
    epoch_bars: dict[int, Any] = {}

    def _on_gru_batch(epoch_i: int, total_ep: int, batch_i: int, total_b: int, avg_loss: float) -> None:
        if epoch_i not in epoch_bars:
            epoch_bars[epoch_i] = prog.make_bar_updater(
                f"Epoch {epoch_i:02d}/{total_ep:02d}",
                total=total_b,
                unit="batch",
                min_interval_sec=0.5,
            )
        epoch_bars[epoch_i](batch_i, extra=f"loss={avg_loss:.5f}")

    def _on_gru_epoch(epoch_i: int, total_ep: int, epoch_loss: float, lr: float, is_best: bool) -> None:
        elapsed_gru = time.perf_counter() - gru_start
        eta_gru = (elapsed_gru / epoch_i) * (total_ep - epoch_i)
        mark = " *best*" if is_best else ""
        prog.info(
            f"Epoch {epoch_i:02d}/{total_ep:02d} finished | loss={epoch_loss:.6f} | lr={lr:.5f} "
            f"| GRU elapsed={format_duration(elapsed_gru)} | GRU ETA={format_duration(eta_gru)}{mark}"
        )

    gru_meta = gru_predictor.fit(
        train_sequences=seq_train,
        train_masks=msk_train,
        y_train=y_train,
        val_sequences=seq_val,
        val_masks=msk_val,
        y_val=y_val,
        schema=schema,
        config=GRUTrainingConfig(
            epochs=gru_epochs,
            max_normal_train_sequences=eff_gru_cap,
        ),
        dataset_info=dataset_info,
        batch_callback=_on_gru_batch,
        epoch_callback=_on_gru_epoch,
    )
    gru_predictor.save_artifacts(artifact_dir / "dl")
    prog.info(
        f"GRU done | raw_thr={gru_meta['raw_error_threshold']:.6f} | mode={gru_meta['normalization_mode']} "
        f"| val_normal_median={gru_meta['val_normal_error_stats']['median']:.6f}"
    )

    # 3. Rule Engine baseline scores on val & test + Risk Fusion grid search on validation
    prog.stage(5, 7, "Scoring Rule Engine & tuning Risk Fusion weights on validation split")
    rule_engine = RuleEngine()
    val_rule_scores = rule_engine.score_batch(
        tabular_df=X_val,
        amounts=val_amounts,
        transaction_types=val_tx_types,
        history_counts=hist_val,
    )
    test_rule_scores = rule_engine.score_batch(
        tabular_df=X_test,
        amounts=test_amounts,
        transaction_types=test_tx_types,
        history_counts=hist_test,
    )
    rule_val_thr, _ = select_threshold_on_validation(y_val, val_rule_scores)

    # 4. Risk Fusion weight tuning strictly on validation set
    val_xgb_scores = xgb_predictor.predict(X_val)
    val_gru_scores = gru_predictor.predict(seq_val, msk_val)

    risk_engine, val_grid = RiskAssessmentEngine.tune_on_validation(
        y_val=y_val,
        val_fraud_scores=val_xgb_scores,
        val_anomaly_scores=val_gru_scores,
        val_rule_scores=val_rule_scores,
    )
    risk_engine.save_config(artifact_dir)
    prog.info(
        f"Selected weights: w_fraud={risk_engine.config.w_fraud}, w_anomaly={risk_engine.config.w_anomaly}, "
        f"w_rules={risk_engine.config.w_rules} | UNUSUAL>={risk_engine.config.unusual_threshold:.4f}, "
        f"HIGH_RISK>={risk_engine.config.high_risk_threshold:.4f}"
    )

    # 5. Final unbiased comparison on temporal test set
    prog.stage(6, 7, f"Evaluating all 4 detectors on holdout test split ({len(y_test):,} rows)")
    test_xgb_scores = xgb_predictor.predict(X_test)
    gru_test_bar = prog.make_bar_updater("GRU Test", total=len(seq_test), unit="seqs")
    test_gru_scores = gru_predictor.predict(
        seq_test,
        msk_test,
        progress_callback=lambda done, _total: gru_test_bar(done),
    )
    test_hybrid_scores = risk_engine.score_batch(
        test_xgb_scores, test_gru_scores, test_rule_scores
    )

    comparison_df = compare_detectors(
        y_true=y_test,
        detector_outputs={
            "xgboost_only": (test_xgb_scores, xgb_predictor.threshold),
            "gru_autoencoder_only": (test_gru_scores, 0.5),
            "rules_only": (test_rule_scores, rule_val_thr),
            "hybrid_risk_engine": (test_hybrid_scores, risk_engine.config.high_risk_threshold),
        },
    )

    prog.stage(7, 7, "Writing training summary & evaluation report")
    elapsed = time.perf_counter() - start
    summary_payload = {
        "dataset_label": dataset_label,
        "integrity": integrity.to_dict(),
        "split": split_meta,
        "risk_config": risk_engine.config.to_dict(),
        "test_comparison": comparison_df.to_dict(orient="records"),
        "elapsed_seconds": round(elapsed, 2),
    }

    (artifact_dir / "training_summary.json").write_text(
        json.dumps(summary_payload, indent=2), encoding="utf-8"
    )

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        md = _format_markdown_evaluation_report(
            dataset_label=dataset_label,
            integrity_dict=integrity.to_dict(),
            split_meta=split_meta,
            comparison_df=comparison_df,
            risk_config_dict=risk_engine.config.to_dict(),
            xgb_meta=xgb_meta,
            gru_meta=gru_meta,
            val_grid=val_grid,
            elapsed_sec=elapsed,
        )
        report_path.write_text(md, encoding="utf-8")

    prog.info(f"Artifacts saved to: {artifact_dir}")
    if report_path is not None:
        prog.info(f"Evaluation report saved to: {report_path}")
    prog.info(f"All 7 stages completed in {format_duration(elapsed)}!")
    return summary_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Train baseline XGBoost + GRU Autoencoder + Risk Engine.")
    parser.add_argument("--input", type=Path, required=True, help="Path to PaySim-schema CSV.")
    parser.add_argument(
        "--artifact-dir",
        type=Path,
        default=PROJECT_ROOT / "artifacts",
        help="Directory to write ml/ and dl/ model artifacts.",
    )
    parser.add_argument(
        "--report-path",
        type=Path,
        default=PROJECT_ROOT / "reports" / "model_evaluation.md",
        help="Path to write markdown evaluation report.",
    )
    parser.add_argument("--dataset-label", type=str, default="paysim")
    parser.add_argument("--nrows", type=int, default=None)
    parser.add_argument("--gru-epochs", type=int, default=12)
    parser.add_argument("--xgb-estimators", type=int, default=300)
    parser.add_argument(
        "--gru-max-train-seqs",
        type=int,
        default=1_000_000,
        help="Max normal training sequences for GRU (0 = unlimited; default 1,000,000 keeps RAM < 6 GB).",
    )
    parser.add_argument("--quiet", action="store_true", help="Disable live progress output.")
    args = parser.parse_args()

    result = run_training_pipeline(
        input_csv=args.input,
        artifact_dir=args.artifact_dir,
        report_path=args.report_path,
        dataset_label=args.dataset_label,
        nrows=args.nrows,
        gru_epochs=args.gru_epochs,
        xgb_estimators=args.xgb_estimators,
        gru_max_train_seqs=args.gru_max_train_seqs if args.gru_max_train_seqs > 0 else None,
        show_progress=not args.quiet,
    )
    print(json.dumps(result["test_comparison"], indent=2))


if __name__ == "__main__":
    main()
