import numpy as np
import pytest

from app.ai.classifier import GestureClassifier
from app.ai.landmarks import LandmarkError, feature_vector, FEATURE_SIZE, to_array
from app.ai.rules import RuleClassifier
from handgen import make_hand, ok_sign, rotate, thumbs

CASES = {
    "OPEN_PALM": lambda: make_hand(1, 1, 1, 1, 1),
    "FIST": lambda: make_hand(0, 0, 0, 0, 0),
    "THUMBS_UP": lambda: thumbs("up"),
    "THUMBS_DOWN": lambda: thumbs("down"),
    "POINT": lambda: make_hand(0, 1, 0, 0, 0),
    "VICTORY": lambda: make_hand(0, 1, 1, 0, 0),
    "I_LOVE_YOU": lambda: make_hand(1, 1, 0, 0, 1),
    "CALL_ME": lambda: make_hand(1, 0, 0, 0, 1),
    "OK": ok_sign,
}


@pytest.mark.parametrize("label", CASES)
def test_rule_classifier_recognises_synthetic_hands(label):
    pred, conf, _ = RuleClassifier().predict(CASES[label]())
    assert pred == label
    assert conf >= 0.8


@pytest.mark.parametrize("label", ["OPEN_PALM", "POINT", "VICTORY", "I_LOVE_YOU"])
@pytest.mark.parametrize("angle", [-30, 30])
def test_rotation_invariance_for_finger_shapes(label, angle):
    pred, _, _ = RuleClassifier().predict(rotate(CASES[label](), angle))
    assert pred == label


def test_mirrored_hand_is_recognised():
    pts = make_hand(1, 1, 0, 0, 1)
    pts[:, 0] = 1.0 - pts[:, 0]
    assert RuleClassifier().predict(pts)[0] == "I_LOVE_YOU"


def test_facade_returns_timing_and_backend(tmp_path):
    clf = GestureClassifier(tmp_path / "none.joblib")
    p = clf.predict(make_hand(0, 1, 1, 0, 0).tolist(), aspect=1.0)
    assert p.label == "VICTORY" and p.backend == "rules" and p.inference_ms >= 0


@pytest.mark.parametrize("bad", [[], [[0, 0, 0]] * 20, [["a", 0, 0]] * 21, [[float("nan"), 0, 0]] * 21])
def test_invalid_landmarks_rejected(bad):
    with pytest.raises(LandmarkError):
        to_array(bad)


def test_feature_vector_shape_and_mirroring():
    pts = make_hand(1, 1, 1, 1, 1)
    right = feature_vector(pts, "Right")
    mirrored = pts.copy()
    mirrored[:, 0] = 1.0 - mirrored[:, 0]
    left = feature_vector(mirrored, "Left")
    assert right.shape == (FEATURE_SIZE,)
    assert np.allclose(right, left, atol=1e-9)
