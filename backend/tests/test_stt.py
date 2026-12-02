"""Speech-to-text endpoint tests with a fake Whisper service (the real model is not loaded in tests)."""
import io

from app.ai.stt import STTService, STTUnavailable
from conftest import join


class FakeSTT:
    model_size = "fake"
    available = True
    loaded = True
    load_error = None

    def __init__(self, fail=None):
        self.fail = fail
        self.calls = []

    def transcribe(self, audio, lang="en"):
        self.calls.append((audio, lang))
        if self.fail:
            raise self.fail
        return {"text": "hello world", "language": lang, "audio_seconds": 1.2, "transcribe_ms": 50.0, "model": "fake"}


def post_audio(client, token, data=b"webm-bytes", lang="en"):
    return client.post("/api/stt", headers={"Authorization": f"Bearer {token}"},
                       data={"audio": (io.BytesIO(data), "speech.webm"), "lang": lang},
                       content_type="multipart/form-data")


def test_stt_transcribes_for_audio_role(app, client):
    fake = FakeSTT()
    app.extensions["wesal"].stt = fake
    _, aud = join(client, "audio")
    r = post_audio(client, aud["token"], lang="ar")
    assert r.status_code == 200 and r.get_json()["text"] == "hello world"
    assert fake.calls == [(b"webm-bytes", "ar")]


def test_stt_auth_and_role(app, client):
    app.extensions["wesal"].stt = FakeSTT()
    _, vis = join(client, "visual")
    assert post_audio(client, vis["token"]).status_code == 403
    assert client.post("/api/stt").status_code == 401


def test_stt_errors(app, client):
    _, aud = join(client, "audio")
    app.extensions["wesal"].stt = FakeSTT(fail=STTUnavailable("not installed"))
    assert post_audio(client, aud["token"]).status_code == 503
    app.extensions["wesal"].stt = FakeSTT(fail=ValueError("bad"))
    assert post_audio(client, aud["token"]).status_code == 400
    r = client.post("/api/stt", headers={"Authorization": f"Bearer {aud['token']}"}, data={},
                    content_type="multipart/form-data")
    assert r.status_code == 400


def test_disabled_service_reports_unavailable():
    svc = STTService(enabled=False)
    assert not svc.available
    try:
        svc.transcribe(b"x")
    except STTUnavailable:
        pass
    else:
        raise AssertionError("expected STTUnavailable")


def test_health_reports_stt(client):
    stt = client.get("/api/health").get_json()["stt"]
    assert stt["available"] is False and stt["model"] == "base"
