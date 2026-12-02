import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import create_app  # noqa: E402


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE_PATH": ":memory:",
        "SAMPLES_PATH": tmp_path / "samples.csv",
        "MODEL_PATH": tmp_path / "missing.joblib",
        "TTS_ENABLED": False,
        "STT_ENABLED": False,
        "DUPLICATE_WINDOW_S": 3,
    })
    yield app
    app.extensions["wesal"].db.close()


@pytest.fixture
def client(app):
    return app.test_client()


def join(client, role="visual", code=None, name=None):
    if code is None:
        code = client.post("/api/sessions").get_json()["code"]
    resp = client.post(f"/api/sessions/{code}/join", json={"role": role, "name": name})
    return code, resp.get_json()
