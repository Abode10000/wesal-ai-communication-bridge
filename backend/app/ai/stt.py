"""Local speech-to-text with faster-whisper (OpenAI Whisper on CTranslate2).

Runs fully on the local CPU. The model is downloaded once on first use
(~145 MB for "base") into the Hugging Face cache. Audio is decoded and
transcribed in memory and never written to disk or stored.
"""
from __future__ import annotations

import importlib.util
import io
import logging
import threading
import time
import wave

import numpy as np

log = logging.getLogger(__name__)

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # ~10 MB of compressed audio is several minutes
MAX_SECONDS = 60.0


class STTUnavailable(RuntimeError):
    pass


SAMPLE_RATE = 16000


def wav_to_float32(data: bytes) -> np.ndarray:
    """Parse a PCM WAV file into mono float32 samples at 16 kHz.

    The browser already sends 16 kHz mono 16-bit WAV, so Whisper can use the
    samples directly without any audio decoder (no ffmpeg/PyAV needed)."""
    try:
        with wave.open(io.BytesIO(data), "rb") as wf:
            channels, width, rate = wf.getnchannels(), wf.getsampwidth(), wf.getframerate()
            frames = wf.readframes(wf.getnframes())
    except (wave.Error, EOFError) as exc:
        raise ValueError(f"invalid WAV audio: {exc}") from exc
    if width != 2:
        raise ValueError("only 16-bit PCM WAV is supported")
    audio = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    if rate != SAMPLE_RATE:  # simple linear resampling fallback
        n = int(round(len(audio) * SAMPLE_RATE / rate))
        audio = np.interp(np.linspace(0, len(audio), n, endpoint=False), np.arange(len(audio)), audio).astype(np.float32)
    return audio


class STTService:
    def __init__(self, enabled: bool = True, model_size: str = "base", compute_type: str = "int8",
                 beam_size: int = 1, cpu_threads: int = 0):
        self.enabled = enabled
        self.model_size = model_size
        self.compute_type = compute_type
        self.beam_size = beam_size
        self.cpu_threads = cpu_threads
        self._model = None
        self._load_lock = threading.Lock()
        self._run_lock = threading.Lock()  # one transcription at a time on CPU
        self.load_error: str | None = None

    @property
    def installed(self) -> bool:
        return importlib.util.find_spec("faster_whisper") is not None

    @property
    def available(self) -> bool:
        return self.enabled and self.installed and self.load_error is None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def _get_model(self):
        if not self.enabled:
            raise STTUnavailable("local speech-to-text is disabled (STT_ENABLED=false)")
        if self._model is not None:
            return self._model
        with self._load_lock:
            if self._model is None:
                try:
                    from faster_whisper import WhisperModel
                except ImportError as exc:
                    self.load_error = "faster-whisper is not installed"
                    raise STTUnavailable(self.load_error) from exc
                start = time.perf_counter()
                try:
                    self._model = WhisperModel(self.model_size, device="cpu", compute_type=self.compute_type,
                                               cpu_threads=self.cpu_threads)
                except Exception as exc:  # download failure, blocked binary, bad model name
                    self.load_error = f"could not load Whisper model '{self.model_size}': {exc}"
                    log.exception("Whisper load failed")
                    raise STTUnavailable(self.load_error) from exc
                log.info("Whisper '%s' loaded in %.1fs", self.model_size, time.perf_counter() - start)
        return self._model

    def preload(self) -> None:
        """Load the model in a background thread so the first request is fast."""
        if self.enabled and self.installed:
            threading.Thread(target=self._safe_preload, daemon=True, name="whisper-preload").start()

    def _safe_preload(self) -> None:
        try:
            self._get_model()
        except STTUnavailable:
            pass

    def transcribe(self, audio: bytes, lang: str = "en") -> dict:
        if not audio:
            raise ValueError("empty audio")
        if len(audio) > MAX_AUDIO_BYTES:
            raise ValueError("audio too large")
        if audio[:4] == b"RIFF":
            samples = wav_to_float32(audio)  # raises ValueError on a bad WAV
            if len(samples) > MAX_SECONDS * SAMPLE_RATE:
                samples = samples[: int(MAX_SECONDS * SAMPLE_RATE)]
            source = samples
        else:
            source = io.BytesIO(audio)  # other formats need faster-whisper's PyAV decoder
        model = self._get_model()
        start = time.perf_counter()
        with self._run_lock:
            try:
                segments, info = model.transcribe(
                    source,
                    language="ar" if lang == "ar" else "en",
                    beam_size=self.beam_size,
                    vad_filter=True,  # skip silence
                    condition_on_previous_text=False,
                )
                parts = []
                for seg in segments:  # generator: decoding happens here
                    if seg.start > MAX_SECONDS:
                        break
                    parts.append(seg.text.strip())
            except Exception as exc:
                log.warning("transcription failed: %r", exc)
                raise ValueError("could not decode or transcribe the audio") from exc
        text = " ".join(p for p in parts if p).strip()
        return {
            "text": text,
            "language": info.language,
            "audio_seconds": round(float(info.duration), 2),
            "transcribe_ms": round((time.perf_counter() - start) * 1000, 1),
            "model": self.model_size,
        }
