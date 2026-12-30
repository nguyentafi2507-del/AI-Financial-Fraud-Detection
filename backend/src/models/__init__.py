"""Baseline AI models, evaluation protocols, and hybrid inference service."""

from src.models.base import BasePredictor, ModelArtifactError
from src.models.evaluation import (
    ClassificationMetrics,
    compare_detectors,
    evaluate_scores,
    select_threshold_on_validation,
)
from src.models.gru_autoencoder import GRUAnomalyPredictor, GRUTrainingConfig
from src.models.inference import HybridModelService, ModelScores
from src.models.xgboost_model import XGBoostFraudPredictor, XGBoostTrainingConfig

__all__ = [
    "BasePredictor",
    "ClassificationMetrics",
    "GRUAnomalyPredictor",
    "GRUTrainingConfig",
    "HybridModelService",
    "ModelArtifactError",
    "ModelScores",
    "XGBoostFraudPredictor",
    "XGBoostTrainingConfig",
    "compare_detectors",
    "evaluate_scores",
    "select_threshold_on_validation",
]
