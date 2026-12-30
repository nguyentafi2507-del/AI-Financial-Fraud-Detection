"""Hybrid Risk Assessment Engine combining fraud, anomaly, and rule signals.

Risk score is explicitly a decision-support ranking score in [0, 1], NOT a calibrated
fraud probability, and NEVER emits a `CONFIRMED_FRAUD` legal determination.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import numpy as np

from src.models.evaluation import evaluate_scores, select_threshold_on_validation


class RiskLevel(str, Enum):
    NORMAL = "NORMAL"
    UNUSUAL = "UNUSUAL"
    HIGH_RISK = "HIGH_RISK"


@dataclass(frozen=True)
class RiskConfig:
    """Weighted fusion hyperparameters and operating risk-level thresholds."""

    w_fraud: float = 0.50
    w_anomaly: float = 0.30
    w_rules: float = 0.20
    unusual_threshold: float = 0.40
    high_risk_threshold: float = 0.70
    config_source: str = "baseline_default"

    def validate(self) -> None:
        total = self.w_fraud + self.w_anomaly + self.w_rules
        if not math.isclose(total, 1.0, abs_tol=1e-6):
            raise ValueError(f"Risk fusion weights must sum to 1.0, got {total:.6f}")
        if min(self.w_fraud, self.w_anomaly, self.w_rules) < 0.0:
            raise ValueError("Risk fusion weights must be non-negative.")
        if not (0.0 < self.unusual_threshold < self.high_risk_threshold < 1.0):
            raise ValueError(
                "Risk thresholds must satisfy 0 < unusual_threshold < high_risk_threshold < 1."
            )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "RiskConfig":
        cfg = cls(
            w_fraud=float(payload["w_fraud"]),
            w_anomaly=float(payload["w_anomaly"]),
            w_rules=float(payload["w_rules"]),
            unusual_threshold=float(payload["unusual_threshold"]),
            high_risk_threshold=float(payload["high_risk_threshold"]),
            config_source=str(payload.get("config_source", "loaded_artifact")),
        )
        cfg.validate()
        return cfg


@dataclass(frozen=True)
class RiskAssessmentOutput:
    """Result of fusing model and rule signals for a single transaction."""

    fraud_score: float
    anomaly_score: float
    rule_score: float
    risk_score: float
    risk_level: RiskLevel
    insufficient_history: bool
    weights_used: dict[str, float]


class RiskAssessmentEngine:
    """Combines normalized fraud, anomaly, and rule scores into risk_score and risk_level."""

    CONFIG_FILENAME = "risk_config.json"

    def __init__(self, config: RiskConfig | None = None) -> None:
        self.config = config or RiskConfig()
        self.config.validate()

    def assess(
        self,
        fraud_score: float,
        anomaly_score: float,
        rule_score: float,
        insufficient_history: bool = False,
    ) -> RiskAssessmentOutput:
        """Compute fused risk score and risk level for one transaction."""
        for name, val in (
            ("fraud_score", fraud_score),
            ("anomaly_score", anomaly_score),
            ("rule_score", rule_score),
        ):
            if not math.isfinite(float(val)):
                raise ValueError(f"{name} must be finite, got {val!r}")

        f_s = float(np.clip(fraud_score, 0.0, 1.0))
        a_s = float(np.clip(anomaly_score, 0.0, 1.0))
        r_s = float(np.clip(rule_score, 0.0, 1.0))

        risk_score = float(
            np.clip(
                self.config.w_fraud * f_s
                + self.config.w_anomaly * a_s
                + self.config.w_rules * r_s,
                0.0,
                1.0,
            )
        )

        if risk_score >= self.config.high_risk_threshold:
            level = RiskLevel.HIGH_RISK
        elif risk_score >= self.config.unusual_threshold:
            level = RiskLevel.UNUSUAL
        else:
            level = RiskLevel.NORMAL

        return RiskAssessmentOutput(
            fraud_score=round(f_s, 6),
            anomaly_score=round(a_s, 6),
            rule_score=round(r_s, 6),
            risk_score=round(risk_score, 6),
            risk_level=level,
            insufficient_history=bool(insufficient_history),
            weights_used={
                "w_fraud": self.config.w_fraud,
                "w_anomaly": self.config.w_anomaly,
                "w_rules": self.config.w_rules,
            },
        )

    def score_batch(
        self,
        fraud_scores: np.ndarray,
        anomaly_scores: np.ndarray,
        rule_scores: np.ndarray,
    ) -> np.ndarray:
        """Vectorized hybrid fusion score computation."""
        f_s = np.clip(np.asarray(fraud_scores, dtype=np.float32), 0.0, 1.0)
        a_s = np.clip(np.asarray(anomaly_scores, dtype=np.float32), 0.0, 1.0)
        r_s = np.clip(np.asarray(rule_scores, dtype=np.float32), 0.0, 1.0)
        return np.clip(
            self.config.w_fraud * f_s
            + self.config.w_anomaly * a_s
            + self.config.w_rules * r_s,
            0.0,
            1.0,
        ).astype(np.float32)

    @classmethod
    def tune_on_validation(
        cls,
        y_val: np.ndarray,
        val_fraud_scores: np.ndarray,
        val_anomaly_scores: np.ndarray,
        val_rule_scores: np.ndarray,
        candidate_weights: list[tuple[float, float, float]] | None = None,
    ) -> tuple["RiskAssessmentEngine", list[dict[str, Any]]]:
        """Grid-evaluate candidate fusion weights strictly on validation split."""
        candidates = candidate_weights or [
            (0.60, 0.25, 0.15),
            (0.50, 0.30, 0.20),
            (0.50, 0.20, 0.30),
            (0.70, 0.20, 0.10),
            (0.40, 0.40, 0.20),
        ]

        results: list[dict[str, Any]] = []
        best_record: dict[str, Any] | None = None

        for w1, w2, w3 in candidates:
            fused = np.clip(
                w1 * val_fraud_scores + w2 * val_anomaly_scores + w3 * val_rule_scores,
                0.0,
                1.0,
            )
            best_thr, metrics = select_threshold_on_validation(y_val, fused)
            record = {
                "w_fraud": w1,
                "w_anomaly": w2,
                "w_rules": w3,
                "val_pr_auc": metrics.pr_auc,
                "val_f1": metrics.f1,
                "val_precision": metrics.precision,
                "val_recall": metrics.recall,
                "selected_high_risk_threshold": float(np.clip(best_thr, 0.35, 0.90)),
            }
            results.append(record)
            if best_record is None or (
                (record["val_pr_auc"], record["val_f1"])
                > (best_record["val_pr_auc"], best_record["val_f1"])
            ):
                best_record = record

        assert best_record is not None
        high_thr = float(best_record["selected_high_risk_threshold"])
        unusual_thr = float(max(0.20, round(high_thr * 0.65, 4)))
        if unusual_thr >= high_thr:
            unusual_thr = round(high_thr * 0.5, 4)

        chosen_config = RiskConfig(
            w_fraud=float(best_record["w_fraud"]),
            w_anomaly=float(best_record["w_anomaly"]),
            w_rules=float(best_record["w_rules"]),
            unusual_threshold=unusual_thr,
            high_risk_threshold=high_thr,
            config_source="validation_grid_search",
        )
        return cls(config=chosen_config), results

    def save_config(self, artifact_dir: str | Path) -> Path:
        out_dir = Path(artifact_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / self.CONFIG_FILENAME
        path.write_text(json.dumps(self.config.to_dict(), indent=2), encoding="utf-8")
        return path

    @classmethod
    def load_from_dir(cls, artifact_dir: str | Path) -> "RiskAssessmentEngine":
        path = Path(artifact_dir) / cls.CONFIG_FILENAME
        if not path.exists():
            return cls()
        payload = json.loads(path.read_text(encoding="utf-8"))
        return cls(config=RiskConfig.from_dict(payload))
