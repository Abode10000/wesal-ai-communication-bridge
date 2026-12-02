// Earcons (short audio cues) and text-to-speech playback with fallback.
import { api } from './api.js';
import { LANGS } from './session.js';

let ctx;
function tone(freqs, duration = 0.12) {
  try {
    ctx ??= new (window.AudioContext || window.webkitAudioContext)();
    let t = ctx.currentTime;
    for (const f of freqs) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.frequency.value = f;
      gain.gain.setValueAtTime(0.0001, t);
      gain.gain.exponentialRampToValueAtTime(0.2, t + 0.01);
      gain.gain.exponentialRampToValueAtTime(0.0001, t + duration);
      osc.connect(gain).connect(ctx.destination);
      osc.start(t);
      osc.stop(t + duration);
      t += duration * 0.9;
    }
  } catch { /* audio unavailable */ }
}

export const earcons = {
  start: () => tone([660, 880]),
  stop: () => tone([880, 660]),
  incoming: () => tone([523, 784], 0.15),
  sent: () => tone([784], 0.1),
  error: () => tone([220, 180], 0.2),
};

function browserSpeak(text, lang) {
  return new Promise((resolve, reject) => {
    if (!('speechSynthesis' in window)) return reject(new Error('No speech synthesis available'));
    const u = new SpeechSynthesisUtterance(text);
    u.lang = LANGS[lang]?.speech || 'en-US';
    u.onend = resolve;
    u.onerror = (e) => reject(new Error(e.error || 'speech synthesis failed'));
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  });
}

/**
 * Speak text using the server's Edge-TTS voice, falling back to the browser voice.
 * Resolves after playback ends with { engine, ms, play }; play() replays the same audio.
 */
export async function speak(text, { lang = 'en', token } = {}) {
  const started = performance.now();
  try {
    const res = await api('/tts', { method: 'POST', body: { text, lang }, token, raw: true });
    const url = URL.createObjectURL(await res.blob());
    const audio = new Audio(url);
    const ms = Math.round(performance.now() - started);
    // Resolves when playback finishes so callers can queue messages.
    const play = () => new Promise((resolve, reject) => {
      audio.currentTime = 0;
      audio.onended = resolve;
      audio.onerror = () => reject(new Error('audio playback failed'));
      audio.play().catch(reject);
    });
    await play();
    return { engine: 'edge-tts', ms, play };
  } catch (err) {
    if (err?.name === 'NotAllowedError') throw err; // autoplay blocked: caller asks for a key press
    await browserSpeak(text, lang);
    return { engine: 'browser', ms: Math.round(performance.now() - started), play: () => browserSpeak(text, lang) };
  }
}
