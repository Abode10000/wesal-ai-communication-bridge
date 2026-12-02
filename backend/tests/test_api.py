from conftest import join
from handgen import make_hand


def test_health_and_gestures(client):
    assert client.get("/api/health").get_json()["gesture_backend"] == "rules"
    labels = [g["label"] for g in client.get("/api/gestures?lang=ar").get_json()["gestures"]]
    assert "OPEN_PALM" in labels and len(labels) == 9


def test_join_and_me(client):
    code, body = join(client, "audio", name="Sara")
    assert body["role"] == "audio" and body["session_code"] == code
    me = client.get("/api/sessions/me", headers={"Authorization": f"Bearer {body['token']}"}).get_json()
    assert me["name"] == "Sara" and me["history"] == []


def test_auth_errors(client):
    assert client.get("/api/sessions/me").status_code == 401
    assert client.post("/api/sessions/ABCDEF/join", json={"role": "audio"}).status_code == 404
    code = client.post("/api/sessions").get_json()["code"]
    assert client.post(f"/api/sessions/{code}/join", json={"role": "admin"}).status_code == 400


def test_tts_disabled_returns_503(client):
    _, body = join(client, "visual")
    r = client.post("/api/tts", json={"text": "hi"}, headers={"Authorization": f"Bearer {body['token']}"})
    assert r.status_code == 503
    assert client.post("/api/tts", json={"text": "hi"}).status_code == 401


def test_record_samples(client, app):
    _, vis = join(client, "visual")
    frame = {"landmarks": make_hand(1, 1, 1, 1, 1).tolist(), "aspect": 1.33, "handedness": "Right"}
    h = {"Authorization": f"Bearer {vis['token']}"}
    r = client.post("/api/samples", json={"label": "OPEN_PALM", "take_id": "t1", "samples": [frame] * 3}, headers=h)
    assert r.status_code == 201 and r.get_json()["saved"] == 3
    lines = app.config["SAMPLES_PATH"].read_text().strip().splitlines()
    assert len(lines) == 4 and lines[0].startswith("take_id,label")
    assert client.post("/api/samples", json={"label": "BAD", "take_id": "t1", "samples": [frame]},
                       headers=h).status_code == 400
    _, aud = join(client, "audio")
    assert client.post("/api/samples", json={"label": "FIST", "take_id": "t", "samples": [frame]},
                       headers={"Authorization": f"Bearer {aud['token']}"}).status_code == 403


def test_metrics_endpoint(client):
    assert "latency" in client.get("/api/metrics").get_json()
