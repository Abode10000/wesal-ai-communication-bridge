import { useCallback, useEffect, useRef, useState } from 'react';
import Composer from '../components/Composer.jsx';
import MessageList from '../components/MessageList.jsx';
import SampleRecorder from '../components/SampleRecorder.jsx';
import SessionHeader from '../components/SessionHeader.jsx';
import SignPanel from '../components/SignPanel.jsx';
import { useHandTracking } from '../hooks/useHandTracking.js';
import { useSession } from '../hooks/useSession.js';
import { api } from '../lib/api.js';
import { GESTURE_ICONS, SEND_GESTURE } from '../lib/gestures.js';

const isTyping = (el) => el && ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName);
const MAX_WORDS = 12;
const AUTO_SEND_MS = 3000; // send after 3 s with no new gesture

function HoldRing({ progress, icon }) {
  const r = 34;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative h-20 w-20 shrink-0">
      <svg viewBox="0 0 80 80" className="absolute inset-0 -rotate-90" aria-hidden="true">
        <circle cx="40" cy="40" r={r} fill="none" stroke="#e3eaf4" strokeWidth="6" />
        <circle cx="40" cy="40" r={r} fill="none" stroke="#14b8a6" strokeWidth="6" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - progress)} style={{ transition: 'stroke-dashoffset 120ms linear' }} />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-4xl" aria-hidden="true">{icon}</span>
    </div>
  );
}

