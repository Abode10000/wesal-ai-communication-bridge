"""Measure server-side gesture classification latency (CPU time per frame).

This times only the Python classifier (validation + features + scoring), not
MediaPipe in the browser or network transfer. Input frames are synthetic hand
poses with small noise, used only as timing inputs.

Usage (from backend/): python -m scripts.benchmark_inference --frames 5000
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path

import numpy as np

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tests"))

from app.ai.classifier import GestureClassifier  # noqa: E402
from handgen import make_hand, ok_sign, thumbs  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=5000)
    ap.add_argument("--model", type=Path, default=BACKEND / "models" / "gesture_model.joblib")
    args = ap.parse_args(argv)

    rng = np.random.default_rng(0)
    poses = [make_hand(1, 1, 1, 1, 1), make_hand(0, 0, 0, 0, 0), thumbs("up"), make_hand(0, 1, 1, 0, 0), ok_sign()]
    clf = GestureClassifier(args.model)
    for _ in range(50):  # warm-up
        clf.predict(poses[0].tolist())
    times = []
    for i in range(args.frames):
        frame = (poses[i % len(poses)] + rng.normal(0, 0.003, (21, 3))).tolist()
        times.append(clf.predict(frame).inference_ms)
    t = np.array(times)
    result = {
        "backend": clf.backend, "frames": args.frames,
        "mean_ms": round(float(t.mean()), 4), "p50_ms": round(float(np.percentile(t, 50)), 4),
        "p95_ms": round(float(np.percentile(t, 95)), 4), "max_ms": round(float(t.max()), 4),
        "python": platform.python_version(), "machine": f"{platform.system()} {platform.machine()}",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
