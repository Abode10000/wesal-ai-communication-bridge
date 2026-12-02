import { useCallback, useEffect, useRef, useState } from 'react';

const MIC_ERRORS = {
  NotAllowedError: 'Microphone permission was denied. Allow it in the browser address bar.',
  NotFoundError: 'No microphone was found on this device.',
  NotReadableError: 'The microphone is in use by another application.',
};

function pickMimeType() {
  const types = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'];
  return types.find((t) => window.MediaRecorder?.isTypeSupported?.(t)) || '';
}

/**
 * Press-to-start / press-to-stop microphone recorder. Keeps recording through
 * pauses, shows elapsed time and input level, and stops itself after maxSeconds.
 * The recording lives only in memory and is handed to onStop(blob, ms).
 */
export function useAudioRecorder({ maxSeconds = 30, onStop }) {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [level, setLevel] = useState(0);
  const [error, setError] = useState('');
  const ref = useRef({});
  const stopCb = useRef(onStop);
  stopCb.current = onStop;

  const cleanup = useCallback(() => {
    const r = ref.current;
    cancelAnimationFrame(r.raf);
    clearInterval(r.timer);
    r.stream?.getTracks().forEach((t) => t.stop());
    r.ctx?.close().catch(() => {});
    ref.current = {};
    setLevel(0);
  }, []);

  useEffect(() => () => { ref.current.recorder?.state === 'recording' && ref.current.recorder.stop(); cleanup(); }, [cleanup]);

  const stop = useCallback(() => {
    const rec = ref.current.recorder;
    if (rec && rec.state === 'recording') rec.stop();
  }, []);

  const start = useCallback(async () => {
    if (ref.current.recorder) return true;
    setError('');
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError('Audio recording is not supported in this browser. Use Chrome or Edge.');
      return false;
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    } catch (err) {
      setError(MIC_ERRORS[err.name] || `Could not open the microphone (${err.message}).`);
      return false;
    }
    const mimeType = pickMimeType();
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    const chunks = [];
    const startedAt = performance.now();
    recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = () => {
      const ms = performance.now() - startedAt;
      const blob = new Blob(chunks, { type: recorder.mimeType || 'audio/webm' });
      cleanup();
      setRecording(false);
      stopCb.current?.(blob, ms);
    };

    // Input level meter
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const data = new Uint8Array(analyser.fftSize);
    const tick = () => {
      analyser.getByteTimeDomainData(data);
      let sum = 0;
      for (const v of data) sum += ((v - 128) / 128) ** 2;
      setLevel(Math.min(1, Math.sqrt(sum / data.length) * 4));
      ref.current.raf = requestAnimationFrame(tick);
    };

    ref.current = { recorder, stream, ctx };
    ref.current.raf = requestAnimationFrame(tick);
    ref.current.timer = setInterval(() => {
      const s = (performance.now() - startedAt) / 1000;
      setSeconds(Math.floor(s));
      if (s >= maxSeconds) recorder.stop();
    }, 250);
    setSeconds(0);
    recorder.start(250);
    setRecording(true);
    return true;
  }, [cleanup, maxSeconds]);

  return { recording, seconds, level, error, start, stop };
}
