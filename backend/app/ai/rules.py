"""Geometric (rule-based) gesture classifier over MediaPipe landmarks.

Each gesture is a template of expected finger states plus optional geometric
constraints (thumb direction, thumb-index pinch). Every template gets a score
in [0, 1]; the best one wins. The returned confidence is a heuristic score,
not a calibrated probability, and is penalised when two templates are close.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from .landmarks import INDEX, THUMB, _ramp, finger_extension, palm_size

# Expected state per finger: 1 = extended, 0 = curled, None = ignored.
Pattern = tuple  # (thumb, index, middle, ring, pinky)
Constraint = Callable[[np.ndarray, np.ndarray], float]

FINGER_WEIGHTS = np.array([0.7, 1.0, 1.0, 1.0, 1.0])  # thumb is the noisiest


def _thumb_vertical(pts: np.ndarray) -> float:
    """+1 when the thumb points straight up in the image, -1 straight down."""
    vec = pts[THUMB[3]] - pts[THUMB[1]]
    norm = np.linalg.norm(vec[:2])
    return 0.0 if norm < 1e-9 else float(-vec[1] / norm)  # image y grows downward


def thumb_up(pts, ext) -> float:
    return _ramp(_thumb_vertical(pts), 0.3, 0.7)


def thumb_down(pts, ext) -> float:
    return _ramp(-_thumb_vertical(pts), 0.3, 0.7)


def _pinch(pts) -> float:
    return float(np.linalg.norm(pts[THUMB[3]] - pts[INDEX[3]]) / palm_size(pts))


def pinched(pts, ext) -> float:
    return 1.0 - _ramp(_pinch(pts), 0.15, 0.35)


def not_pinched(pts, ext) -> float:
    return _ramp(_pinch(pts), 0.25, 0.45)


@dataclass(frozen=True)
class Template:
    label: str
    pattern: Pattern
    constraints: tuple[Constraint, ...] = field(default_factory=tuple)


TEMPLATES: tuple[Template, ...] = (
    Template("OPEN_PALM", (1, 1, 1, 1, 1), (not_pinched,)),
    Template("FIST", (0, 0, 0, 0, 0)),
    Template("THUMBS_UP", (1, 0, 0, 0, 0), (thumb_up,)),
    Template("THUMBS_DOWN", (1, 0, 0, 0, 0), (thumb_down,)),
    Template("POINT", (None, 1, 0, 0, 0)),
    Template("VICTORY", (None, 1, 1, 0, 0)),
    Template("I_LOVE_YOU", (1, 1, 0, 0, 1)),
    Template("CALL_ME", (1, 0, 0, 0, 1)),
    Template("OK", (None, None, 1, 1, 1), (pinched,)),
)


def _pattern_score(pattern: Pattern, ext: np.ndarray) -> float:
    total, weight = 0.0, 0.0
    for expected, value, w in zip(pattern, ext, FINGER_WEIGHTS):
        if expected is None:
            continue
        total += w * (value if expected == 1 else 1.0 - value)
        weight += w
    return total / weight


def score_all(pts: np.ndarray) -> dict[str, float]:
    ext = finger_extension(pts)
    scores = {}
    for t in TEMPLATES:
        s = _pattern_score(t.pattern, ext)
        for c in t.constraints:
            s *= c(pts, ext)
        scores[t.label] = float(s)
    return scores


class RuleClassifier:
    name = "rules"

    def predict(self, pts: np.ndarray, handedness: str | None = None) -> tuple[str, float, dict]:
        scores = score_all(pts)
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        (best, s1), (_, s2) = ranked[0], ranked[1]
        # Ambiguity penalty: full confidence only with a margin >= 0.15.
        confidence = s1 * float(np.clip(0.5 + (s1 - s2) / 0.3, 0.0, 1.0))
        return best, confidence, scores
