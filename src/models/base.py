"""Abstract predictor contract and artifact exceptions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class ModelArtifactError(RuntimeError):
    """Raised when model artifacts are missing, corrupted, or schema-incompatible."""


class BasePredictor(ABC):
    """Unified inference contract shared by supervised and anomaly models."""

    @abstractmethod
    def load_artifacts(self, artifact_dir: str | Path) -> None:
        """Load persisted model weights, preprocessors, feature schema, and thresholds."""

    @abstractmethod
    def predict(self, *args: Any, **kwargs: Any) -> Any:
        """Run deterministic inference on validated inputs."""

    @abstractmethod
    def get_model_metadata(self) -> dict[str, Any]:
        """Return version, schema, threshold, and provenance metadata."""
