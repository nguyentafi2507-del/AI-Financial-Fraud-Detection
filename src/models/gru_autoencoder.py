"""PyTorch GRU Sequence Autoencoder for behavioral anomaly detection.

Design guarantees:
- Trained strictly on normal (`is_fraud == 0`) training sequences.
- Continuous feature scaler fit ONLY on valid (unpadded) training normal steps.
- Masked reconstruction error separates continuous channels from one-hot categorical
  channels with an explicit documented weighting (`continuous_loss_weight`).
- Raw reconstruction error is mapped monotonically into [0, 1] `anomaly_score` using
  validation-derived threshold and spread saved in the artifact metadata.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import torch
from sklearn.preprocessing import StandardScaler
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from src.behavioral.schema import (
    CATEGORICAL_SEQUENCE_INDICES,
    CONTINUOUS_SEQUENCE_INDICES,
    FeatureSchema,
    get_default_feature_schema,
)
from src.common.config import MODEL_BUNDLE_VERSION
from src.models.base import BasePredictor, ModelArtifactError
from src.models.evaluation import evaluate_scores, select_threshold_on_validation


@dataclass(frozen=True)
class GRUTrainingConfig:
    """Hyperparameters for baseline GRU Autoencoder."""

    hidden_dim: int = 32
    latent_dim: int = 16
    num_layers: int = 1
    epochs: int = 15
    batch_size: int = 128
    learning_rate: float = 1e-3
    weight_decay: float = 1e-5
    continuous_loss_weight: float = 0.70
    fallback_normal_percentile: float = 95.0
    random_state: int = 42


class GRUSequenceAutoencoderNet(nn.Module):
    """Sequence-to-sequence GRU Autoencoder reconstructing left-padded transaction windows."""

    def __init__(
        self,
        input_dim: int,
        hidden_dim: int = 32,
        latent_dim: int = 16,
        num_layers: int = 1,
    ) -> None:
        super().__init__()
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.latent_dim = latent_dim
        self.num_layers = num_layers

        self.encoder = nn.GRU(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
        )
        self.to_latent = nn.Linear(hidden_dim, latent_dim)
        self.decoder = nn.GRU(
            input_size=latent_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
        )
        self.output_head = nn.Linear(hidden_dim, input_dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # Left-padded sequence: final timestep is always the current transaction (valid)
        _, h_n = self.encoder(x)
        top_hidden = h_n[-1]  # (batch, hidden_dim)
        latent = torch.tanh(self.to_latent(top_hidden))  # (batch, latent_dim)
        seq_len = x.size(1)
        repeated = latent.unsqueeze(1).expand(-1, seq_len, -1)
        dec_out, _ = self.decoder(repeated)
        return self.output_head(dec_out)


class GRUAnomalyPredictor(BasePredictor):
    """Training, persistence, and standalone inference wrapper for GRU Autoencoder."""

    WEIGHTS_FILENAME = "gru_weights.pt"
    SCALER_FILENAME = "sequence_scaler.joblib"
    SCHEMA_FILENAME = "feature_schema.json"
    METADATA_FILENAME = "metadata.json"

    def __init__(self, device: str | None = None) -> None:
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.net: GRUSequenceAutoencoderNet | None = None
        self.scaler: StandardScaler | None = None
        self.schema: FeatureSchema | None = None
        self.raw_error_threshold: float = 1.0
        self.error_scale: float = 0.5
        self.continuous_loss_weight: float = 0.70
        self.metadata: dict[str, Any] = {}

    @property
    def is_loaded(self) -> bool:
        return self.net is not None and self.scaler is not None and self.schema is not None

    def _fit_scaler(
        self,
        normal_sequences: np.ndarray,
        normal_masks: np.ndarray,
        cont_indices: tuple[int, ...],
    ) -> StandardScaler:
        valid_steps = normal_sequences[normal_masks > 0.5][:, cont_indices]
        if valid_steps.size == 0:
            raise ValueError("No valid unpadded steps found in normal training sequences.")
        scaler = StandardScaler()
        scaler.fit(valid_steps)
        # Guard against zero-variance continuous features
        scaler.scale_ = np.where(scaler.scale_ < 1e-6, 1.0, scaler.scale_)
        return scaler

    def _transform_sequences(
        self,
        sequences: np.ndarray,
        masks: np.ndarray,
    ) -> np.ndarray:
        assert self.scaler is not None and self.schema is not None
        cont_idx = self.schema.continuous_sequence_indices
        transformed = sequences.astype(np.float32, copy=True)
        n, seq_len, _ = transformed.shape

        flat_cont = transformed[:, :, cont_idx].reshape(-1, len(cont_idx))
        scaled_cont = self.scaler.transform(flat_cont).reshape(n, seq_len, len(cont_idx))
        transformed[:, :, cont_idx] = scaled_cont.astype(np.float32)

        # Keep padded positions strictly at 0.0
        transformed *= masks[:, :, None].astype(np.float32)
        return transformed

    def _compute_masked_loss_per_sample(
        self,
        recon: torch.Tensor,
        target: torch.Tensor,
        mask: torch.Tensor,
        cont_idx: tuple[int, ...],
        cat_idx: tuple[int, ...],
        cont_weight: float,
    ) -> torch.Tensor:
        sq_err = (recon - target) ** 2  # (B, T, F)
        mask_expanded = mask.unsqueeze(-1)  # (B, T, 1)
        valid_steps = torch.clamp(mask.sum(dim=1), min=1.0)  # (B,)

        cont_err = (sq_err[:, :, list(cont_idx)] * mask_expanded).mean(dim=2).sum(dim=1) / valid_steps
        cat_err = (sq_err[:, :, list(cat_idx)] * mask_expanded).mean(dim=2).sum(dim=1) / valid_steps
        return cont_weight * cont_err + (1.0 - cont_weight) * cat_err

    def fit(
        self,
        train_sequences: np.ndarray,
        train_masks: np.ndarray,
        y_train: np.ndarray,
        val_sequences: np.ndarray,
        val_masks: np.ndarray,
        y_val: np.ndarray,
        schema: FeatureSchema | None = None,
        config: GRUTrainingConfig | None = None,
        dataset_info: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Train GRU Autoencoder on normal training sequences and calibrate threshold on val."""
        cfg = config or GRUTrainingConfig()
        active_schema = schema or get_default_feature_schema(
            sequence_length=int(train_sequences.shape[1])
        )
        active_schema.validate_sequence_shape(train_sequences.shape)
        active_schema.validate_sequence_shape(val_sequences.shape)

        torch.manual_seed(cfg.random_state)
        np.random.seed(cfg.random_state)

        y_tr = np.asarray(y_train, dtype=int).ravel()
        y_va = np.asarray(y_val, dtype=int).ravel()

        normal_mask_tr = y_tr == 0
        if not np.any(normal_mask_tr):
            raise ValueError("Training set contains no normal (is_fraud == 0) sequences.")

        normal_seqs = train_sequences[normal_mask_tr]
        normal_masks = train_masks[normal_mask_tr]

        self.schema = active_schema
        self.continuous_loss_weight = float(cfg.continuous_loss_weight)
        self.scaler = self._fit_scaler(
            normal_seqs, normal_masks, active_schema.continuous_sequence_indices
        )

        scaled_train = self._transform_sequences(normal_seqs, normal_masks)

        input_dim = len(active_schema.sequence_features)
        self.net = GRUSequenceAutoencoderNet(
            input_dim=input_dim,
            hidden_dim=cfg.hidden_dim,
            latent_dim=cfg.latent_dim,
            num_layers=cfg.num_layers,
        ).to(self.device)

        dataset = TensorDataset(
            torch.from_numpy(scaled_train),
            torch.from_numpy(normal_masks.astype(np.float32)),
        )
        loader = DataLoader(dataset, batch_size=cfg.batch_size, shuffle=True)
        optimizer = torch.optim.Adam(
            self.net.parameters(), lr=cfg.learning_rate, weight_decay=cfg.weight_decay
        )

        epoch_losses: list[float] = []
        self.net.train()
        for _ in range(cfg.epochs):
            running = 0.0
            total_samples = 0
            for batch_x, batch_m in loader:
                batch_x = batch_x.to(self.device)
                batch_m = batch_m.to(self.device)
                optimizer.zero_grad()
                recon = self.net(batch_x)
                per_sample = self._compute_masked_loss_per_sample(
                    recon=recon,
                    target=batch_x,
                    mask=batch_m,
                    cont_idx=active_schema.continuous_sequence_indices,
                    cat_idx=active_schema.categorical_sequence_indices,
                    cont_weight=self.continuous_loss_weight,
                )
                loss = per_sample.mean()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.net.parameters(), max_norm=5.0)
                optimizer.step()
                running += float(loss.item()) * len(batch_x)
                total_samples += len(batch_x)
            epoch_losses.append(running / max(total_samples, 1))

        # Calibrate anomaly normalization & threshold on validation split
        val_raw_errors = self.predict_raw_error(val_sequences, val_masks)
        val_normal_errors = val_raw_errors[y_va == 0] if np.any(y_va == 0) else val_raw_errors

        q75, q25 = np.percentile(val_normal_errors, [75, 25])
        normal_iqr = float(q75 - q25)
        normal_std = float(np.std(val_normal_errors))
        normal_p95 = float(np.percentile(val_normal_errors, cfg.fallback_normal_percentile))

        if np.any(y_va == 1) and np.any(y_va == 0):
            best_raw_thr, _ = select_threshold_on_validation(y_va, val_raw_errors)
            protocol = "validation_max_f1_on_reconstruction_error"
        else:
            best_raw_thr = normal_p95
            protocol = f"validation_normal_p{int(cfg.fallback_normal_percentile)}"

        self.raw_error_threshold = float(best_raw_thr)
        self.error_scale = float(max(normal_iqr, normal_std * 0.5, 0.05))

        val_norm_scores = self._normalize_errors(val_raw_errors)
        # By construction raw_error == raw_error_threshold maps to normalized score 0.5
        val_metrics = evaluate_scores(y_va, val_norm_scores, threshold=0.5)

        self.metadata = {
            "model_name": "gru_sequence_autoencoder",
            "model_version": MODEL_BUNDLE_VERSION,
            "feature_schema_version": active_schema.version,
            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            "sequence_length": active_schema.sequence_length,
            "input_dim": input_dim,
            "architecture": {
                "hidden_dim": cfg.hidden_dim,
                "latent_dim": cfg.latent_dim,
                "num_layers": cfg.num_layers,
            },
            "reconstruction_error_definition": (
                f"{self.continuous_loss_weight:.2f} * masked_continuous_mse + "
                f"{1.0 - self.continuous_loss_weight:.2f} * masked_categorical_mse"
            ),
            "continuous_loss_weight": self.continuous_loss_weight,
            "raw_error_threshold": self.raw_error_threshold,
            "normalized_score_threshold": 0.5,
            "error_scale": self.error_scale,
            "threshold_selection_protocol": protocol,
            "val_normal_error_stats": {
                "median": float(np.median(val_normal_errors)),
                "p95": normal_p95,
                "p99": float(np.percentile(val_normal_errors, 99)),
                "iqr": normal_iqr,
                "std": normal_std,
            },
            "training_loss_history": [round(x, 6) for x in epoch_losses],
            "normal_train_sequences": int(len(normal_seqs)),
            "validation_metrics_reference_vs_fraud_label": val_metrics.to_dict(),
            "config": asdict(cfg),
            "dataset_info": dataset_info or {},
            "library_versions": {
                "torch": torch.__version__,
                "numpy": np.__version__,
            },
        }
        return self.metadata

    def _normalize_errors(self, raw_errors: np.ndarray) -> np.ndarray:
        """Map non-negative raw reconstruction error monotonically into (0, 1)."""
        z = np.clip((raw_errors - self.raw_error_threshold) / max(self.error_scale, 1e-6), -20.0, 20.0)
        return (1.0 / (1.0 + np.exp(-z))).astype(np.float32)

    def predict_raw_error(
        self,
        sequences: np.ndarray,
        masks: np.ndarray,
        batch_size: int = 512,
    ) -> np.ndarray:
        """Compute masked weighted reconstruction error per sequence."""
        if not self.is_loaded or self.net is None or self.schema is None:
            raise ModelArtifactError("GRU Autoencoder artifacts are not loaded.")

        seqs = np.asarray(sequences, dtype=np.float32)
        msks = np.asarray(masks, dtype=np.float32)
        if seqs.ndim == 2:
            seqs = seqs[None, :, :]
        if msks.ndim == 1:
            msks = msks[None, :]

        self.schema.validate_sequence_shape(seqs.shape)
        if msks.shape != (seqs.shape[0], seqs.shape[1]):
            raise ValueError(
                f"Mask shape {msks.shape} does not match sequence shape {seqs.shape[:2]}."
            )
        if not np.all(np.isfinite(seqs)) or not np.all(np.isfinite(msks)):
            raise ValueError("Sequence inputs or masks contain NaN or Inf values.")

        scaled = self._transform_sequences(seqs, msks)
        self.net.eval()

        outputs: list[np.ndarray] = []
        with torch.no_grad():
            for start in range(0, len(scaled), batch_size):
                bx = torch.from_numpy(scaled[start : start + batch_size]).to(self.device)
                bm = torch.from_numpy(msks[start : start + batch_size]).to(self.device)
                recon = self.net(bx)
                err = self._compute_masked_loss_per_sample(
                    recon=recon,
                    target=bx,
                    mask=bm,
                    cont_idx=self.schema.continuous_sequence_indices,
                    cat_idx=self.schema.categorical_sequence_indices,
                    cont_weight=self.continuous_loss_weight,
                )
                outputs.append(err.cpu().numpy().astype(np.float32))

        raw = np.concatenate(outputs, axis=0) if outputs else np.zeros((0,), dtype=np.float32)
        if not np.all(np.isfinite(raw)):
            raise RuntimeError("GRU Autoencoder produced non-finite reconstruction errors.")
        return raw

    def predict(
        self,
        sequences: np.ndarray,
        masks: np.ndarray,
        batch_size: int = 512,
    ) -> np.ndarray:
        """Return normalized anomaly scores in [0, 1]."""
        raw = self.predict_raw_error(sequences, masks, batch_size=batch_size)
        return np.clip(self._normalize_errors(raw), 0.0, 1.0)

    def save_artifacts(self, artifact_dir: str | Path) -> Path:
        """Persist PyTorch state_dict, sequence scaler, feature schema, and metadata."""
        if not self.is_loaded or self.net is None or self.scaler is None or self.schema is None:
            raise ModelArtifactError("Cannot save GRU artifacts before training or loading.")

        out_dir = Path(artifact_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        torch.save(self.net.state_dict(), out_dir / self.WEIGHTS_FILENAME)
        joblib.dump(self.scaler, out_dir / self.SCALER_FILENAME)
        (out_dir / self.SCHEMA_FILENAME).write_text(
            json.dumps(self.schema.to_dict(), indent=2), encoding="utf-8"
        )
        (out_dir / self.METADATA_FILENAME).write_text(
            json.dumps(self.metadata, indent=2), encoding="utf-8"
        )
        return out_dir

    def load_artifacts(self, artifact_dir: str | Path) -> None:
        """Load persisted PyTorch weights, sequence scaler, feature schema, and thresholds."""
        in_dir = Path(artifact_dir)
        weights_path = in_dir / self.WEIGHTS_FILENAME
        scaler_path = in_dir / self.SCALER_FILENAME
        schema_path = in_dir / self.SCHEMA_FILENAME
        meta_path = in_dir / self.METADATA_FILENAME

        missing = [
            p.name
            for p in (weights_path, scaler_path, schema_path, meta_path)
            if not p.exists()
        ]
        if missing:
            raise ModelArtifactError(
                f"Missing required GRU Autoencoder artifact files in '{in_dir}': {missing}"
            )

        try:
            self.schema = FeatureSchema.from_dict(
                json.loads(schema_path.read_text(encoding="utf-8"))
            )
            self.metadata = json.loads(meta_path.read_text(encoding="utf-8"))
            self.scaler = joblib.load(scaler_path)

            arch = self.metadata["architecture"]
            self.net = GRUSequenceAutoencoderNet(
                input_dim=len(self.schema.sequence_features),
                hidden_dim=int(arch["hidden_dim"]),
                latent_dim=int(arch["latent_dim"]),
                num_layers=int(arch["num_layers"]),
            ).to(self.device)
            state_dict = torch.load(weights_path, map_location=self.device, weights_only=True)
            self.net.load_state_dict(state_dict)
            self.net.eval()

            self.raw_error_threshold = float(self.metadata["raw_error_threshold"])
            self.error_scale = float(self.metadata["error_scale"])
            self.continuous_loss_weight = float(
                self.metadata.get("continuous_loss_weight", 0.70)
            )
        except Exception as exc:
            self.net = None
            self.scaler = None
            self.schema = None
            raise ModelArtifactError(f"Failed to load GRU artifacts: {exc}") from exc

    def get_model_metadata(self) -> dict[str, Any]:
        return dict(self.metadata)
