"""Socket.IO integration tests (skipped when flask-socketio is not installed)."""
import pytest

pytest.importorskip("flask_socketio")

from app import socketio  # noqa: E402
from app.sockets import reset_clients  # noqa: E402
from conftest import join  # noqa: E402
from handgen import make_hand  # noqa: E402


@pytest.fixture(autouse=True)
def _clean():
    reset_clients()
    yield
    reset_clients()


def connect(app, token):
    return socketio.test_client(app, auth={"token": token})


def test_rejects_bad_token(app):
    c = socketio.test_client(app, auth={"token": "nope"})
    assert not c.is_connected()


def test_message_flow_between_roles(app, client):
    code, vis = join(client, "visual")
    _, aud = join(client, "audio", code=code)
    v, a = connect(app, vis["token"]), connect(app, aud["token"])
    a.get_received()
    ack = v.emit("send_message", {"text": "Hello there", "kind": "text", "client_ts": 1}, callback=True)
    assert ack["ok"]
    msgs = [e for e in a.get_received() if e["name"] == "chat_message"]
    assert msgs and msgs[0]["args"][0]["text"] == "Hello there"
    dup = v.emit("send_message", {"text": "Hello there", "kind": "text"}, callback=True)
    assert dup["error"] == "duplicate_message"


def test_rooms_are_isolated(app, client):
    _, v1 = join(client, "visual")
    _, a2 = join(client, "audio")
    c1, c2 = connect(app, v1["token"]), connect(app, a2["token"])
    c2.get_received()
    c1.emit("send_message", {"text": "secret"}, callback=True)
    assert not [e for e in c2.get_received() if e["name"] == "chat_message"]


def test_landmarks_produce_stable_prediction(app, client):
    app.config["MAX_LANDMARK_FPS"] = 0  # disable rate limit
    _, vis = join(client, "visual")
    v = connect(app, vis["token"])
    v.get_received()
    for _ in range(10):
        v.emit("landmarks", {"landmarks": make_hand(0, 1, 1, 0, 0).tolist(), "aspect": 1.0})
    preds = [e["args"][0] for e in v.get_received() if e["name"] == "prediction"]
    assert preds[-1]["label"] == "VICTORY" and preds[-1]["hold"] == 1.0
    stable = [p["stable"] for p in preds if p["stable"]]
    assert len(stable) == 1 and stable[0]["phrase"] == "Thank you"


def test_audio_role_cannot_stream_landmarks(app, client):
    _, aud = join(client, "audio")
    a = connect(app, aud["token"])
    a.get_received()
    a.emit("landmarks", {"landmarks": make_hand(1, 1, 1, 1, 1).tolist()})
    assert not [e for e in a.get_received() if e["name"] == "prediction"]
