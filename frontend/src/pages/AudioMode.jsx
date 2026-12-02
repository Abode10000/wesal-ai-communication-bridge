import { useCallback, useEffect, useRef, useState } from 'react';
import Composer from '../components/Composer.jsx';
import MessageList from '../components/MessageList.jsx';
import SessionHeader from '../components/SessionHeader.jsx';
import { useAudioRecorder } from '../hooks/useAudioRecorder.js';
import { useSession } from '../hooks/useSession.js';
import { useSpeechRecognition } from '../hooks/useSpeechRecognition.js';
import { api } from '../lib/api.js';
import { earcons, speak } from '../lib/audio.js';
import { toWav16k } from '../lib/wav.js';

const isTyping = (el) => el && (['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName) || el.isContentEditable);
const ENGINES = { whisper: 'Whisper (offline)', browser: 'Browser (online)' };

export default function AudioMode({ session, lang, setLang, onLeave }) {
  const [autoPlay, setAutoPlay] = useState(true);
  const [announce, setAnnounce] = useState('');
  const [lastIncoming, setLastIncoming] = useState(null);
  const [playing, setPlaying] = useState(false);
  const [blocked, setBlocked] = useState(null);
  const [ttsInfo, setTtsInfo] = useState(null);
  const [engine, setEngine] = useState('browser');
  const [sttStatus, setSttStatus] = useState(null); // from /api/health
  const [transcribing, setTranscribing] = useState(false);
  const [sttInfo, setSttInfo] = useState(null);
  const [notice, setNotice] = useState('');
  const queue = useRef(Promise.resolve());
  const lastPlay = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    let timer;
    let first = true;
    const check = () => api('/health').then((h) => {
      setSttStatus(h.stt);
      if (first && h.stt?.available) setEngine('whisper');
      first = false;
      if (h.stt?.available && !h.stt.loaded) timer = setTimeout(check, 4000); // model still loading
    }).catch(() => {});
    check();
    return () => clearTimeout(timer);
  }, []);

  const play = useCallback((m) => {
    queue.current = queue.current.then(async () => {
      setPlaying(true);
      try {
        const res = await speak(m.text, { lang, token: session.token });
        lastPlay.current = res.play;
        setTtsInfo({ engine: res.engine, ms: res.ms });
        setBlocked(null);
      } catch (err) {
        if (err?.name === 'NotAllowedError') setBlocked(m);
        else { earcons.error(); setAnnounce('Could not play audio for this message.'); }
      } finally {
        setPlaying(false);
      }
    });
  }, [lang, session.token]);

  const onIncoming = useCallback((m) => {
    earcons.incoming();
    setLastIncoming(m);
    setAnnounce(`New message from ${m.sender_name}: ${m.text}`);
    if (autoPlay) play(m);
  }, [autoPlay, play]);

  const { messages, status, otherOnline, error, send } = useSession(session, { lang, onIncoming, onUnauthorized: onLeave });

  const sendText = useCallback(async (text, kind = 'text') => {
    const res = await send(text, kind);
    if (res.ok) { earcons.sent(); setAnnounce(`Sent: ${text}`); setNotice(''); } else { earcons.error(); setAnnounce(`Not sent. ${res.message}`); setNotice(res.message); }
    return res;
  }, [send]);

  // --- Whisper engine: record in the browser, transcribe on the local backend ---
  const onRecorded = useCallback(async (blob, ms) => {
    if (ms < 600 || blob.size < 2000) { setNotice('Recording too short. Press, speak, then press again.'); earcons.error(); return; }
    setTranscribing(true);
    setAnnounce('Transcribing');
    try {
      let wav;
      try {
        wav = await toWav16k(blob);
      } catch {
        setNotice('Could not read the recording. Try again.');
        earcons.error();
        return;
      }
      const form = new FormData();
      form.append('audio', wav, 'speech.wav');
      form.append('lang', lang);
      const started = performance.now();
      const res = await api('/stt', { method: 'POST', body: form, token: session.token });
      setSttInfo({ ms: Math.round(performance.now() - started), audio: res.audio_seconds, model: res.model });
      if (!res.text) { setNotice('No speech was detected. Try again closer to the microphone.'); earcons.error(); return; }
      await sendText(res.text, 'speech');
    } catch (err) {
      earcons.error();
      setNotice(err.status === 503 ? `Whisper is unavailable (${err.message}). Switched to the browser engine.` : err.message);
      if (err.status === 503) setEngine('browser');
    } finally {
      setTranscribing(false);
    }
  }, [lang, session.token, sendText]);

  const recorder = useAudioRecorder({ maxSeconds: 30, onStop: onRecorded });
  const speech = useSpeechRecognition({ lang, onFinal: (text) => text && sendText(text, 'speech') });

  const listening = engine === 'whisper' ? recorder.recording : speech.listening;
  const micError = engine === 'whisper' ? recorder.error : speech.error;

  const toggleMic = useCallback(async () => {
    if (transcribing) return;
    setNotice('');
    if (listening) {
      earcons.stop();
      if (engine === 'whisper') recorder.stop(); else speech.stop();
      return;
    }
    const ok = engine === 'whisper' ? await recorder.start() : speech.start();
    if (ok) { earcons.start(); setAnnounce('Recording. Press again to stop.'); } else earcons.error();
  }, [engine, listening, recorder, speech, transcribing]);

  const replay = useCallback(() => {
    if (lastPlay.current) lastPlay.current().catch(() => lastIncoming && play(lastIncoming));
    else if (lastIncoming) play(lastIncoming);
    else setAnnounce('There is no message to replay yet.');
  }, [lastIncoming, play]);

  useEffect(() => {
    const onKey = (e) => {
      if (blocked) { e.preventDefault(); play(blocked); return; }
      if (isTyping(document.activeElement) || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
      const k = e.key.toLowerCase();
      if (k === ' ' && document.activeElement?.tagName !== 'BUTTON') { e.preventDefault(); toggleMic(); }
      else if (k === 'm') { e.preventDefault(); toggleMic(); }
      else if (k === 'r') { e.preventDefault(); replay(); }
      else if (k === 't') { e.preventDefault(); inputRef.current?.focus(); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [toggleMic, replay, blocked, play]);

  useEffect(() => { if (micError) { earcons.error(); setAnnounce(micError); } }, [micError]);

  const seconds = engine === 'whisper' ? recorder.seconds : null;
  const title = transcribing ? 'Converting speech to text…' : listening ? 'Recording… press Space to stop' : 'Press Space to speak';

  return (
    <div className="min-h-screen bg-navy-50">
      <SessionHeader session={session} modeLabel="Audio Mode" status={status} otherOnline={otherOnline}
        lang={lang} setLang={setLang} onLeave={onLeave} />
      <div className="sr-only" role="status" aria-live="assertive">{announce}</div>

      <main className="mx-auto grid max-w-7xl gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[1.1fr_1fr]">
        <section className="flex flex-col gap-6" aria-label="Speak and listen">
          {blocked && (
            <button onClick={() => play(blocked)} className="btn-primary w-full py-4 text-lg" autoFocus>
              🔊 Press any key to enable audio playback
            </button>
          )}
          {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-red-700" role="alert">{error}</p>}

          <div className="card flex flex-col items-center gap-5 p-8 text-center">
            <button onClick={toggleMic} aria-pressed={listening} disabled={transcribing}
              aria-label={listening ? 'Stop recording' : 'Start recording'}
              className={`relative flex h-44 w-44 items-center justify-center rounded-full text-6xl shadow-lg transition focus-visible:ring-8 focus-visible:ring-teal-200 ${
                listening ? 'bg-teal-500 text-navy-950' : 'bg-navy-900 text-white hover:bg-navy-800'}`}>
              {listening && engine === 'whisper' && (
                <span className="absolute inset-0 rounded-full ring-teal-300 transition-all" aria-hidden="true"
                  style={{ boxShadow: `0 0 0 ${6 + recorder.level * 30}px rgba(45, 212, 191, 0.35)` }} />
              )}
              <span aria-hidden="true">{transcribing ? '…' : listening ? '■' : '🎙️'}</span>
            </button>
            <div>
              <p className="text-2xl font-bold">{title}</p>
              <p className="mt-1 text-slate-600">
                {listening && seconds != null ? `${seconds}s / 30s · pauses are fine` : 'Press once to start and once to stop. Your words are sent as text.'}
              </p>
            </div>
            {engine === 'browser' && speech.interim && (
              <p className="w-full rounded-xl bg-navy-50 px-4 py-3 text-xl italic text-navy-700" dir="auto">{speech.interim}</p>
            )}
            {(micError || notice) && <p className="w-full rounded-xl bg-amber-50 px-4 py-3 text-amber-800" role="alert">{micError || notice}</p>}

            <fieldset className="flex flex-wrap items-center justify-center gap-2 text-sm">
              <legend className="sr-only">Speech recognition engine</legend>
              {Object.entries(ENGINES).map(([key, label]) => {
                const disabled = listening || transcribing || (key === 'whisper' && !sttStatus?.available);
                return (
                  <label key={key} className={`cursor-pointer rounded-full border px-3 py-1.5 ${engine === key ? 'border-teal-500 bg-teal-50 font-semibold' : 'border-navy-100'} ${disabled && engine !== key ? 'opacity-50' : ''}`}>
                    <input type="radio" name="engine" className="sr-only" checked={engine === key} disabled={disabled} onChange={() => setEngine(key)} />
                    {label}
                  </label>
                );
              })}
            </fieldset>
            <p className="text-xs text-slate-500">
              {sttStatus?.available
                ? `Whisper ${sttStatus.model} runs on this computer${sttStatus.loaded ? '' : ' (loading model…)'}${sttInfo ? ` · last: ${sttInfo.audio}s audio in ${sttInfo.ms} ms` : ''}`
                : `Whisper unavailable${sttStatus?.error ? `: ${sttStatus.error}` : ' (install faster-whisper)'}. Using the browser engine.`}
            </p>
          </div>

          <div className="card p-6" aria-labelledby="incoming-title">
            <div className="flex items-center justify-between gap-3">
              <h2 id="incoming-title" className="text-lg font-bold">Last message received</h2>
              {playing && <span className="text-sm font-semibold text-teal-700">🔊 Playing…</span>}
            </div>
            <p className="mt-3 min-h-[3rem] text-3xl font-semibold" dir="auto">
              {lastIncoming ? lastIncoming.text : <span className="text-xl font-normal text-slate-400">Nothing yet</span>}
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <button onClick={replay} className="btn-navy px-6 py-3 text-lg" disabled={!lastIncoming}>↻ Replay (R)</button>
              <label className="flex items-center gap-2 text-base">
                <input type="checkbox" className="h-5 w-5 accent-teal-600" checked={autoPlay} onChange={(e) => setAutoPlay(e.target.checked)} />
                Read incoming messages aloud
              </label>
              {ttsInfo && <span className="text-sm text-slate-500">Voice: {ttsInfo.engine === 'edge-tts' ? 'Edge neural' : 'browser'} · {ttsInfo.ms} ms</span>}
            </div>
          </div>

          <div className="card p-5 text-sm text-slate-700">
            <h2 className="mb-2 font-bold text-navy-900">Keyboard shortcuts</h2>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
              <dt className="font-mono font-bold">Space / M</dt><dd>Start recording, press again to stop and send</dd>
              <dt className="font-mono font-bold">R</dt><dd>Replay the last message</dd>
              <dt className="font-mono font-bold">T</dt><dd>Type a message instead</dd>
            </dl>
          </div>
        </section>

        <section className="card flex max-h-[calc(100vh-7rem)] min-h-[28rem] flex-col" aria-labelledby="history-title">
          <h2 id="history-title" className="border-b border-navy-100 px-4 py-3 font-bold">Conversation</h2>
          <div className="flex-1 overflow-y-auto">
            <MessageList messages={messages} selfRole={session.role} onReplay={play} />
          </div>
          <Composer onSend={(t) => sendText(t)} disabled={status !== 'online'} inputRef={inputRef} placeholder="Type a message (press T)…" />
        </section>
      </main>
    </div>
  );
}
