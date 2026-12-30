"""XGBoost supervised fraud classifier with strict schema parity and artifact persistence."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost as xgb

from src.behavioral.schema import FeatureSchema, get_default_feature_schema
from src.common.config import MODEL_BUNDLE_VERSION
from src.models.base import BasePredictor, ModelArtifactError
from src.models.evaluation import evaluate_scores, select_threshold_on_validation


@dataclass(frozen=True)
class XGBoostTrainingConfig:
    """Baseline XGBoost hyperparameters."""

    n_estimators: int = 150
    max_depth: int = 5
    learning_rate: float = 0.05
    subsample: float = 0.8
    colsample_bytree: float = 0.8
    min_child_weight: float = 1.0
    reg_lambda: float = 1.0
    random_state: int = 42
    n_jobs: int = 4
    scale_pos_weight: float | None = None
    min_precision_floor: float | None = None


class XGBoostFraudPredictor(BasePredictor):
    """Wraps XGBoost training, validation threshold tuning, artifact I/O, and inference."""

    MODEL_FILENAME = "xgb_model.joblib"
    SCHEMA_FILENAME = "feature_schema.json"
    METADATA_FILENAME = "metadata.json"

    def __init__(self) -> None:
        self.model: xgb.XGBClassifier | None = None
        self.schema: FeatureSchema | None = None
        self.threshold: float = 0.5
        self.metadata: dict[str, Any] = {}

    @property
    def is_loaded(self) -> bool:
        return self.model is not None and self.schema is not None

    def fit(
        self,
        X_train: pd.DataFrame,
        y_train: np.ndarray,
        X_val: pd.DataFrame,
        y_val: np.ndarray,
        schema: FeatureSchema | None = None,
        config: XGBoostTrainingConfig | None = None,
        dataset_info: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Train XGBoost strictly on train split and select operating threshold on val split."""
        cfg = config or XGBoostTrainingConfig()
        active_schema = schema or get_default_feature_schema()
        active_schema.validate_tabular_columns(X_train.columns)
        active_schema.validate_tabular_columns(X_val.columns)

        y_tr = np.asarray(y_train, dtype=int).ravel()
        y_va = np.asarray(y_val, dtype=int).ravel()

        pos_count = int(np.sum(y_tr == 1))
        neg_count = int(np.sum(y_tr == 0))
        if pos_count == 0 or neg_count == 0:
            raise ValueError("Training target must contain both positive and negative classes.")

        spw = (
            float(cfg.scale_pos_weight)
            if cfg.scale_pos_weight is not None
            else float(neg_count / max(pos_count, 1))
        )

        model = xgb.XGBClassifier(
            n_estimators=cfg.n_estimators,
            max_depth=cfg.max_depth,
            learning_rate=cfg.learning_rate,
            subsample=cfg.subsample,
            colsample_bytree=cfg.colsample_bytree,
            min_child_weight=cfg.min_child_weight,
            reg_lambda=cfg.reg_lambda,
            scale_pos_weight=spw,
            objective="binary:logistic",
            eval_metric="aucpr",
            tree_method="hist",
            random_state=cfg.random_state,
            n_jobs=cfg.n_jobs,
        )
        model.fit(
            X_train.to_numpy(dtype=np.float32),
            y_tr,
            eval_set=[(X_val.to_numpy(dtype=np.float32), y_va)],
            verbose=False,
        )

        self.model = model
        self.schema = active_schema

        val_scores = self.predict(X_val)
        best_thr, val_metrics = select_threshold_on_validation(
            y_va, val_scores, min_precision=cfg.min_precision_floor
        )
        self.threshold = float(best_thr)

        train_scores = self.predict(X_train)
        train_metrics = evaluate_scores(y_tr, train_scores, self.threshold)

        self.metadata = {
            "model_name": "xgboost_fraud_classifier",
            "model_version": MODEL_BUNDLE_VERSION,
            "feature_schema_version": active_schema.version,
            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            "probability_calibrated": False,
            "scale_pos_weight": spw,
            "threshold": self.threshold,
            "threshold_selection_protocol": "validation_max_f1",
            "config": asdict(cfg),
            "train_metrics": train_metrics.to_dict(),
            "validation_metrics": val_metrics.to_dict(),
            "dataset_info": dataset_info or {},
            "library_versions": {
                "xgboost": xgb.__version__,
                "scikit_learn": sklearn.__version__,
                "numpy": np.__version__,
            },
        }
        return self.metadata

    def save_artifacts(self, artifact_dir: str | Path) -> Path:
        """Persist trained model, feature schema, and metadata to disk."""
        if not self.is_loaded or self.model is None or self.schema is None:
            raise ModelArtifactError("Cannot save XGBoost artifacts before training or loading.")

        out_dir = Path(artifact_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        joblib.dump(self.model, out_dir / self.MODEL_FILENAME)
        (out_dir / self.SCHEMA_FILENAME).write_text(
            json.dumps(self.schema.to_dict(), indent=2), encoding="utf-8"
        )
        (out_dir / self.METADATA_FILENAME).write_text(
            json.dumps(self.metadata, indent=2), encoding="utf-8"
        )
        return out_dir

    def load_artifacts(self, artifact_dir: str | Path) -> None:
        """Load persisted XGBoost model, schema, and threshold metadata."""
        in_dir = Path(artifact_dir)
        model_path = in_dir / self.MODEL_FILENAME
        schema_path = in_dir / self.SCHEMA_FILENAME
        meta_path = in_dir / self.METADATA_FILENAME

        missing = [p.name for p in (model_path, schema_path, meta_path) if not p.exists()]
        if missing:
            raise ModelArtifactError(
                f"Missing required XGBoost artifact files in '{in_dir}': {missing}"
            )

        try:
            self.model = joblib.load(model_path)
            self.schema = FeatureSchema.from_dict(
                json.loads(schema_path.read_text(encoding="utf-8"))
            )
            self.metadata = json.loads(meta_path.read_text(encoding="utf-8"))
            self.threshold = float(self.metadata["threshold"])
        except Exception as exc:
            self.model = None
            self.schema = None
            raise ModelArtifactError(f"Failed to load XGBoost artifacts: {exc}") from exc

    def predict(self, X: pd.DataFrame | np.ndarray) -> np.ndarray:
        """Return finite fraud scores in [0, 1] after validating feature schema/shape."""
        if not self.is_loaded or self.model is None or self.schema is None:
            raise ModelArtifactError("XGBoost model artifacts are not loaded.")

        if isinstance(X, pd.DataFrame):
            self.schema.validate_tabular_columns(X.columns)
            arr = X.to_numpy(dtype=np.float32)
        else:
            arr = np.asarray(X, dtype=np.float32)
            if arr.ndim == 1:
                arr = arr.reshape(1, -1)
            expected_cols = len(self.schema.tabular_features)
            if arr.ndim != 2 or arr.shape[1] != expected_cols:
                raise ValueError(
                    f"Invalid input shape {arr.shape}; expected (*, {expected_cols})."
                )

        if not np.all(np.isfinite(arr)):
            raise ValueError("Input feature matrix contains NaN or Inf values.")

        scores = self.model.predict_proba(arr)[:, 1].astype(np.float32)
        if not np.all(np.isfinite(scores)):
            raise RuntimeError("XGBoost produced non-finite scores.")
        return np.clip(scores, 0.0, 1.0)

    def get_model_metadata(self) -> dict[str, Any]:
        return dict(self.metadata)
