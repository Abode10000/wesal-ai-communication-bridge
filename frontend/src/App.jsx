import { useCallback, useEffect, useState } from 'react';
import AudioMode from './pages/AudioMode.jsx';
import Landing from './pages/Landing.jsx';
import VisualMode from './pages/VisualMode.jsx';
import { clearSession, loadSession, saveSession } from './lib/session.js';

export default function App() {
  const [session, setSession] = useState(loadSession);
  const [lang, setLang] = useState(() => sessionStorage.getItem('wesal.lang') || 'en');

  useEffect(() => {
    sessionStorage.setItem('wesal.lang', lang);
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    document.title = session ? `Wesal · ${session.role === 'audio' ? 'Audio' : 'Visual'} Mode · ${session.code}` : 'Wesal | AI Communication Bridge';
  }, [session]);

  const onJoined = useCallback((s) => { saveSession(s); setSession(s); }, []);
  const onLeave = useCallback(() => { clearSession(); setSession(null); }, []);

  if (!session) return <Landing onJoined={onJoined} />;
  const Page = session.role === 'audio' ? AudioMode : VisualMode;
  return <Page key={session.token} session={session} lang={lang} setLang={setLang} onLeave={onLeave} />;
}
