"""Hand-landmark preprocessing shared by the rule classifier and the ML model.

Input is the 21 MediaPipe hand landmarks in normalized image coordinates
(x, y in [0, 1], y pointing down; z is relative depth on roughly the same
scale as x). The browser extracts them, so no video frame reaches the server.
"""
from __future__ import annotations

import numpy as np

NUM_LANDMARKS = 21
WRIST = 0
THUMB = (1, 2, 3, 4)  # CMC, MCP, IP, TIP
INDEX = (5, 6, 7, 8)  # MCP, PIP, DIP, TIP
MIDDLE = (9, 10, 11, 12)
RING = (13, 14, 15, 16)
PINKY = (17, 18, 19, 20)
FINGERS = (INDEX, MIDDLE, RING, PINKY)


class LandmarkError(ValueError):
    pass


def to_array(landmarks, aspect: float = 1.0) -> np.ndarray:
    """Validate the payload and return a (21, 3) float array with x scaled by the
    frame aspect ratio so that distances and angles are isotropic."""
    try:
        arr = np.asarray(landmarks, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise LandmarkError("landmarks must be numeric") from exc
    if arr.shape == (NUM_LANDMARKS, 2):
        arr = np.hstack([arr, np.zeros((NUM_LANDMARKS, 1))])
    if arr.shape != (NUM_LANDMARKS, 3):
        raise LandmarkError(f"expected 21x3 landmarks, got {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise LandmarkError("landmarks contain non-finite values")
    aspect = float(aspect) if aspect and 0.2 < float(aspect) < 5 else 1.0
    arr = arr.copy()
    arr[:, 0] *= aspect
    arr[:, 2] *= aspect  # MediaPipe z uses the same scale as image width
    return arr


def palm_size(pts: np.ndarray) -> float:
    size = float(np.linalg.norm(pts[MIDDLE[0]] - pts[WRIST]))
    if size < 1e-6:
        raise LandmarkError("degenerate hand (zero palm size)")
    return size


def _angle(v1: np.ndarray, v2: np.ndarray) -> float:
    """Unsigned angle in degrees between two vectors."""
    n = np.linalg.norm(v1) * np.linalg.norm(v2)
    if n < 1e-9:
        return 0.0
    return float(np.degrees(np.arccos(np.clip(np.dot(v1, v2) / n, -1.0, 1.0))))


def _ramp(value: float, low: float, high: float) -> float:
    """Linear map: value<=low -> 0, value>=high -> 1."""
    return float(np.clip((value - low) / (high - low), 0.0, 1.0))


def finger_extension(pts: np.ndarray) -> np.ndarray:
    """Return a soft extension score in [0, 1] for [thumb, index, middle, ring, pinky].

    Two cues are averaged for robustness:
      * total bend at the finger joints (straight finger ~0 deg, curled > 150 deg)
      * tip distance from the wrist relative to the knuckle distance
    """
    scores = []
    size = palm_size(pts)

    # Thumb: bend at MCP and IP, plus how far the tip sits from the index knuckle.
    cmc, mcp, ip, tip = (pts[i] for i in THUMB)
    bend = _angle(mcp - cmc, ip - mcp) + _angle(ip - mcp, tip - ip)
    straight = 1.0 - _ramp(bend, 30.0, 80.0)
    reach = _ramp(np.linalg.norm(tip - pts[INDEX[0]]) / size, 0.45, 0.8)
    scores.append(0.4 * straight + 0.6 * reach)

    for mcp_i, pip_i, dip_i, tip_i in FINGERS:
        mcp, pip_, dip, tip = pts[mcp_i], pts[pip_i], pts[dip_i], pts[tip_i]
        bend = _angle(pip_ - mcp, dip - pip_) + _angle(dip - pip_, tip - dip)
        straight = 1.0 - _ramp(bend, 40.0, 130.0)
        ratio = np.linalg.norm(tip - pts[WRIST]) / max(np.linalg.norm(mcp - pts[WRIST]), 1e-9)
        reach = _ramp(ratio, 1.15, 1.7)
        scores.append(0.5 * straight + 0.5 * reach)
    return np.array(scores)


def normalized(pts: np.ndarray, handedness: str | None = None) -> np.ndarray:
    """Translate to the wrist, scale by palm size and mirror left hands so that
    left and right hands share one feature space. Returns shape (21, 3)."""
    out = (pts - pts[WRIST]) / palm_size(pts)
    if handedness and handedness.lower().startswith("l"):
        out[:, 0] *= -1
    return out


def feature_vector(pts: np.ndarray, handedness: str | None = None) -> np.ndarray:
    """Features for the ML model: 63 normalized coordinates + 5 extension scores
    + thumb-index pinch distance."""
    norm = normalized(pts, handedness)
    pinch = np.linalg.norm(pts[THUMB[3]] - pts[INDEX[3]]) / palm_size(pts)
    return np.concatenate([norm.ravel(), finger_extension(pts), [pinch]])


FEATURE_SIZE = NUM_LANDMARKS * 3 + 5 + 1
