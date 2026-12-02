import { useState } from 'react';
import Logo from './Logo.jsx';
import { LANGS } from '../lib/session.js';

const STATUS = {
  online: ['bg-teal-400', 'Connected'],
  connecting: ['bg-amber-400', 'Connecting'],
  offline: ['bg-slate-400', 'Offline'],
  error: ['bg-red-500', 'Connection error'],
};

export default function SessionHeader({ session, modeLabel, status, otherOnline, lang, setLang, onLeave }) {
  const [copied, setCopied] = useState(false);
  const [dot, text] = STATUS[status] || STATUS.offline;
  const copy = async () => {
    try { await navigator.clipboard.writeText(session.code); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { /* ignore */ }
  };
  return (
    <header className="bg-navy-900 text-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <Logo />
          <div>
            <div className="text-lg font-bold leading-tight">Wesal</div>
            <div className="text-xs text-teal-300">{modeLabel}</div>
          </div>
        </div>
        <button onClick={copy} className="rounded-lg bg-navy-800 px-3 py-1.5 text-sm hover:bg-navy-700" aria-label={`Session code ${session.code.split('').join(' ')}. Copy to clipboard`}>
          Session <span className="font-mono font-bold tracking-widest text-teal-300">{session.code}</span>
          <span className="ml-2 text-xs text-slate-300">{copied ? 'Copied' : 'Copy'}</span>
        </button>
        <div className="flex items-center gap-4 text-sm" role="status" aria-live="polite">
          <span className="flex items-center gap-2"><span className={`h-2.5 w-2.5 rounded-full ${dot}`} />{text}</span>
          <span className="flex items-center gap-2">
            <span className={`h-2.5 w-2.5 rounded-full ${otherOnline ? 'bg-teal-400' : 'bg-slate-500'}`} />
            {otherOnline ? 'Partner online' : 'Waiting for partner'}
          </span>
        </div>
        <div className="ml-auto flex items-center gap-2">
          <label htmlFor="lang" className="sr-only">Speech language</label>
          <select id="lang" value={lang} onChange={(e) => setLang(e.target.value)}
            className="rounded-lg border border-navy-700 bg-navy-800 px-2 py-1.5 text-sm">
            {Object.entries(LANGS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
          <button onClick={onLeave} className="rounded-lg border border-navy-700 px-3 py-1.5 text-sm hover:bg-navy-800">Leave</button>
        </div>
      </div>
    </header>
  );
}
