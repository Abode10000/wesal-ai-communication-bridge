// sessionStorage is per browser tab, so two tabs can act as two different users.
const KEY = 'wesal.session';

export const loadSession = () => {
  try { return JSON.parse(sessionStorage.getItem(KEY)) || null; } catch { return null; }
};
export const saveSession = (s) => sessionStorage.setItem(KEY, JSON.stringify(s));
export const clearSession = () => sessionStorage.removeItem(KEY);

export const LANGS = {
  en: { label: 'English', speech: 'en-US' },
  ar: { label: 'العربية', speech: 'ar-SA' },
};
