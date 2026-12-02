import { useState } from 'react';

export default function Composer({ onSend, disabled, placeholder = 'Type a message…', inputRef }) {
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    const value = text.trim();
    if (!value) return;
    const res = await onSend(value);
    if (res?.ok) { setText(''); setError(''); } else setError(res?.message || 'Could not send');
  };
  return (
    <form onSubmit={submit} className="border-t border-navy-100 p-3">
      <div className="flex gap-2">
        <label htmlFor="composer" className="sr-only">Message</label>
        <input id="composer" ref={inputRef} className="input" value={text} maxLength={500} dir="auto"
          onChange={(e) => setText(e.target.value)} placeholder={placeholder} disabled={disabled} autoComplete="off" />
        <button className="btn-primary" disabled={disabled || !text.trim()}>Send</button>
      </div>
      {error && <p className="mt-2 text-sm text-red-600" role="alert">{error}</p>}
    </form>
  );
}
