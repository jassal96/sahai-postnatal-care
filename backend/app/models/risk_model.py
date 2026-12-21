"""Local maternal vital-sign classifier. Not a validated clinical device."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np

FEATURE_ORDER = [
    "age",
    "systolic_bp",
    "diastolic_bp",
    "blood_sugar",
    "body_temperature",
    "heart_rate",
]

FEATURE_LABELS = {
    "age": "age",
    "systolic_bp": "systolic blood pressure",
    "diastolic_bp": "diastolic blood pressure",
    "blood_sugar": "blood sugar",
    "body_temperature": "body temperature",
    "heart_rate": "heart rate",
}

MODEL_VERSION = "xgb-v1-demo"


class RiskModelBundle:
    def __init__(self, path: Path):
        self.path = path
        self.bundle = None
        self.load()

    def load(self) -> None:
        if self.path.exists():
            self.bundle = joblib.load(self.path)
        else:
            self.bundle = None

    @property
    def ready(self) -> bool:
        return self.bundle is not None

    @property
    def version(self) -> str:
        if not self.bundle:
            return "unavailable"
        return self.bundle.get("version", MODEL_VERSION)

    def predict(self, features: dict) -> dict:
        if not self.ready:
            raise RuntimeError("Risk model artifact is missing. Train with scripts/train_risk_model.py")
        x = np.array([[features[k] for k in FEATURE_ORDER]], dtype=float)
        clf = self.bundle["model"]
        classes = list(self.bundle["classes"])
        proba = clf.predict_proba(x)[0]
        idx = int(np.argmax(proba))
        return {
            "risk_level": str(classes[idx]),
            "confidence": float(proba[idx]),
            "probabilities": {str(c): float(p) for c, p in zip(classes, proba)},
            "vector": x,
            "model": clf,
            "model_version": self.version,
        }


_bundle: RiskModelBundle | None = None


def get_risk_model() -> RiskModelBundle:
    global _bundle
    if _bundle is None or not _bundle.ready:
        from app.config import get_settings

        _bundle = RiskModelBundle(get_settings().resolved_model_path)
    return _bundle
