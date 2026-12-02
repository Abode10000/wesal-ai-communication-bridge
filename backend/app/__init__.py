"""Wesal backend application factory."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler

from flask import Flask, jsonify

from .ai.classifier import GestureClassifier
from .ai.stt import STTService
from .ai.tts import TTSService
from .config import Config
from .db import Database
from .metrics import LatencyTracker
from .sessions import SessionService

try:
    from flask_socketio import SocketIO
except ImportError:  # allows the REST layer and unit tests to run without it
    SocketIO = None

socketio = SocketIO() if SocketIO else None


@dataclass
class Services:
    db: Database
    sessions: SessionService
    classifier: GestureClassifier
    tts: TTSService
    stt: STTService
    latency: LatencyTracker


def _setup_logging(cfg) -> None:
    root = logging.getLogger()
    if getattr(root, "_wesal_configured", False):
        return
    root.setLevel(cfg["LOG_LEVEL"])
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)
    if not cfg["TESTING"]:
        cfg["LOG_DIR"].mkdir(parents=True, exist_ok=True)
        lat = RotatingFileHandler(cfg["LOG_DIR"] / "latency.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        lat.setFormatter(fmt)
        logging.getLogger("wesal.latency").addHandler(lat)
    logging.getLogger("wesal.latency").propagate = cfg["LOG_LEVEL"] == "DEBUG"
    root._wesal_configured = True


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(overrides or {})
    app.config["JSON_SORT_KEYS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024  # audio uploads
    _setup_logging(app.config)

    db = Database(app.config["DATABASE_PATH"])
    app.extensions["wesal"] = Services(
        db=db,
        sessions=SessionService(db, app.config["SESSION_TTL_HOURS"], app.config["MAX_PARTICIPANTS"],
                                app.config["MAX_MESSAGE_CHARS"], app.config["DUPLICATE_WINDOW_S"]),
        classifier=GestureClassifier(app.config["MODEL_PATH"], app.config["GESTURE_BACKEND"]),
        tts=TTSService(enabled=app.config["TTS_ENABLED"]),
        stt=STTService(enabled=app.config["STT_ENABLED"], model_size=app.config["STT_MODEL"],
                       compute_type=app.config["STT_COMPUTE_TYPE"], beam_size=app.config["STT_BEAM_SIZE"]),
        latency=LatencyTracker(),
    )

    from .routes import api

    app.register_blueprint(api)

    @app.after_request
    def _security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    @app.errorhandler(404)
    def _not_found(_):
        return jsonify(error="not_found", message="Not found"), 404

    @app.errorhandler(500)
    def _server_error(_):
        return jsonify(error="server_error", message="Internal server error"), 500

    if socketio is not None:
        from . import sockets

        socketio.init_app(app, cors_allowed_origins=app.config["CORS_ORIGINS"], async_mode="threading")
        sockets.register(socketio)
    return app
