"""Synthetic MediaPipe-style hand landmarks for unit tests.

This is a simple kinematic model (straight vs curled fingers) used only to
check classifier logic. It is NOT evaluation data and says nothing about
real-world accuracy.
"""
import numpy as np

WRIST = np.array([0.5, 0.8, 0.0])
MCPS = {  # index, middle, ring, pinky knuckles
    1: np.array([0.44, 0.60, 0.0]),
    2: np.array([0.50, 0.58, 0.0]),
    3: np.array([0.56, 0.60, 0.0]),
    4: np.array([0.61, 0.63, 0.0]),
}
SEGMENTS = {1: (0.08, 0.05, 0.04), 2: (0.09, 0.055, 0.045), 3: (0.085, 0.05, 0.04), 4: (0.065, 0.04, 0.035)}
FAN = {1: -0.08, 2: 0.0, 3: 0.08, 4: 0.16}  # small sideways spread when extended
CURL_ANGLES = (70.0, 160.0, 220.0)  # cumulative segment angles from "up", degrees

THUMB_CMC = np.array([0.43, 0.75, 0.0])
THUMB_EXTENDED = [np.array(p) for p in ([0.376, 0.724, 0.0], [0.331, 0.702, 0.0], [0.295, 0.685, 0.0])]
THUMB_TUCKED = [np.array(p) for p in ([0.46, 0.70, -0.02], [0.49, 0.66, -0.05], [0.53, 0.68, -0.07])]


def _finger(i: int, extended: bool) -> list[np.ndarray]:
    pts, cur = [], MCPS[i].copy()
    pts.append(cur.copy())
    for k, length in enumerate(SEGMENTS[i]):
        if extended:
            d = np.array([FAN[i], -1.0, 0.0])
        else:
            phi = np.radians(CURL_ANGLES[k])
            d = np.array([0.0, -np.cos(phi), -np.sin(phi)])
        cur = cur + length * d / np.linalg.norm(d)
        pts.append(cur.copy())
    return pts


def make_hand(thumb: bool, index: bool, middle: bool, ring: bool, pinky: bool) -> np.ndarray:
    pts = [WRIST, THUMB_CMC] + (THUMB_EXTENDED if thumb else THUMB_TUCKED)
    for i, ext in zip((1, 2, 3, 4), (index, middle, ring, pinky)):
        pts += _finger(i, ext)
    return np.array(pts)


def ok_sign() -> np.ndarray:
    """Middle/ring/pinky extended, index half-curled, thumb tip touching index tip."""
    pts = make_hand(False, False, True, True, True)
    idx = [MCPS[1].copy()]
    cur = MCPS[1].copy()
    for k, length in enumerate(SEGMENTS[1]):
        phi = np.radians((35.0, 80.0, 125.0)[k])
        d = np.array([-0.35, -np.cos(phi), -np.sin(phi)])
        cur = cur + length * d / np.linalg.norm(d)
        idx.append(cur.copy())
    pts[5:9] = idx
    tip = idx[-1] + np.array([-0.01, 0.005, 0.0])
    cmc = THUMB_CMC
    pts[2] = cmc + (tip - cmc) * 0.4 + np.array([-0.03, 0.0, 0.0])
    pts[3] = cmc + (tip - cmc) * 0.75 + np.array([-0.025, 0.0, 0.0])
    pts[4] = tip
    return pts


def rotate(pts: np.ndarray, degrees: float) -> np.ndarray:
    """Rotate in the image plane around the wrist (positive = counter-clockwise on screen)."""
    t = np.radians(degrees)
    rot = np.array([[np.cos(t), np.sin(t), 0], [-np.sin(t), np.cos(t), 0], [0, 0, 1]])
    return (pts - pts[0]) @ rot.T + pts[0]


def thumbs(direction: str) -> np.ndarray:
    """Fist with thumb extended; rotated so the thumb points up or down."""
    pts = make_hand(True, False, False, False, False)
    vec = pts[4] - pts[2]
    current = np.degrees(np.arctan2(-vec[1], vec[0]))  # screen angle, y up
    target = 90.0 if direction == "up" else -90.0
    return rotate(pts, target - current)
