"""Checks that the training pipeline runs end to end on synthetic data.
The resulting numbers are NOT an evaluation of real-world accuracy."""
import csv
import json

import numpy as np

from handgen import make_hand, thumbs
from scripts.train_gesture_model import main


def test_training_pipeline_runs(tmp_path):
    rng = np.random.default_rng(0)
    shapes = {"OPEN_PALM": lambda: make_hand(1, 1, 1, 1, 1), "FIST": lambda: make_hand(0, 0, 0, 0, 0),
              "THUMBS_UP": lambda: thumbs("up")}
    samples = tmp_path / "s.csv"
    with samples.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["take_id", "label", "handedness", "aspect", *[f"v{i}" for i in range(63)]])
        for label, fn in shapes.items():
            for take in range(4):
                for _ in range(10):
                    pts = fn() + rng.normal(0, 0.004, (21, 3))
                    w.writerow([f"{label}-{take}", label, "Right", 1.0, *pts.ravel().round(6)])
    rc = main(["--samples", str(samples), "--model-out", str(tmp_path / "m.joblib"),
               "--reports", str(tmp_path / "r")])
    assert rc == 0
    report = json.loads((tmp_path / "r" / "evaluation.json").read_text())
    assert {"random_forest", "rule_baseline"} <= report.keys()
    assert (tmp_path / "r" / "confusion_matrix.png").exists()

    from app.ai.classifier import GestureClassifier
    clf = GestureClassifier(tmp_path / "m.joblib")
    assert clf.backend == "model"
    assert clf.predict(make_hand(0, 0, 0, 0, 0).tolist()).label == "FIST"
