import os
import secrets
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

try:  # optional: load backend/.env
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env")
except ImportError:
    pass


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", "5000"))
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
    DATABASE_PATH = Path(os.getenv("DATABASE_PATH", BACKEND_DIR / "data" / "wesal.db"))
    SAMPLES_PATH = Path(os.getenv("SAMPLES_PATH", BACKEND_DIR / "data" / "gesture_samples.csv"))
    MODEL_PATH = Path(os.getenv("MODEL_PATH", BACKEND_DIR / "models" / "gesture_model.joblib"))
    LOG_DIR = Path(os.getenv("LOG_DIR", BACKEND_DIR / "logs"))
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    SESSION_TTL_HOURS = int(os.getenv("SESSION_TTL_HOURS", "12"))
    MAX_PARTICIPANTS = int(os.getenv("MAX_PARTICIPANTS", "4"))
    MAX_MESSAGE_CHARS = int(os.getenv("MAX_MESSAGE_CHARS", "500"))
    DUPLICATE_WINDOW_S = float(os.getenv("DUPLICATE_WINDOW_S", "3"))

    GESTURE_BACKEND = os.getenv("GESTURE_BACKEND", "auto")  # auto | rules | model
    GESTURE_MIN_CONFIDENCE = float(os.getenv("GESTURE_MIN_CONFIDENCE", "0.7"))
    GESTURE_WINDOW = int(os.getenv("GESTURE_WINDOW", "12"))
    GESTURE_MIN_AGREE = int(os.getenv("GESTURE_MIN_AGREE", "10"))  # ~0.7 s hold at 15 fps
    GESTURE_COOLDOWN_S = float(os.getenv("GESTURE_COOLDOWN_S", "2.0"))
    MAX_LANDMARK_FPS = float(os.getenv("MAX_LANDMARK_FPS", "30"))

    TTS_ENABLED = _bool("TTS_ENABLED", True)

    # Local speech-to-text (faster-whisper). Model sizes: tiny, base, small (bigger = slower, more accurate)
    STT_ENABLED = _bool("STT_ENABLED", True)
    STT_MODEL = os.getenv("STT_MODEL", "base")
    STT_COMPUTE_TYPE = os.getenv("STT_COMPUTE_TYPE", "int8")
    STT_BEAM_SIZE = int(os.getenv("STT_BEAM_SIZE", "1"))
    STT_PRELOAD = _bool("STT_PRELOAD", True)
    TESTING = False
