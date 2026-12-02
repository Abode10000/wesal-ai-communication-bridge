import { useCallback, useEffect, useRef, useState } from 'react';
import { io } from 'socket.io-client';
import { api } from '../lib/api.js';

/**
 * Connects to the session room with the participant token and keeps
 * conversation history, presence and connection status.
 */
export function useSession(session, { lang, onIncoming, onUnauthorized }) {
  const [messages, setMessages] = useState([]);
  const [presence, setPresence] = useState([]);
  const [status, setStatus] = useState('connecting'); // connecting | online | offline | error
  const [error, setError] = useState('');
  const socketRef = useRef(null);
  const incomingRef = useRef(onIncoming);
  incomingRef.current = onIncoming;

  const addMessage = useCallback((m) => {
    setMessages((prev) => (prev.some((x) => x.id === m.id) ? prev : [...prev, m]));
  }, []);

  useEffect(() => {
    let cancelled = false;
    api('/sessions/me', { token: session.token })
      .then((data) => { if (!cancelled) setMessages(data.history); })
      .catch((err) => { if (err.status === 401) onUnauthorized?.(); else setError(err.message); });

    const socket = io({ auth: { token: session.token, lang }, transports: ['websocket', 'polling'] });
    socketRef.current = socket;
    socket.on('connect', () => { setStatus('online'); setError(''); });
    socket.on('disconnect', () => setStatus('offline'));
    socket.on('connect_error', (err) => {
      setStatus('error');
      if (err.message === 'unauthorized') onUnauthorized?.();
      else setError('Real-time connection failed. Retrying…');
    });
    socket.on('presence', setPresence);
    socket.on('chat_message', (m) => {
      addMessage(m);
      if (m.sender_role !== session.role) {
        if (m.client_ts) socket.emit('delivery_ack', { client_ts: m.client_ts, received_ts: Date.now(), kind: m.kind });
        incomingRef.current?.(m);
      }
    });
    return () => { cancelled = true; socket.disconnect(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session.token]);

  useEffect(() => { socketRef.current?.emit('set_lang', { lang }); }, [lang]);

  /** Send a message; resolves with { ok, message } or { ok: false, error, message }. */
  const send = useCallback(async (text, kind = 'text', extra = {}) => {
    const socket = socketRef.current;
    if (!socket?.connected) return { ok: false, error: 'offline', message: 'Not connected' };
    try {
      return await socket.timeout(5000).emitWithAck('send_message', { text, kind, client_ts: Date.now(), ...extra });
    } catch {
      return { ok: false, error: 'timeout', message: 'Server did not respond' };
    }
  }, []);

  const otherOnline = presence.some((p) => p.role !== session.role);
  return { messages, presence, otherOnline, status, error, send, socketRef };
}
