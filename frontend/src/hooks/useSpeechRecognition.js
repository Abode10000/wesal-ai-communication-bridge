import { useCallback, useEffect, useRef, useState } from 'react';
import { LANGS } from '../lib/session.js';

const Recognition = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition);

const ERRORS = {
  'not-allowed': 'Microphone permission was denied. Allow it in the browser address bar.',
  'service-not-allowed': 'Speech recognition is blocked in this browser.',
  'audio-capture': 'No microphone was found.',
  network: 'Browser speech recognition lost its internet connection. Switch to the Whisper (offline) engine.',
  'no-speech': 'No speech detected. Try again.',
};

/**
 * Browser (Web Speech API) engine, used as a fallback when local Whisper is not
 * available. Press to start, press again to stop; pauses do not end it. The full
 * text is delivered once to onFinal when it stops.
 */
export function useSpeechRecognition({ lang, onFinal }) {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState('');
  const [error, setError] = useState('');
  const recRef = useRef(null);
  const finalRef = useRef(onFinal);
  finalRef.current = onFinal;

  useEffect(() => () => recRef.current?.abort(), []);

  const start = useCallback(() => {
    if (!Recognition) {
      setError('Speech recognition is not supported in this browser. Use Chrome or Edge, or type instead.');
      return false;
    }
    recRef.current?.abort();
    const rec = new Recognition();
    rec.lang = LANGS[lang]?.speech || 'en-US';
    rec.interimResults = true;
    rec.continuous = true;
    const startedAt = performance.now();
    let finalText = '';
    rec.onstart = () => { setListening(true); setError(''); setInterim(''); };
    rec.onresult = (e) => {
      let pending = '';
      for (let i = e.resultIndex; i < e.results.length; i += 1) {
        const r = e.results[i];
        if (r.isFinal) finalText += `${r[0].transcript.trim()} `;
        else pending += r[0].transcript;
      }
      setInterim(`${finalText}${pending}`.trim());
    };
    rec.onerror = (e) => { if (e.error !== 'aborted') setError(ERRORS[e.error] || `Speech error: ${e.error}`); };
    rec.onend = () => {
      setListening(false);
      setInterim('');
      const text = finalText.trim();
      if (text) finalRef.current?.(text, { ms: Math.round(performance.now() - startedAt) });
    };
    recRef.current = rec;
    rec.start();
    return true;
  }, [lang]);

  const stop = useCallback(() => recRef.current?.stop(), []);

  return { supported: Boolean(Recognition), listening, interim, error, start, stop };
}
