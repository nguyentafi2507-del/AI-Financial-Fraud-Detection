"""XGBoost supervised fraud classifier with strict schema parity and artifact persistence."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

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
    """Enhanced XGBoost hyperparameters with regularization and early stopping."""

    n_estimators: int = 300
    max_depth: int = 6
    learning_rate: float = 0.05
    subsample: float = 0.8
    colsample_bytree: float = 0.8
    min_child_weight: float = 5.0
    reg_alpha: float = 0.1
    reg_lambda: float = 2.0
    early_stopping_rounds: int | None = 30
    max_scale_pos_weight: float = 100.0
    device: str = "auto"
    random_state: int = 42
    n_jobs: int = 4
    scale_pos_weight: float | None = None
    min_precision_floor: float | None = None


def _resolve_xgb_device(requested: str) -> str:
    """Resolve 'auto' to 'cuda' if a CUDA GPU is available and usable, otherwise 'cpu'."""
    req = str(requested).strip().lower()
    if req in {"cpu", "cuda", "gpu"}:
        return "cuda" if req == "gpu" else req
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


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
        progress_callback: Callable[[int, int, float | None], None] | None = None,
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

        raw_ratio = float(neg_count / max(pos_count, 1))
        spw = (
            float(cfg.scale_pos_weight)
            if cfg.scale_pos_weight is not None
            else float(min(raw_ratio, cfg.max_scale_pos_weight))
        )

        use_early_stopping = (
            cfg.early_stopping_rounds is not None
            and cfg.early_stopping_rounds > 0
            and int(np.sum(y_va == 1)) > 0
            and int(np.sum(y_va == 0)) > 0
            and cfg.n_estimators > cfg.early_stopping_rounds
        )

        callbacks: list[xgb.callback.TrainingCallback] = []
        if progress_callback is not None:
            total_rounds = int(cfg.n_estimators)

            class _ProgressCallback(xgb.callback.TrainingCallback):
                def after_iteration(
                    self,
                    model: xgb.Booster,
                    epoch: int,
                    evals_log: dict[str, dict[str, list[float]]],
                ) -> bool:
                    val_score: float | None = None
                    val_dict = evals_log.get("validation_0", {})
                    if "aucpr" in val_dict and val_dict["aucpr"]:
                        raw_v = val_dict["aucpr"][-1]
                        val_score = float(raw_v[0] if isinstance(raw_v, tuple) else raw_v)
                    progress_callback(epoch + 1, total_rounds, val_score)
                    return False

            callbacks.append(_ProgressCallback())

        resolved_device = _resolve_xgb_device(cfg.device)

        def _build_and_fit(target_device: str) -> xgb.XGBClassifier:
            est = xgb.XGBClassifier(
                n_estimators=cfg.n_estimators,
                max_depth=cfg.max_depth,
                learning_rate=cfg.learning_rate,
                subsample=cfg.subsample,
                colsample_bytree=cfg.colsample_bytree,
                min_child_weight=cfg.min_child_weight,
                reg_alpha=cfg.reg_alpha,
                reg_lambda=cfg.reg_lambda,
                scale_pos_weight=spw,
                objective="binary:logistic",
                eval_metric="aucpr",
                early_stopping_rounds=cfg.early_stopping_rounds if use_early_stopping else None,
                callbacks=callbacks if callbacks else None,
                tree_method="hist",
                device=target_device,
                random_state=cfg.random_state,
                n_jobs=cfg.n_jobs,
            )
            est.fit(
                X_train.to_numpy(dtype=np.float32),
                y_tr,
                eval_set=[(X_val.to_numpy(dtype=np.float32), y_va)],
                verbose=False,
            )
            return est

        try:
            model = _build_and_fit(resolved_device)
        except Exception:
            if resolved_device != "cpu":
                resolved_device = "cpu"
                model = _build_and_fit("cpu")
            else:
                raise
        # Clear transient training callbacks before saving/pickling the estimator
        model.callbacks = None
        # Switch estimator to CPU for fast zero-warning inference on NumPy arrays
        if resolved_device != "cpu" and hasattr(model, "set_params"):
            model.set_params(device="cpu")

        self.model = model
        self.schema = active_schema

        val_scores = self.predict(X_val)
        best_thr, val_metrics = select_threshold_on_validation(
            y_va, val_scores, min_precision=cfg.min_precision_floor
        )
        self.threshold = float(best_thr)

        train_scores = self.predict(X_train)
        train_metrics = evaluate_scores(y_tr, train_scores, self.threshold)

        booster = model.get_booster()
        raw_gain = booster.get_score(importance_type="gain")
        feature_importances: dict[str, float] = {}
        for idx, feat_name in enumerate(active_schema.tabular_features):
            val = raw_gain.get(f"f{idx}", 0.0)
            if val > 0.0:
                feature_importances[feat_name] = round(float(val), 4)
        top_importances = dict(
            sorted(feature_importances.items(), key=lambda kv: kv[1], reverse=True)[:15]
        )

        self.metadata = {
            "model_name": "xgboost_fraud_classifier",
            "model_version": MODEL_BUNDLE_VERSION,
            "feature_schema_version": active_schema.version,
            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            "device": resolved_device,
            "probability_calibrated": False,
            "scale_pos_weight": spw,
            "raw_class_imbalance_ratio": round(raw_ratio, 3),
            "best_iteration": int(getattr(model, "best_iteration", cfg.n_estimators - 1)),
            "threshold": self.threshold,
            "threshold_selection_protocol": "validation_max_f1",
            "top_feature_importances_gain": top_importances,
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
            # Run inference on CPU NumPy arrays cleanly across both GPU hosts and CPU Docker containers
            if self.model is not None and hasattr(self.model, "set_params"):
                self.model.set_params(device="cpu")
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
