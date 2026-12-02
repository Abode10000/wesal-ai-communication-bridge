import { useState } from 'react';
import Logo from '../components/Logo.jsx';
import { api } from '../lib/api.js';

const MODES = {
  audio: {
    title: 'Audio Mode',
    who: 'For blind and low-vision users',
    icon: '🎙️',
    points: ['Speak and your words are sent as text', 'Incoming messages are read aloud', 'Full keyboard and screen-reader support'],
  },
  visual: {
    title: 'Visual Mode',
    who: 'For deaf and hard-of-hearing users',
    icon: '🖐️',
    points: ['Hand gestures recognised by webcam', 'Type messages or confirm gestures', 'Incoming speech shown as text and signs'],
  },
};

const PIPELINE = ['Webcam', 'MediaPipe landmarks', 'Gesture classifier', 'Confidence filter', 'Text', 'Speech'];

export default function Landing({ onJoined }) {
  const initialCode = new URLSearchParams(window.location.search).get('join') || '';
  const [tab, setTab] = useState(initialCode ? 'join' : 'new');
  const [mode, setMode] = useState('audio');
  const [code, setCode] = useState(initialCode.toUpperCase());
  const [name, setName] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const sessionCode = tab === 'new' ? (await api('/sessions', { method: 'POST' })).code : code.trim().toUpperCase();
      if (!/^[A-Z0-9]{6}$/.test(sessionCode)) throw new Error('Session codes have 6 letters or digits.');
      const joined = await api(`/sessions/${sessionCode}/join`, { method: 'POST', body: { role: mode, name } });
      onJoined({ token: joined.token, code: joined.session_code, role: joined.role, name: joined.name });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen">
      <section className="bg-navy-900 text-white">
        <div className="mx-auto max-w-6xl px-4 pb-16 pt-6 sm:px-6">
          <nav className="flex items-center gap-3">
            <Logo className="h-10 w-10" />
            <span className="text-xl font-bold">Wesal</span>
            <span className="ml-2 hidden text-sm text-slate-300 sm:inline">وصال · AI Communication Bridge</span>
          </nav>
          <div className="mt-14 grid items-center gap-10 lg:grid-cols-2">
            <div>
              <p className="mb-3 inline-block rounded-full bg-navy-800 px-3 py-1 text-sm text-teal-300">Speech · Text · Gestures · Audio</p>
              <h1 className="text-4xl font-bold leading-tight sm:text-5xl">
                Real-time conversation between <span className="text-teal-300">blind</span> and <span className="text-teal-300">deaf</span> people.
              </h1>
              <p className="mt-5 max-w-xl text-lg text-slate-300">
                Wesal turns speech into text and hand gestures into spoken audio, so two people who share no common channel can talk directly in one live session.
              </p>
              <ol className="mt-8 flex flex-wrap items-center gap-2 text-sm" aria-label="Gesture pipeline">
                {PIPELINE.map((step, i) => (
                  <li key={step} className="flex items-center gap-2">
                    <span className="rounded-lg bg-navy-800 px-2.5 py-1 text-slate-200">{step}</span>
                    {i < PIPELINE.length - 1 && <span className="text-teal-400" aria-hidden="true">→</span>}
                  </li>
                ))}
              </ol>
            </div>

            <form onSubmit={submit} className="card p-6 text-navy-900" aria-labelledby="start-title">
              <h2 id="start-title" className="text-xl font-bold">Start a conversation</h2>
              <div className="mt-4 grid grid-cols-2 rounded-xl bg-navy-50 p-1" role="tablist">
                {[['new', 'Create session'], ['join', 'Join with code']].map(([k, label]) => (
                  <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
                    className={`rounded-lg py-2 text-sm font-semibold ${tab === k ? 'bg-white shadow text-navy-900' : 'text-navy-600'}`}>
                    {label}
                  </button>
                ))}
              </div>

              {tab === 'join' && (
                <div className="mt-4">
                  <label htmlFor="code" className="label">Session code</label>
                  <input id="code" className="input font-mono text-lg uppercase tracking-[0.3em]" maxLength={6} required
                    value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="ABC234" autoComplete="off" />
                </div>
              )}

              <fieldset className="mt-4">
                <legend className="label">Choose your mode</legend>
                <div className="grid gap-3 sm:grid-cols-2">
                  {Object.entries(MODES).map(([k, m]) => (
                    <label key={k} className={`cursor-pointer rounded-xl border-2 p-3 transition ${mode === k ? 'border-teal-500 bg-teal-50' : 'border-navy-100 hover:border-navy-600'}`}>
                      <input type="radio" name="mode" value={k} checked={mode === k} onChange={() => setMode(k)} className="sr-only" />
                      <span className="text-2xl" aria-hidden="true">{m.icon}</span>
                      <span className="mt-1 block font-bold">{m.title}</span>
                      <span className="block text-sm text-slate-600">{m.who}</span>
                    </label>
                  ))}
                </div>
              </fieldset>

              <div className="mt-4">
                <label htmlFor="name" className="label">Display name <span className="font-normal text-slate-500">(optional)</span></label>
                <input id="name" className="input" maxLength={40} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Sara" />
              </div>

              {error && <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{error}</p>}
              <button className="btn-primary mt-5 w-full py-3 text-base" disabled={busy}>
                {busy ? 'Connecting…' : `${tab === 'new' ? 'Create session' : 'Join session'} in ${MODES[mode].title}`}
              </button>
            </form>
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-6 px-4 py-14 sm:px-6 md:grid-cols-2">
        {Object.entries(MODES).map(([k, m]) => (
          <article key={k} className="card p-6">
            <div className="flex items-center gap-3">
              <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-navy-900 text-2xl" aria-hidden="true">{m.icon}</span>
              <div>
                <h3 className="text-lg font-bold">{m.title}</h3>
                <p className="text-sm text-teal-700">{m.who}</p>
              </div>
            </div>
            <ul className="mt-4 space-y-2 text-slate-700">
              {m.points.map((p) => <li key={p} className="flex gap-2"><span className="text-teal-500" aria-hidden="true">✓</span>{p}</li>)}
            </ul>
          </article>
        ))}
        <p className="text-sm text-slate-500 md:col-span-2">
          Open the session in a second tab or on a second device with the same code to talk to your partner. Video and audio are processed live and never recorded.
        </p>
      </section>
    </div>
  );
}
