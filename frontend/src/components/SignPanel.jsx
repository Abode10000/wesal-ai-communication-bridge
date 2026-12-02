import { useEffect, useState } from 'react';
import { GESTURE_ICONS, matchGestures } from '../lib/gestures.js';

let manifestPromise;
const loadManifest = () => (manifestPromise ??= fetch('/signs/manifest.json').then((r) => (r.ok ? r.json() : {})).catch(() => ({})));

/** Visual signs for an incoming message: verified sign images (if configured) and matching Wesal gestures. */
export default function SignPanel({ message, vocabulary }) {
  const [signs, setSigns] = useState({});
  useEffect(() => { loadManifest().then((m) => setSigns(m.signs || {})); }, []);

  if (!message) return <p className="text-slate-500">Signs for supported phrases appear here when your partner speaks.</p>;
  const lower = ` ${message.text.toLowerCase()} `;
  const images = Object.entries(signs).filter(([phrase]) => lower.includes(` ${phrase.toLowerCase()} `));
  const gestures = matchGestures(message.text, vocabulary);

  return (
    <div>
      <p className="text-3xl font-semibold leading-snug" dir="auto">{message.text}</p>
      {images.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-3">
          {images.map(([phrase, file]) => (
            <figure key={phrase} className="rounded-xl border border-navy-100 p-2 text-center">
              <img src={`/signs/${file}`} alt={`Sign for ${phrase}`} className="h-32 w-32 object-contain" />
              <figcaption className="text-sm font-semibold">{phrase}</figcaption>
            </figure>
          ))}
        </div>
      )}
      {gestures.length > 0 && (
        <div className="mt-4">
          <div className="flex flex-wrap gap-3">
            {gestures.map((g) => (
              <div key={g.label} className="flex items-center gap-3 rounded-xl bg-teal-50 px-4 py-3 ring-1 ring-teal-200">
                <span className="text-4xl" aria-hidden="true">{GESTURE_ICONS[g.label]}</span>
                <div>
                  <div className="font-bold">{g.phrase}</div>
                  <div className="max-w-[16rem] text-sm text-slate-600">{g.description}</div>
                </div>
              </div>
            ))}
          </div>
          <p className="mt-2 text-xs text-slate-500">Shown with Wesal's gesture vocabulary, not an official sign-language dictionary.</p>
        </div>
      )}
    </div>
  );
}
