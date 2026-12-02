"""Text-to-Speech with Microsoft Edge neural voices (edge-tts).

Requires internet access. Audio is generated in memory and never written to
disk; a small LRU cache avoids re-synthesizing repeated gesture phrases.
If edge-tts is unavailable the API returns 503 and the browser falls back to
the Web Speech API (speechSynthesis).
"""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections import OrderedDict

log = logging.getLogger(__name__)

VOICES = {"en": "en-US-AriaNeural", "ar": "ar-SA-ZariyahNeural"}
MAX_TEXT = 500


class TTSUnavailable(RuntimeError):
    pass


class TTSService:
    def __init__(self, enabled: bool = True, cache_size: int = 64, timeout_s: float = 15.0):
        self.enabled = enabled
        self.cache_size = cache_size
        self.timeout_s = timeout_s
        self._cache: OrderedDict[tuple[str, str], bytes] = OrderedDict()
        self._lock = threading.Lock()

    def synthesize(self, text: str, lang: str = "en") -> tuple[bytes, float, bool]:
        """Return (mp3_bytes, synthesis_ms, cache_hit)."""
        text = (text or "").strip()[:MAX_TEXT]
        if not text:
            raise ValueError("text is empty")
        if not self.enabled:
            raise TTSUnavailable("server TTS disabled")
        key = (lang if lang in VOICES else "en", text)
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key], 0.0, True

        start = time.perf_counter()
        try:
            audio = asyncio.run(asyncio.wait_for(self._edge(text, VOICES[key[0]]), self.timeout_s))
        except ImportError as exc:
            raise TTSUnavailable("edge-tts is not installed") from exc
        except Exception as exc:  # network errors, timeouts, service changes
            log.warning("edge-tts failed: %s", exc)
            raise TTSUnavailable(str(exc)) from exc
        if not audio:
            raise TTSUnavailable("edge-tts returned no audio")
        elapsed = (time.perf_counter() - start) * 1000

        with self._lock:
            self._cache[key] = audio
            while len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)
        return audio, elapsed, False

    @staticmethod
    async def _edge(text: str, voice: str) -> bytes:
        import edge_tts

        chunks = []
        async for chunk in edge_tts.Communicate(text, voice).stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        return b"".join(chunks)
