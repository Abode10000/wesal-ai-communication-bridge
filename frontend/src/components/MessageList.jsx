import { useEffect, useRef } from 'react';
import { GESTURE_ICONS } from '../lib/gestures.js';

const KIND = { text: 'Typed', speech: 'Spoken', gesture: 'Gesture' };
const time = (ts) => new Date(ts * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

export default function MessageList({ messages, selfRole, large = false, onReplay }) {
  const end = useRef(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [messages.length]);

  if (!messages.length) {
    return <p className="p-6 text-center text-slate-500">No messages yet. The conversation will appear here.</p>;
  }
  return (
    <ol className="flex flex-col gap-3 p-4" aria-label="Conversation history">
      {messages.map((m) => {
        const mine = m.sender_role === selfRole;
        return (
          <li key={m.id} className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[85%] rounded-2xl px-4 py-2.5 ${mine ? 'rounded-br-md bg-navy-900 text-white' : 'rounded-bl-md bg-teal-50 text-navy-900 ring-1 ring-teal-200'}`}>
              <div className={`mb-0.5 flex items-center gap-2 text-xs ${mine ? 'text-slate-300' : 'text-teal-800'}`}>
                <span className="font-semibold">{mine ? 'You' : m.sender_name}</span>
                <span>· {KIND[m.kind]}</span>
                {m.kind === 'gesture' && m.confidence != null && <span>· {Math.round(m.confidence * 100)}%</span>}
                <span>· {time(m.created_at)}</span>
              </div>
              <p className={large ? 'text-2xl font-medium' : 'text-base'} dir="auto">
                {m.kind === 'gesture' && m.gesture && (
                  <span className="mr-2" aria-hidden="true">{m.gesture.split(',').map((g) => GESTURE_ICONS[g]).join('')}</span>
                )}
                {m.text}
              </p>
              {!mine && onReplay && (
                <button onClick={() => onReplay(m)} className="mt-1 text-sm font-semibold text-teal-700 underline-offset-2 hover:underline"
                  aria-label={`Play message: ${m.text}`}>
                  ▶ Play
                </button>
              )}
            </div>
          </li>
        );
      })}
      <li ref={end} aria-hidden="true" />
    </ol>
  );
}
