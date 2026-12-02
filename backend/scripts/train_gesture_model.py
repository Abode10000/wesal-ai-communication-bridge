"""Train and evaluate a landmark-based gesture classifier from recorded samples.

Samples are recorded in the app (Visual Mode -> "Record training samples") and
appended to data/gesture_samples.csv. Each recording burst has a take_id;
the train/test split is done by take (GroupShuffleSplit) so that near-duplicate
frames from one burst never appear in both train and test.

Usage (from backend/):
    python -m scripts.train_gesture_model
    python -m scripts.train_gesture_model --samples data/gesture_samples.csv --test-size 0.25

Outputs:
    models/gesture_model.joblib      trained pipeline (loaded automatically by the server)
    reports/evaluation.json          metrics for the trained model and the rule baseline
    reports/confusion_matrix.png     confusion matrix of the trained model
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.ai.landmarks import feature_vector, to_array  # noqa: E402
from app.ai.rules import RuleClassifier  # noqa: E402


def load_samples(path: Path):
    X, y, groups, raw = [], [], [], []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            coords = [float(row[f"v{i}"]) for i in range(63)]
            pts = to_array(np.array(coords).reshape(21, 3), float(row.get("aspect") or 1.0))
            hand = row.get("handedness") or None
            X.append(feature_vector(pts, hand))
            raw.append((pts, hand))
            y.append(row["label"])
            groups.append(row["take_id"])
    return np.array(X), np.array(y), np.array(groups), raw


def metrics(y_true, y_pred, labels) -> dict:
    from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

    p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, labels=labels, average="macro", zero_division=0)
    pc, rc, fc, sc = precision_recall_fscore_support(y_true, y_pred, labels=labels, zero_division=0)
    return {
        "n_test": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_precision": round(float(p), 4),
        "macro_recall": round(float(r), 4),
        "macro_f1": round(float(f), 4),
        "per_class": {
            lbl: {"precision": round(float(a), 4), "recall": round(float(b), 4),
                  "f1": round(float(c), 4), "support": int(d)}
            for lbl, a, b, c, d in zip(labels, pc, rc, fc, sc)
        },
        "labels": list(labels),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
    }


def plot_confusion(cm, labels, path: Path, title: str) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cm = np.array(cm)
    fig, ax = plt.subplots(figsize=(1.0 + 0.8 * len(labels), 0.8 + 0.7 * len(labels)))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("True")
    ax.set_title(title)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv=None) -> int:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import GroupShuffleSplit
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    import joblib

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--samples", type=Path, default=BACKEND / "data" / "gesture_samples.csv")
    ap.add_argument("--model-out", type=Path, default=BACKEND / "models" / "gesture_model.joblib")
    ap.add_argument("--reports", type=Path, default=BACKEND / "reports")
    ap.add_argument("--test-size", type=float, default=0.25)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    if not args.samples.exists():
        print(f"No samples at {args.samples}. Record some in Visual Mode first.")
        return 1
    X, y, groups, raw = load_samples(args.samples)
    labels = sorted(set(y))
    takes = {lbl: len(set(groups[y == lbl])) for lbl in labels}
    print(f"Loaded {len(y)} samples, {len(labels)} classes, takes per class: {takes}")
    if len(labels) < 2:
        print("Need at least 2 gesture classes.")
        return 1
    if min(takes.values()) < 2:
        print("Need at least 2 separate recording takes per gesture for a fair train/test split.")
        return 1

    split = GroupShuffleSplit(n_splits=1, test_size=args.test_size, random_state=args.seed)
    train_idx, test_idx = next(split.split(X, y, groups))
    missing = set(labels) - set(y[test_idx])
    if missing:
        print(f"Warning: test split has no takes for {sorted(missing)}; record more takes for a complete evaluation.")

    model = make_pipeline(StandardScaler(), RandomForestClassifier(n_estimators=200, random_state=args.seed))
    model.fit(X[train_idx], y[train_idx])
    report_model = metrics(y[test_idx], model.predict(X[test_idx]), labels)

    rules = RuleClassifier()
    rule_pred = [rules.predict(*raw[i])[0] for i in test_idx]
    report_rules = metrics(y[test_idx], rule_pred, labels)

    args.reports.mkdir(parents=True, exist_ok=True)
    args.model_out.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "samples": int(len(y)), "train": int(len(train_idx)), "test": int(len(test_idx)),
        "split": "GroupShuffleSplit by recording take", "seed": args.seed,
    }
    # Refit on all data for deployment; the reported metrics come from the held-out split above.
    model.fit(X, y)
    joblib.dump({"pipeline": model, "labels": labels, "meta": meta}, args.model_out)

    result = {"meta": meta, "random_forest": report_model, "rule_baseline": report_rules}
    (args.reports / "evaluation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    plot_confusion(report_model["confusion_matrix"], labels, args.reports / "confusion_matrix.png",
                   "Random forest (held-out takes)")
    plot_confusion(report_rules["confusion_matrix"], labels, args.reports / "confusion_matrix_rules.png",
                   "Rule baseline (held-out takes)")

    for name, rep in (("Random forest", report_model), ("Rule baseline", report_rules)):
        print(f"{name:14s} acc={rep['accuracy']:.3f}  P={rep['macro_precision']:.3f}  "
              f"R={rep['macro_recall']:.3f}  F1={rep['macro_f1']:.3f}  (n_test={rep['n_test']})")
    print(f"Saved model -> {args.model_out}\nSaved reports -> {args.reports}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
