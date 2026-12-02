from app.ai.stabilizer import GestureStabilizer


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def feed(stab, label, n, conf=0.9):
    return [r for r in (stab.update(label, conf) for _ in range(n)) if r]


def test_emits_once_when_stable_and_not_while_held():
    s = GestureStabilizer(window=5, min_agree=4, min_confidence=0.7, clock=Clock())
    out = feed(s, "OPEN_PALM", 20)
    assert [r.label for r in out] == ["OPEN_PALM"]


def test_low_confidence_frames_are_rejected():
    s = GestureStabilizer(window=5, min_agree=4, min_confidence=0.7, clock=Clock())
    assert feed(s, "FIST", 20, conf=0.5) == []


def test_flicker_does_not_emit():
    s = GestureStabilizer(window=6, min_agree=5, clock=Clock())
    out = []
    for i in range(30):
        r = s.update("FIST" if i % 2 else "POINT", 0.95)
        if r:
            out.append(r)
    assert out == []


def test_repeat_requires_release_and_cooldown():
    clock = Clock()
    s = GestureStabilizer(window=4, min_agree=3, cooldown_s=2.0, clock=clock)
    assert len(feed(s, "THUMBS_UP", 5)) == 1
    feed(s, None, 4)                      # hand released
    clock.t = 1.0
    assert feed(s, "THUMBS_UP", 5) == []  # within cooldown
    feed(s, None, 4)
    clock.t = 5.0
    assert len(feed(s, "THUMBS_UP", 5)) == 1


def test_switching_gesture_emits_new_one():
    s = GestureStabilizer(window=4, min_agree=3, clock=Clock())
    assert [r.label for r in feed(s, "POINT", 5) + feed(s, "VICTORY", 5)] == ["POINT", "VICTORY"]


def test_hold_progress():
    s = GestureStabilizer(window=8, min_agree=4, clock=Clock())
    assert s.hold_progress("FIST") == 0.0
    s.update("FIST", 0.9)
    s.update("FIST", 0.9)
    assert s.hold_progress("FIST") == 0.5
    feed(s, "FIST", 3)
    assert s.hold_progress("FIST") == 1.0
