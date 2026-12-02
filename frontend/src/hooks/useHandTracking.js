import { useCallback, useEffect, useRef, useState } from 'react';
import { DrawingUtils, FilesetResolver, HandLandmarker } from '@mediapipe/tasks-vision';

const LOCAL_WASM = '/mediapipe/wasm';
const LOCAL_MODEL = '/models/hand_landmarker.task';
const REMOTE_MODEL =
  'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';
const SEND_INTERVAL_MS = 66; // ~15 fps of landmarks to the server
const EMPTY_INTERVAL_MS = 200;

const CAMERA_ERRORS = {
  NotAllowedError: 'Camera permission was denied. Allow camera access in the browser address bar and retry.',
  NotFoundError: 'No camera was found on this device.',
  NotReadableError: 'The camera is in use by another application.',
  OverconstrainedError: 'The camera does not support the requested resolution.',
};

async function createLandmarker() {
  const vision = await FilesetResolver.forVisionTasks(LOCAL_WASM);
  const opts = (model, delegate) => ({
    baseOptions: { modelAssetPath: model, delegate },
    runningMode: 'VIDEO',
    numHands: 1,
    minHandDetectionConfidence: 0.6,
    minHandPresenceConfidence: 0.6,
    minTrackingConfidence: 0.5,
  });
  for (const model of [LOCAL_MODEL, REMOTE_MODEL]) {
    for (const delegate of ['GPU', 'CPU']) {
      try {
        return await HandLandmarker.createFromOptions(vision, opts(model, delegate));
      } catch (err) {
        console.warn(`HandLandmarker init failed (${model}, ${delegate})`, err);
      }
    }
  }
  throw new Error('Could not load the MediaPipe hand model. Run "npm run setup:mediapipe" in frontend/.');
}

/**
 * Webcam + MediaPipe hand landmarks in the browser. Only the 21 landmark
 * coordinates are sent to the server (via onFrame); video never leaves the page.
 */
export function useHandTracking({ enabled, onFrame }) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const [state, setState] = useState('idle'); // idle | loading | running | error
  const [error, setError] = useState('');
  const [handVisible, setHandVisible] = useState(false);
  const [detectMs, setDetectMs] = useState(null);
  const frameRef = useRef(onFrame);
  frameRef.current = onFrame;

  const stopRef = useRef(() => {});

  const start = useCallback(async () => {
    stopRef.current();
    setError('');
    setState('loading');
    let stream;
    let landmarker;
    let raf = 0;
    let stopped = false;
    stopRef.current = () => {
      stopped = true;
      cancelAnimationFrame(raf);
      stream?.getTracks().forEach((t) => t.stop());
      landmarker?.close();
    };
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('Camera access requires a secure context (localhost or HTTPS).');
      stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' }, audio: false });
      if (stopped) { stream.getTracks().forEach((t) => t.stop()); return; }
      const video = videoRef.current;
      video.srcObject = stream;
      await video.play();
      landmarker = await createLandmarker();
      if (stopped) { landmarker.close(); stream.getTracks().forEach((t) => t.stop()); return; }
    } catch (err) {
      stream?.getTracks().forEach((t) => t.stop());
      if (stopped) return;
      setError(CAMERA_ERRORS[err.name] || err.message || 'Could not start the camera.');
      setState('error');
      return;
    }
    setState('running');

    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    const draw = new DrawingUtils(ctx);
    let lastVideoTime = -1;
    let lastSent = 0;
    let frameId = 0;
    let smoothed = null;

    const loop = () => {
      if (stopped) return;
      const video = videoRef.current;
      if (video && video.readyState >= 2 && video.currentTime !== lastVideoTime) {
        lastVideoTime = video.currentTime;
        if (canvas.width !== video.videoWidth) {
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;
        }
        const t0 = performance.now();
        const result = landmarker.detectForVideo(video, t0);
        const ms = performance.now() - t0;
        smoothed = smoothed == null ? ms : smoothed * 0.9 + ms * 0.1;
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        const hand = result.landmarks?.[0];
        setHandVisible(Boolean(hand));
        if (hand) {
          draw.drawConnectors(hand, HandLandmarker.HAND_CONNECTIONS, { color: '#2dd4bf', lineWidth: 4 });
          draw.drawLandmarks(hand, { color: '#ffffff', fillColor: '#0b1f3a', lineWidth: 2, radius: 4 });
        }
        const now = performance.now();
        if (now - lastSent >= (hand ? SEND_INTERVAL_MS : EMPTY_INTERVAL_MS)) {
          lastSent = now;
          frameId += 1;
          frameRef.current?.({
            frame_id: frameId,
            landmarks: hand ? hand.map((p) => [p.x, p.y, p.z]) : null,
            handedness: result.handedness?.[0]?.[0]?.categoryName ?? null,
            aspect: video.videoWidth / video.videoHeight,
            detect_ms: ms,
          });
          if (frameId % 15 === 0) setDetectMs(Math.round(smoothed * 10) / 10);
        }
      }
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
  }, []);

  useEffect(() => {
    if (enabled) start();
    else { stopRef.current(); setState('idle'); setHandVisible(false); }
    return () => stopRef.current();
  }, [enabled, start]);

  return { videoRef, canvasRef, state, error, handVisible, detectMs, retry: start };
}
