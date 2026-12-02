"""Gesture classifier facade.

Uses a trained scikit-learn model when `models/gesture_model.joblib` exists
(produced by `scripts/train_gesture_model.py` from samples you record),
otherwise falls back to the geometric rule classifier. Both return
(label, confidence, inference_ms).
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .landmarks import feature_vector, to_array
from .rules import RuleClassifier

log = logging.getLogger(__name__)


@dataclass
class Prediction:
    label: str
    confidence: float
    inference_ms: float
    backend: str


class ModelClassifier:
    name = "model"

    def __init__(self, path: Path):
        import joblib  # installed with scikit-learn

        bundle = joblib.load(path)
        self.pipeline = bundle["pipeline"]
        self.labels = list(bundle["labels"])
        self.meta = bundle.get("meta", {})

    def predict(self, pts: np.ndarray, handedness: str | None = None) -> tuple[str, float, dict]:
        feats = feature_vector(pts, handedness).reshape(1, -1)
        proba = self.pipeline.predict_proba(feats)[0]
        classes = list(self.pipeline.classes_)
        idx = int(np.argmax(proba))
        return classes[idx], float(proba[idx]), dict(zip(classes, map(float, proba)))


class GestureClassifier:
    def __init__(self, model_path: Path | None = None, backend: str = "auto"):
        self.impl = RuleClassifier()
        if backend in ("auto", "model") and model_path and Path(model_path).exists():
            try:
                self.impl = ModelClassifier(Path(model_path))
                log.info("Loaded trained gesture model from %s", model_path)
            except Exception:  # corrupt / incompatible model -> keep rules
                log.exception("Failed to load gesture model; using rule classifier")
        elif backend == "model":
            log.warning("GESTURE_BACKEND=model but %s not found; using rules", model_path)
        log.info("Gesture classifier backend: %s", self.impl.name)

    @property
    def backend(self) -> str:
        return self.impl.name

    def predict(self, landmarks, aspect: float = 1.0, handedness: str | None = None) -> Prediction:
        start = time.perf_counter()
        pts = to_array(landmarks, aspect)
        label, conf, _ = self.impl.predict(pts, handedness)
        elapsed = (time.perf_counter() - start) * 1000
        return Prediction(label, round(conf, 4), round(elapsed, 3), self.impl.name)
