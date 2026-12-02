"""Session, participant and message logic (framework-independent, unit tested)."""
from __future__ import annotations

import hashlib
import secrets
import time
from dataclasses import asdict, dataclass

from .ai.gestures import GESTURES
from .db import Database

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I
CODE_LENGTH = 6
ROLES = ("audio", "visual")
KINDS = ("text", "speech", "gesture")
MAX_SENTENCE_GESTURES = 12


class SessionError(Exception):
    """Client error with a stable code the UI can map to a message."""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


@dataclass
class Participant:
    session_code: str
    role: str
    name: str


@dataclass
class Message:
    id: int
    session_code: str
    sender_role: str
    sender_name: str
    kind: str
    text: str
    gesture: str | None
    confidence: float | None
    created_at: float

    def to_dict(self) -> dict:
        return asdict(self)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def normalize_code(code: str) -> str:
    return "".join(ch for ch in str(code or "").upper() if ch.isalnum())


class SessionService:
    def __init__(self, db: Database, ttl_hours: int = 12, max_participants: int = 4,
                 max_chars: int = 500, duplicate_window_s: float = 3.0, clock=time.time):
        self.db = db
        self.ttl_s = ttl_hours * 3600
        self.max_participants = max_participants
        self.max_chars = max_chars
        self.duplicate_window_s = duplicate_window_s
        self.clock = clock

    # ---- sessions -------------------------------------------------------
    def create_session(self) -> str:
        now = self.clock()
        self.purge_expired()
        for _ in range(20):
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
            with self.db.tx() as conn:
                if conn.execute("SELECT 1 FROM sessions WHERE code=?", (code,)).fetchone():
                    continue
                conn.execute("INSERT INTO sessions(code, created_at, expires_at) VALUES (?,?,?)",
                             (code, now, now + self.ttl_s))
            return code
        raise SessionError("code_exhausted", "Could not allocate a session code", 503)

    def session_exists(self, code: str) -> bool:
        rows = self.db.query("SELECT expires_at FROM sessions WHERE code=?", (normalize_code(code),))
        return bool(rows) and rows[0]["expires_at"] > self.clock()

    def purge_expired(self) -> int:
        with self.db.tx() as conn:
            return conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (self.clock(),)).rowcount

    # ---- participants ---------------------------------------------------
    def join(self, code: str, role: str, name: str | None = None) -> tuple[str, Participant]:
        code = normalize_code(code)
        if role not in ROLES:
            raise SessionError("invalid_role", "Role must be 'audio' or 'visual'")
        if len(code) != CODE_LENGTH or not self.session_exists(code):
            raise SessionError("session_not_found", "Session not found or expired", 404)
        name = (name or "").strip()[:40] or ("Audio user" if role == "audio" else "Visual user")
        token = secrets.token_urlsafe(32)
        with self.db.tx() as conn:
            n = conn.execute("SELECT COUNT(*) FROM participants WHERE session_code=?", (code,)).fetchone()[0]
            if n >= self.max_participants:
                raise SessionError("session_full", "This session is full", 409)
            conn.execute(
                "INSERT INTO participants(token_hash, session_code, role, name, created_at) VALUES (?,?,?,?,?)",
                (hash_token(token), code, role, name, self.clock()))
        return token, Participant(code, role, name)

    def authenticate(self, token: str | None) -> Participant:
        if not token or not isinstance(token, str):
            raise SessionError("unauthorized", "Missing participant token", 401)
        rows = self.db.query(
            "SELECT p.session_code, p.role, p.name, s.expires_at FROM participants p "
            "JOIN sessions s ON s.code = p.session_code WHERE p.token_hash=?", (hash_token(token),))
        if not rows or rows[0]["expires_at"] <= self.clock():
            raise SessionError("unauthorized", "Invalid or expired participant token", 401)
        r = rows[0]
        return Participant(r["session_code"], r["role"], r["name"])

    # ---- messages -------------------------------------------------------
    def add_message(self, sender: Participant, text: str, kind: str = "text",
                    gesture: str | None = None, confidence: float | None = None) -> Message:
        text = " ".join(str(text or "").split())
        if not text:
            raise SessionError("empty_message", "Message is empty")
        if len(text) > self.max_chars:
            raise SessionError("message_too_long", f"Message exceeds {self.max_chars} characters")
        if kind not in KINDS:
            raise SessionError("invalid_kind", "Unknown message kind")
        if kind == "gesture":
            # One gesture label, or a comma-separated sequence for a gesture-built sentence.
            labels = [g.strip() for g in str(gesture or "").split(",") if g.strip()]
            if not labels or len(labels) > MAX_SENTENCE_GESTURES or any(g not in GESTURES for g in labels):
                raise SessionError("invalid_gesture", "Unknown gesture")
            gesture = ",".join(labels)
            if sender.role != "visual":
                raise SessionError("forbidden", "Only the visual-mode user can send gestures", 403)
        else:
            gesture, confidence = None, None
        if kind == "speech" and sender.role != "audio":
            raise SessionError("forbidden", "Only the audio-mode user can send speech", 403)

        now = self.clock()
        with self.db.tx() as conn:
            last = conn.execute(
                "SELECT text, created_at FROM messages WHERE session_code=? AND sender_role=? AND sender_name=? "
                "ORDER BY id DESC LIMIT 1", (sender.session_code, sender.role, sender.name)).fetchone()
            if last and last["text"] == text and now - last["created_at"] < self.duplicate_window_s:
                raise SessionError("duplicate_message", "Duplicate message ignored", 429)
            cur = conn.execute(
                "INSERT INTO messages(session_code, sender_role, sender_name, kind, text, gesture, confidence, created_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (sender.session_code, sender.role, sender.name, kind, text, gesture,
                 None if confidence is None else round(float(confidence), 4), now))
            msg_id = cur.lastrowid
        return Message(msg_id, sender.session_code, sender.role, sender.name, kind, text, gesture,
                       confidence, now)

    def history(self, code: str, limit: int = 100) -> list[Message]:
        rows = self.db.query(
            "SELECT * FROM (SELECT * FROM messages WHERE session_code=? ORDER BY id DESC LIMIT ?) ORDER BY id",
            (normalize_code(code), int(limit)))
        return [Message(**dict(r)) for r in rows]
