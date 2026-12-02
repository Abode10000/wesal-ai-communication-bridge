// Copies the MediaPipe WASM runtime into public/ and downloads the hand
// landmarker model so the app runs without a CDN after the first setup.
import { cpSync, existsSync, mkdirSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const wasmSrc = join(root, 'node_modules', '@mediapipe', 'tasks-vision', 'wasm');
const wasmDst = join(root, 'public', 'mediapipe', 'wasm');
const modelDst = join(root, 'public', 'models', 'hand_landmarker.task');
const MODEL_URL =
  'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';

if (existsSync(wasmSrc)) {
  mkdirSync(wasmDst, { recursive: true });
  cpSync(wasmSrc, wasmDst, { recursive: true });
  console.log('[mediapipe] WASM runtime copied to public/mediapipe/wasm');
} else {
  console.warn('[mediapipe] @mediapipe/tasks-vision not installed yet; run npm install first');
}

if (existsSync(modelDst) && statSync(modelDst).size > 1_000_000) {
  console.log('[mediapipe] hand_landmarker.task already present');
} else {
  try {
    mkdirSync(dirname(modelDst), { recursive: true });
    const res = await fetch(MODEL_URL);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    writeFileSync(modelDst, Buffer.from(await res.arrayBuffer()));
    console.log('[mediapipe] hand_landmarker.task downloaded to public/models');
  } catch (err) {
    console.warn(`[mediapipe] model download failed (${err.message}). The app will try to load it from Google at runtime.`);
  }
}
