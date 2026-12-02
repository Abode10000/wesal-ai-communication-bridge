"""Real-time layer (Socket.IO). Thin: validation and logic live in services."""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field

from flask import current_app, request
from flask_socketio import ConnectionRefusedError, SocketIO, emit, join_room

from .ai.gestures import phrase_for
from .ai.landmarks import LandmarkError
from .ai.stabilizer import GestureStabilizer
from .sessions import Participant, SessionError

log = logging.getLogger(__name__)


@dataclass
class Client:
    participant: Participant
    stabilizer: GestureStabilizer
    lang: str = "en"
    last_frame: float = 0.0
    frames: int = field(default=0)


_clients: dict[str, Client] = {}
_lock = threading.Lock()


def _services():
    return current_app.extensions["wesal"]


def _presence(code: str) -> list[dict]:
    with _lock:
        return [{"role": c.participant.role, "name": c.participant.name}
                for c in _clients.values() if c.participant.session_code == code]


def _client() -> Client | None:
    with _lock:
        return _clients.get(request.sid)


def register(socketio: SocketIO) -> None:
    @socketio.on("connect")
    def on_connect(auth=None):
        token = (auth or {}).get("token") if isinstance(auth, dict) else None
        try:
            p = _services().sessions.authenticate(token)
        except SessionError as exc:
            raise ConnectionRefusedError(exc.code)
        cfg = current_app.config
        stab = GestureStabilizer(cfg["GESTURE_WINDOW"], cfg["GESTURE_MIN_AGREE"],
                                 cfg["GESTURE_MIN_CONFIDENCE"], cfg["GESTURE_COOLDOWN_S"])
        lang = "ar" if (auth or {}).get("lang") == "ar" else "en"
        with _lock:
            _clients[request.sid] = Client(p, stab, lang)
        join_room(p.session_code)
        log.info("connect sid=%s session=%s role=%s", request.sid, p.session_code, p.role)
        emit("presence", _presence(p.session_code), to=p.session_code)

    @socketio.on("disconnect")
    def on_disconnect(*_args):
        with _lock:
            c = _clients.pop(request.sid, None)
        if c:
            emit("presence", _presence(c.participant.session_code), to=c.participant.session_code)

    @socketio.on("set_lang")
    def on_set_lang(data):
        c = _client()
        if c and isinstance(data, dict):
            c.lang = "ar" if data.get("lang") == "ar" else "en"

    @socketio.on("send_message")
    def on_send_message(data):
        """Ack payload: {ok, message?} or {ok: False, error, message}."""
        c = _client()
        if c is None:
            return {"ok": False, "error": "unauthorized", "message": "Not connected to a session"}
        if not isinstance(data, dict):
            return {"ok": False, "error": "bad_request", "message": "Invalid payload"}
        start = time.perf_counter()
        try:
            msg = _services().sessions.add_message(
                c.participant, data.get("text", ""), data.get("kind", "text"),
                data.get("gesture"), data.get("confidence"))
        except SessionError as exc:
            return {"ok": False, "error": exc.code, "message": exc.message}
        payload = msg.to_dict() | {"client_ts": data.get("client_ts")}
        emit("chat_message", payload, to=c.participant.session_code)
        _services().latency.record("server_message_ms", (time.perf_counter() - start) * 1000,
                                   kind=msg.kind)
        return {"ok": True, "message": payload}

    @socketio.on("delivery_ack")
    def on_delivery_ack(data):
        """Receiver reports when a message arrived; both tabs share one clock on a single PC."""
        if not isinstance(data, dict) or _client() is None:
            return
        try:
            sent, received = float(data["client_ts"]), float(data["received_ts"])
        except (KeyError, TypeError, ValueError):
            return
        _services().latency.record("delivery_ms", received - sent, kind=data.get("kind", "?"))

    @socketio.on("landmarks")
    def on_landmarks(data):
        c = _client()
        if c is None or c.participant.role != "visual" or not isinstance(data, dict):
            return
        now = time.perf_counter()  # high resolution (time.monotonic ticks every ~16 ms on Windows)
        max_fps = current_app.config["MAX_LANDMARK_FPS"]
        if max_fps > 0 and now - c.last_frame < 1.0 / max_fps:
            return  # rate limit (0 disables it)
        c.last_frame = now

        if not data.get("landmarks"):
            c.stabilizer.update(None)
            emit("prediction", {"label": None, "confidence": 0.0, "hold": 0.0, "stable": None,
                                "frame_id": data.get("frame_id")})
            return
        try:
            pred = _services().classifier.predict(data["landmarks"], data.get("aspect", 1.0),
                                                  data.get("handedness"))
        except LandmarkError as exc:
            emit("prediction", {"label": None, "confidence": 0.0, "error": str(exc)})
            return
        c.frames += 1
        if c.frames % 30 == 0:  # sample the log instead of writing every frame
            _services().latency.record("inference_ms", pred.inference_ms, backend=pred.backend)
        else:
            _services().latency.record_quiet("inference_ms", pred.inference_ms)

        stable = c.stabilizer.update(pred.label, pred.confidence)
        emit("prediction", {
            "label": pred.label,
            "phrase": phrase_for(pred.label, c.lang),
            "confidence": pred.confidence,
            "accepted": pred.confidence >= c.stabilizer.min_confidence,
            "inference_ms": pred.inference_ms,
            "backend": pred.backend,
            "frame_id": data.get("frame_id"),
            "hold": c.stabilizer.hold_progress(pred.label),
            "stable": None if stable is None else {
                "label": stable.label,
                "phrase": phrase_for(stable.label, c.lang),
                "confidence": stable.confidence,
            },
        })


def reset_clients() -> None:
    with _lock:
        _clients.clear()
