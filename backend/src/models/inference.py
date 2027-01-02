"""Standalone hybrid inference service loading XGBoost and GRU artifacts once."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.behavioral.feature_extractor import ExtractedTransactionFeatures
from src.common.logging_config import get_logger
from src.models.base import ModelArtifactError
from src.models.explainer import FeatureContribution, explain_xgboost_single
from src.models.gru_autoencoder import GRUAnomalyPredictor
from src.models.xgboost_model import XGBoostFraudPredictor

logger = get_logger(__name__)


@dataclass(frozen=True)
class ModelScores:
    """Validated inference outputs from supervised and sequence anomaly models."""

    fraud_score: float
    anomaly_score: float
    raw_reconstruction_error: float
    xgboost_threshold: float
    anomaly_threshold: float
    model_version: str


class HybridModelService:
    """Lifecycle-managed model loader and predictor with zero fake/fallback scores."""

    def __init__(
        self,
        ml_artifact_dir: str | Path,
        dl_artifact_dir: str | Path,
    ) -> None:
        self.ml_artifact_dir = Path(ml_artifact_dir)
        self.dl_artifact_dir = Path(dl_artifact_dir)
        self.xgb_predictor = XGBoostFraudPredictor()
        self.gru_predictor = GRUAnomalyPredictor()
        self.load_errors: dict[str, str] = {}

    @property
    def is_ready(self) -> bool:
        return self.xgb_predictor.is_loaded and self.gru_predictor.is_loaded

    def load_all(self, raise_on_missing: bool = False) -> bool:
        """Load both XGBoost and GRU artifacts and verify feature schema version parity."""
        self.load_errors.clear()

        try:
            self.xgb_predictor.load_artifacts(self.ml_artifact_dir)
        except ModelArtifactError as exc:
            self.load_errors["xgboost"] = str(exc)
            logger.warning("XGBoost artifacts unavailable", extra={"error": str(exc)})

        try:
            self.gru_predictor.load_artifacts(self.dl_artifact_dir)
        except ModelArtifactError as exc:
            self.load_errors["gru_autoencoder"] = str(exc)
            logger.warning("GRU Autoencoder artifacts unavailable", extra={"error": str(exc)})

        if self.is_ready:
            xgb_ver = self.xgb_predictor.schema.version if self.xgb_predictor.schema else None
            gru_ver = self.gru_predictor.schema.version if self.gru_predictor.schema else None
            if xgb_ver != gru_ver:
                msg = (
                    f"Feature schema version mismatch between XGBoost ({xgb_ver}) "
                    f"and GRU Autoencoder ({gru_ver})."
                )
                self.load_errors["schema_parity"] = msg
                self.xgb_predictor.model = None
                self.gru_predictor.net = None
                logger.error(msg)

        if raise_on_missing and not self.is_ready:
            raise ModelArtifactError(f"Model service not ready: {self.load_errors}")

        return self.is_ready

    def status_dict(self) -> dict[str, str]:
        return {
            "xgboost": "loaded" if self.xgb_predictor.is_loaded else "not_loaded",
            "gru_autoencoder": "loaded" if self.gru_predictor.is_loaded else "not_loaded",
        }

    def get_model_version(self) -> str:
        if self.xgb_predictor.is_loaded:
            return str(self.xgb_predictor.metadata.get("model_version", "v1"))
        return "unloaded"

    def get_metadata(self) -> dict[str, Any]:
        return {
            "status": self.status_dict(),
            "xgboost": self.xgb_predictor.get_model_metadata(),
            "gru_autoencoder": self.gru_predictor.get_model_metadata(),
        }

    def predict_single(self, extracted: ExtractedTransactionFeatures) -> ModelScores:
        """Run both loaded models on a single extracted transaction feature payload."""
        if not self.is_ready:
            raise ModelArtifactError(
                "One or more model artifacts are not loaded. Refusing to return synthetic scores."
            )

        assert self.xgb_predictor.schema is not None
        if extracted.schema_version != self.xgb_predictor.schema.version:
            raise ModelArtifactError(
                f"Extracted feature schema version '{extracted.schema_version}' does not match "
                f"loaded model schema '{self.xgb_predictor.schema.version}'."
            )

        row_df = pd.DataFrame(
            [extracted.feature_vector],
            columns=list(self.xgb_predictor.schema.tabular_features),
        )
        fraud_score = float(self.xgb_predictor.predict(row_df)[0])

        seq_batch = extracted.sequence[None, :, :]
        mask_batch = extracted.sequence_mask[None, :]
        raw_error = float(self.gru_predictor.predict_raw_error(seq_batch, mask_batch)[0])
        anomaly_score = float(self.gru_predictor.predict(seq_batch, mask_batch)[0])

        return ModelScores(
            fraud_score=fraud_score,
            anomaly_score=anomaly_score,
            raw_reconstruction_error=raw_error,
            xgboost_threshold=float(self.xgb_predictor.threshold),
            anomaly_threshold=float(self.gru_predictor.raw_error_threshold),
            model_version=self.get_model_version(),
        )

    def explain_single(
        self,
        extracted: ExtractedTransactionFeatures,
        top_k: int = 5,
    ) -> list[FeatureContribution]:
        """Compute exact native TreeSHAP top-K feature contributions for XGBoost."""
        if not self.xgb_predictor.is_loaded:
            return []
        return explain_xgboost_single(self.xgb_predictor, extracted, top_k=top_k)
