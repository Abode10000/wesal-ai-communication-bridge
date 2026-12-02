"""REST API."""
from __future__ import annotations

import csv
import re
import threading

from flask import Blueprint, Response, current_app, jsonify, request

from .ai.gestures import GESTURES, vocabulary
from .ai.landmarks import LandmarkError, to_array
from .ai.stt import STTUnavailable
from .ai.tts import TTSUnavailable
from .sessions import SessionError

api = Blueprint("api", __name__, url_prefix="/api")
_samples_lock = threading.Lock()


def services():
    return current_app.extensions["wesal"]


def bearer_participant():
    header = request.headers.get("Authorization", "")
    token = header[7:] if header.startswith("Bearer ") else None
    return services().sessions.authenticate(token)


@api.errorhandler(SessionError)
def _session_error(err: SessionError):
    return jsonify(error=err.code, message=err.message), err.status


@api.get("/health")
def health():
    s = services()
    return jsonify(status="ok", gesture_backend=s.classifier.backend, tts_enabled=s.tts.enabled,
                   stt={"available": s.stt.available, "loaded": s.stt.loaded, "model": s.stt.model_size,
                        "error": s.stt.load_error})


@api.post("/sessions")
def create_session():
    code = services().sessions.create_session()
    return jsonify(code=code), 201


@api.post("/sessions/<code>/join")
def join_session(code):
    body = request.get_json(silent=True) or {}
    token, p = services().sessions.join(code, body.get("role"), body.get("name"))
    return jsonify(token=token, session_code=p.session_code, role=p.role, name=p.name), 201


@api.get("/sessions/me")
def me():
    p = bearer_participant()
    history = [m.to_dict() for m in services().sessions.history(p.session_code)]
    return jsonify(session_code=p.session_code, role=p.role, name=p.name, history=history)


@api.get("/gestures")
def gestures():
    return jsonify(gestures=vocabulary(request.args.get("lang", "en")))


@api.get("/metrics")
def metrics():
    return jsonify(latency=services().latency.summary(), gesture_backend=services().classifier.backend)


@api.post("/tts")
def tts():
    bearer_participant()
    body = request.get_json(silent=True) or {}
    text = str(body.get("text", ""))
    lang = "ar" if body.get("lang") == "ar" else "en"
    if not text.strip():
        return jsonify(error="empty_text", message="Nothing to speak"), 400
    try:
        audio, ms, cached = services().tts.synthesize(text, lang)
    except TTSUnavailable as exc:
        return jsonify(error="tts_unavailable", message=str(exc)), 503
    if not cached:
        services().latency.record("tts_ms", ms, chars=len(text), lang=lang)
    return Response(audio, mimetype="audio/mpeg",
                    headers={"X-TTS-Ms": f"{ms:.1f}", "X-TTS-Cache": str(cached).lower(),
                             "Cache-Control": "no-store"})


@api.post("/stt")
def stt():
    """Transcribe a short recording (multipart field "audio") with local Whisper. Nothing is stored."""
    p = bearer_participant()
    if p.role != "audio":
        return jsonify(error="forbidden", message="Only audio mode can send speech"), 403
    upload = request.files.get("audio")
    if upload is None:
        return jsonify(error="no_audio", message="No audio received"), 400
    audio = upload.read()
    lang = "ar" if request.form.get("lang") == "ar" else "en"
    try:
        result = services().stt.transcribe(audio, lang)
    except STTUnavailable as exc:
        return jsonify(error="stt_unavailable", message=str(exc)), 503
    except ValueError as exc:
        return jsonify(error="bad_audio", message=str(exc)), 400
    services().latency.record("stt_ms", result["transcribe_ms"], audio_s=result["audio_seconds"], lang=lang)
    return jsonify(result)


TAKE_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


@api.post("/samples")
def record_samples():
    """Append labelled hand landmarks (never images) for training a custom model."""
    p = bearer_participant()
    if p.role != "visual":
        return jsonify(error="forbidden", message="Only visual mode can record samples"), 403
    body = request.get_json(silent=True) or {}
    label, take_id = body.get("label"), str(body.get("take_id", ""))
    frames = body.get("samples") or []
    if label not in GESTURES:
        return jsonify(error="invalid_gesture", message="Unknown gesture label"), 400
    if not TAKE_RE.match(take_id):
        return jsonify(error="invalid_take", message="Invalid take_id"), 400
    if not isinstance(frames, list) or not 1 <= len(frames) <= 300:
        return jsonify(error="invalid_samples", message="Send 1-300 frames"), 400

    rows = []
    for f in frames:
        try:
            lm = f["landmarks"]
            to_array(lm)  # validate shape / values
            aspect = float(f.get("aspect") or 1.0)
            hand = str(f.get("handedness") or "")[:8]
        except (KeyError, TypeError, ValueError, LandmarkError):
            return jsonify(error="invalid_samples", message="Malformed landmark frame"), 400
        flat = [round(float(v), 6) for point in lm for v in (list(point) + [0.0])[:3]]
        rows.append([take_id, label, hand, round(aspect, 5), *flat])

    path = current_app.config["SAMPLES_PATH"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with _samples_lock:
        new_file = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if new_file:
                w.writerow(["take_id", "label", "handedness", "aspect", *[f"v{i}" for i in range(63)]])
            w.writerows(rows)
    return jsonify(saved=len(rows)), 201
