import { useEffect, useRef, useState } from 'react';
import { api } from '../lib/api.js';

const DURATION_MS = 3000;

/** Records labelled landmark frames (never images) for training a custom classifier. */
export default function SampleRecorder({ vocabulary, token, frameSink, handVisible }) {
  const [label, setLabel] = useState('OPEN_PALM');
  const [phase, setPhase] = useState('idle'); // idle | countdown | recording | saving
  const [count, setCount] = useState(3);
  const [saved, setSaved] = useState({});
  const [message, setMessage] = useState('');
  const timers = useRef([]);

  useEffect(() => () => { timers.current.forEach(clearTimeout); frameSink.current = null; }, [frameSink]);

  const record = () => {
    setMessage('');
    setPhase('countdown');
    [3, 2, 1].forEach((n, i) => timers.current.push(setTimeout(() => setCount(n), i * 1000)));
    timers.current.push(setTimeout(() => {
      const frames = [];
      frameSink.current = (f) => { if (f.landmarks) frames.push({ landmarks: f.landmarks, aspect: f.aspect, handedness: f.handedness }); };
      setPhase('recording');
      timers.current.push(setTimeout(async () => {
        frameSink.current = null;
        setPhase('saving');
        if (frames.length < 5) { setMessage('Too few hand frames captured. Keep your hand in view.'); setPhase('idle'); return; }
        try {
          const takeId = `${label}-${Date.now().toString(36)}`;
          const res = await api('/samples', { method: 'POST', token, body: { label, take_id: takeId, samples: frames } });
          setSaved((s) => ({ ...s, [label]: (s[label] || 0) + res.saved }));
          setMessage(`Saved ${res.saved} frames for ${label}.`);
        } catch (err) {
          setMessage(err.message);
        }
        setPhase('idle');
      }, DURATION_MS));
    }, 3000));
  };

  return (
    <details className="card p-5">
      <summary className="cursor-pointer font-bold">Record training samples <span className="font-normal text-slate-500">(optional)</span></summary>
      <p className="mt-2 text-sm text-slate-600">
        Saves only the 21 hand-landmark coordinates per frame. Record several 3-second takes per gesture, then run
        <code className="mx-1 rounded bg-navy-50 px-1">python -m scripts.train_gesture_model</code> in backend/ to train and evaluate a model.
      </p>
      <div className="mt-3 flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor="rec-label" className="label">Gesture</label>
          <select id="rec-label" className="input" value={label} onChange={(e) => setLabel(e.target.value)} disabled={phase !== 'idle'}>
            {vocabulary.map((g) => <option key={g.label} value={g.label}>{g.label} ({g.phrase})</option>)}
          </select>
        </div>
        <button className="btn-navy" onClick={record} disabled={phase !== 'idle' || !handVisible}>
          {phase === 'countdown' ? `Starting in ${count}…` : phase === 'recording' ? 'Recording…' : phase === 'saving' ? 'Saving…' : 'Record 3-second take'}
        </button>
      </div>
      {!handVisible && phase === 'idle' && <p className="mt-2 text-sm text-slate-500">Show your hand to the camera to enable recording.</p>}
      {message && <p className="mt-2 text-sm text-navy-700" role="status">{message}</p>}
      {Object.keys(saved).length > 0 && (
        <p className="mt-2 text-sm text-slate-600">This session: {Object.entries(saved).map(([k, v]) => `${k} ${v}`).join(' · ')}</p>
      )}
    </details>
  );
}
