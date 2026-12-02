// Icons for Wesal's predefined gesture vocabulary (mirrors backend/app/ai/gestures.py).
export const GESTURE_ICONS = {
  OPEN_PALM: '🖐️',
  FIST: '✊',
  THUMBS_UP: '👍',
  THUMBS_DOWN: '👎',
  POINT: '☝️',
  VICTORY: '✌️',
  I_LOVE_YOU: '🤟',
  CALL_ME: '🤙',
  OK: '👌',
};

// Holding this gesture sends the sentence built from the other gestures.
export const SEND_GESTURE = 'FIST';

const norm = (s) => s.toLowerCase().normalize('NFKC').replace(/[^\p{L}\p{N}\s]/gu, ' ').replace(/\s+/g, ' ').trim();

/** Return vocabulary entries whose phrase appears in the text (whole-word match). */
export function matchGestures(text, vocabulary) {
  const t = ` ${norm(text || '')} `;
  return vocabulary.filter((g) => t.includes(` ${norm(g.phrase)} `));
}