export default function VisualMode({ session, lang, setLang, onLeave }) {
  const [cameraOn, setCameraOn] = useState(true);
  const [vocabulary, setVocabulary] = useState([]);
  const [prediction, setPrediction] = useState(null);
  const [draft, setDraft] = useState([]); // [{label, phrase, confidence}]
  const [notice, setNotice] = useState('');
  const [lastIncoming, setLastIncoming] = useState(null);
  const [flash, setFlash] = useState(false);
  const [rtt, setRtt] = useState(null);
  const sentAt = useRef(new Map());
  const frameSink = useRef(null);
  const draftRef = useRef(draft);
  draftRef.current = draft;
  const [autoSend, setAutoSend] = useState(true);
  const [countdown, setCountdown] = useState(0); // 0..1 of the auto-send wait
  const deadline = useRef(null);

  useEffect(() => {
    api(`/gestures?lang=${lang}`).then((d) => setVocabulary(d.gestures)).catch(() => {});
  }, [lang]);

  const onIncoming = useCallback((m) => {
    setLastIncoming(m);
    setFlash(true);
    setTimeout(() => setFlash(false), 1200);
  }, []);

  const { messages, status, otherOnline, error, send, socketRef } = useSession(session, { lang, onIncoming, onUnauthorized: onLeave });

  useEffect(() => {
    const last = [...messages].reverse().find((m) => m.sender_role !== session.role);
    if (last && !lastIncoming) setLastIncoming(last);
  }, [messages, session.role, lastIncoming]);

  const sendDraft = useCallback(async () => {
    const words = draftRef.current;
    if (!words.length) { setNotice(`Make some gestures first. Hold ${GESTURE_ICONS[SEND_GESTURE]} to send.`); return; }
    const text = words.map((w) => w.phrase).join(lang === 'ar' ? '، ' : ', ');
    const confidence = words.reduce((s, w) => s + w.confidence, 0) / words.length;
    const res = await send(text, 'gesture', { gesture: words.map((w) => w.label).join(','), confidence });
    if (res.ok) { setDraft([]); setNotice(`Sent “${text}”`); } else setNotice(res.error === 'duplicate_message' ? 'Already sent' : res.message);
  }, [lang, send]);

  const undo = useCallback(() => setDraft((d) => d.slice(0, -1)), []);
  const clear = useCallback(() => setDraft([]), []);

  const onStable = useCallback((g) => {
    if (g.label === SEND_GESTURE) { sendDraft(); return; }
    setDraft((d) => (d.length >= MAX_WORDS ? d : [...d, g]));
    setNotice('');
  }, [sendDraft]);

  useEffect(() => {
    const socket = socketRef.current;
    if (!socket) return undefined;
    const onPrediction = (p) => {
      const t = sentAt.current.get(p.frame_id);
      if (t) {
        sentAt.current.delete(p.frame_id);
        setRtt((prev) => Math.round(prev == null ? performance.now() - t : prev * 0.8 + (performance.now() - t) * 0.2));
      }
      setPrediction(p);
      // A new gesture is forming (ring filling): the user is still signing, so restart the wait.
      if (deadline.current && p.label && p.hold > 0 && p.hold < 1) deadline.current = performance.now() + AUTO_SEND_MS;
      if (p.stable) onStable(p.stable);
    };
    socket.on('prediction', onPrediction);
    return () => socket.off('prediction', onPrediction);
  }, [socketRef, onStable]);

  const onFrame = useCallback((frame) => {
    frameSink.current?.(frame);
    const socket = socketRef.current;
    if (!socket?.connected) return;
    sentAt.current.set(frame.frame_id, performance.now());
    if (sentAt.current.size > 60) sentAt.current.delete(sentAt.current.keys().next().value);
    socket.emit('landmarks', { frame_id: frame.frame_id, landmarks: frame.landmarks, aspect: frame.aspect, handedness: frame.handedness });
  }, [socketRef]);

  const cam = useHandTracking({ enabled: cameraOn, onFrame });

  // Auto-send: every change to the sentence (new word, undo) restarts a 3 s wait.
  useEffect(() => {
    deadline.current = draft.length ? performance.now() + AUTO_SEND_MS : null;
    setCountdown(0);
  }, [draft]);

  useEffect(() => {
    if (!autoSend) { setCountdown(0); return undefined; }
    const id = setInterval(() => {
      if (!deadline.current || !draftRef.current.length) { setCountdown(0); return; }
      const left = deadline.current - performance.now();
      if (left <= 0) {
        deadline.current = null;
        setCountdown(0);
        sendDraft();
      } else {
        setCountdown(1 - left / AUTO_SEND_MS);
      }
    }, 100);
    return () => clearInterval(id);
  }, [autoSend, sendDraft]);

  useEffect(() => { if (!cam.handVisible) setPrediction((p) => (p ? { ...p, label: null, hold: 0 } : p)); }, [cam.handVisible]);

  useEffect(() => {
    const onKey = (e) => {
      if (isTyping(document.activeElement)) return;
      if (e.key === 'Enter' && draftRef.current.length) { e.preventDefault(); sendDraft(); }
      else if (e.key === 'Backspace') { e.preventDefault(); undo(); }
      else if (e.key === 'Escape') clear();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [sendDraft, undo, clear]);

  const live = prediction?.label ? prediction : null;
  const confPct = live ? Math.round(live.confidence * 100) : 0;
  const hold = live?.accepted ? live.hold ?? 0 : 0;
  const isSend = live?.label === SEND_GESTURE;
  const sentence = draft.map((w) => w.phrase).join(lang === 'ar' ? '، ' : ', ');

  return (
    <div className="min-h-screen bg-navy-50">
      <SessionHeader session={session} modeLabel="Visual Mode" status={status} otherOnline={otherOnline}
        lang={lang} setLang={setLang} onLeave={onLeave} />

      <main className="mx-auto grid max-w-7xl gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[1.15fr_1fr]">
        <section className="flex flex-col gap-6" aria-label="Gesture recognition">
          {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-red-700" role="alert">{error}</p>}
          <div className="card overflow-hidden">
            <div className="relative aspect-[4/3] bg-navy-950">
              <video ref={cam.videoRef} className="mirror absolute inset-0 h-full w-full object-cover" playsInline muted />
              <canvas ref={cam.canvasRef} className="mirror absolute inset-0 h-full w-full object-cover" />
              {cam.state !== 'running' && (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-6 text-center text-white">
                  {cam.state === 'loading' && <p className="text-lg">Starting camera and loading the hand model…</p>}
                  {cam.state === 'idle' && <p className="text-lg">Camera is off.</p>}
                  {cam.state === 'error' && (
                    <>
                      <p className="max-w-md text-lg" role="alert">{cam.error}</p>
                      <button className="btn-primary" onClick={cam.retry}>Try again</button>
                    </>
                  )}
                </div>
              )}
              {cam.state === 'running' && (
                <div className="absolute left-3 top-3 flex gap-2 text-xs font-semibold">
                  <span className={`rounded-full px-2.5 py-1 ${cam.handVisible ? 'bg-teal-400 text-navy-950' : 'bg-navy-900/80 text-white'}`}>
                    {cam.handVisible ? 'Hand detected' : 'No hand'}
                  </span>
                  <span className="rounded-full bg-navy-900/80 px-2.5 py-1 text-white">● Live · not recorded</span>
                </div>
              )}
            </div>

            <div className="grid gap-4 p-5 sm:grid-cols-[1fr_auto]">
              <div aria-live="polite">
                <div className="text-sm font-semibold text-slate-500">Recognised gesture · hold to add</div>
                <div className="mt-2 flex items-center gap-4">
                  <HoldRing progress={hold} icon={live ? GESTURE_ICONS[live.label] : '·'} />
                  <div>
                    <div className="text-2xl font-bold">{live ? (isSend ? 'Send sentence' : live.phrase) : '—'}</div>
                    <div className="text-sm text-slate-500">
                      {live ? `${live.label} · ${confPct}%${live.accepted ? '' : ' · too uncertain'}` : 'Show a supported gesture'}
                    </div>
                  </div>
                </div>
              </div>
              <div className="flex flex-col gap-2 text-sm">
                <button className="btn-ghost" onClick={() => setCameraOn((v) => !v)}>{cameraOn ? 'Turn camera off' : 'Turn camera on'}</button>
                <dl className="text-xs text-slate-500">
                  <div>MediaPipe: {cam.detectMs ?? '–'} ms/frame</div>
                  <div>Classify round-trip: {rtt ?? '–'} ms</div>
                  <div>Classifier: {prediction?.backend ?? '–'}</div>
                </dl>
              </div>
            </div>

            <div className="border-t border-teal-200 bg-teal-50 px-5 py-4">
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-teal-800">Your sentence</h2>
                <span className="text-xs text-slate-600">
                  {autoSend ? 'Sends 3 s after your last gesture · ' : ''}Hold {GESTURE_ICONS[SEND_GESTURE]} or press Enter to send now
                </span>
              </div>
              <div className="mt-2 flex min-h-[3.5rem] flex-wrap items-center gap-2" aria-live="polite">
                {draft.length === 0 && <span className="text-slate-500">Hold a gesture for about a second to add its word.</span>}
                {draft.map((w, i) => (
                  <span key={`${w.label}-${i}`} className="flex items-center gap-1.5 rounded-full bg-white px-3 py-1.5 text-lg font-semibold ring-1 ring-teal-200" dir="auto">
                    <span aria-hidden="true">{GESTURE_ICONS[w.label]}</span>{w.phrase}
                  </span>
                ))}
              </div>
              {autoSend && draft.length > 0 && (
                <div className="mt-3" aria-hidden="true">
                  <div className="h-2 w-full overflow-hidden rounded-full bg-white ring-1 ring-teal-200">
                    <div className="h-2 rounded-full bg-teal-500" style={{ width: `${Math.round(countdown * 100)}%`, transition: 'width 100ms linear' }} />
                  </div>
                  <div className="mt-1 text-xs text-slate-600">
                    {countdown > 0 ? `Sending in ${Math.max(0, Math.ceil((1 - countdown) * AUTO_SEND_MS / 1000))} s… make another gesture to keep adding` : 'Waiting…'}
                  </div>
                </div>
              )}
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button className="btn-primary" onClick={sendDraft} disabled={!draft.length || status !== 'online'}>Send (Enter)</button>
                <button className="btn-ghost" onClick={undo} disabled={!draft.length}>Undo (Backspace)</button>
                <button className="btn-ghost" onClick={clear} disabled={!draft.length}>Clear (Esc)</button>
                <label className="ml-auto flex items-center gap-2 text-sm">
                  <input type="checkbox" className="h-4 w-4 accent-teal-600" checked={autoSend} onChange={(e) => setAutoSend(e.target.checked)} />
                  Auto-send after 3 s
                </label>
                {sentence && <span className="sr-only">Current sentence: {sentence}</span>}
              </div>
              {notice && <p className="mt-2 text-sm text-navy-700" role="status">{notice}</p>}
            </div>
          </div>

          <div className="card p-5">
            <h2 className="font-bold">Supported gestures</h2>
            <ul className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
              {vocabulary.map((g) => (
                <li key={g.label} title={g.description}
                  className={`flex items-center gap-2 rounded-xl border px-3 py-2 ${live?.label === g.label ? 'border-teal-500 bg-teal-50' : 'border-navy-100'}`}>
                  <span className="text-2xl" aria-hidden="true">{GESTURE_ICONS[g.label]}</span>
                  <span className="text-sm font-semibold" dir="auto">{g.label === SEND_GESTURE ? 'Send sentence' : g.phrase}</span>
                </li>
              ))}
            </ul>
          </div>

          <SampleRecorder vocabulary={vocabulary} token={session.token} frameSink={frameSink} handVisible={cam.handVisible} />
        </section>

        <section className="flex flex-col gap-6">
          <div className={`card p-6 transition ${flash ? 'ring-4 ring-teal-400' : ''}`} aria-live="polite" aria-labelledby="incoming-title">
            <h2 id="incoming-title" className="mb-3 text-sm font-semibold uppercase tracking-wide text-teal-700">From your partner</h2>
            <SignPanel message={lastIncoming} vocabulary={vocabulary.filter((g) => g.label !== SEND_GESTURE)} />
          </div>
          <div className="card flex max-h-[34rem] min-h-[22rem] flex-col">
            <h2 className="border-b border-navy-100 px-4 py-3 font-bold">Conversation</h2>
            <div className="flex-1 overflow-y-auto"><MessageList messages={messages} selfRole={session.role} /></div>
            <Composer onSend={send} disabled={status !== 'online'} />
          </div>
        </section>
      </main>
    </div>
  );
}
