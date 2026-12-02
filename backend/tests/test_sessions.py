import pytest

from app.db import Database
from app.sessions import SessionError, SessionService


class Clock:
    t = 1_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def svc():
    return SessionService(Database(":memory:"), ttl_hours=1, max_participants=2, clock=Clock())


def test_create_join_authenticate(svc):
    code = svc.create_session()
    assert len(code) == 6
    token, p = svc.join(code.lower(), "audio")
    assert svc.authenticate(token) == p
    assert p.role == "audio"


def test_unknown_session_and_bad_token(svc):
    with pytest.raises(SessionError) as e:
        svc.join("ZZZZZZ", "audio")
    assert e.value.code == "session_not_found"
    with pytest.raises(SessionError):
        svc.authenticate("not-a-token")


def test_session_full(svc):
    code = svc.create_session()
    svc.join(code, "audio")
    svc.join(code, "visual")
    with pytest.raises(SessionError) as e:
        svc.join(code, "visual")
    assert e.value.code == "session_full"


def test_expiry(svc):
    code = svc.create_session()
    token, _ = svc.join(code, "audio")
    svc.clock.t += 2 * 3600
    with pytest.raises(SessionError):
        svc.authenticate(token)
    assert svc.purge_expired() == 1


def test_sessions_are_isolated(svc):
    a, b = svc.create_session(), svc.create_session()
    ta, pa = svc.join(a, "audio")
    tb, pb = svc.join(b, "visual")
    svc.add_message(pa, "hello A")
    svc.add_message(pb, "hello B")
    assert [m.text for m in svc.history(a)] == ["hello A"]
    assert [m.text for m in svc.history(b)] == ["hello B"]


def test_duplicate_and_validation(svc):
    code = svc.create_session()
    _, vis = svc.join(code, "visual")
    _, aud = svc.join(code, "audio")
    svc.add_message(vis, "Hello", "gesture", "OPEN_PALM", 0.91)
    with pytest.raises(SessionError) as e:
        svc.add_message(vis, "Hello", "gesture", "OPEN_PALM", 0.9)
    assert e.value.code == "duplicate_message"
    svc.clock.t += 10
    svc.add_message(vis, "Hello", "gesture", "OPEN_PALM", 0.9)  # allowed after window
    for args, code_ in [((vis, "   "), "empty_message"), ((vis, "x" * 501), "message_too_long"),
                        ((vis, "hi", "gesture", "NOPE"), "invalid_gesture"),
                        ((aud, "hi", "gesture", "FIST"), "forbidden"),
                        ((vis, "hi", "speech"), "forbidden")]:
        with pytest.raises(SessionError) as e:
            svc.add_message(*args)
        assert e.value.code == code_


def test_gesture_sentence_message(svc):
    code = svc.create_session()
    _, vis = svc.join(code, "visual")
    m = svc.add_message(vis, "Hello, I need help", "gesture", "OPEN_PALM, POINT", 0.9)
    assert m.gesture == "OPEN_PALM,POINT"
    for bad in ["OPEN_PALM,NOPE", ",", ",".join(["FIST"] * 13)]:
        with pytest.raises(SessionError):
            svc.add_message(vis, f"x {bad}", "gesture", bad, 0.9)
