<div align="center">

<img src="frontend/public/favicon.svg" width="72" alt="Wesal logo" />

# Wesal · وصال

**A real-time AI communication bridge between blind and deaf people**

Speech → text for the deaf user · Hand gestures → speech for the blind user · One live session

![Python](https://img.shields.io/badge/Python-3.11%2B-0b1f3a) ![React](https://img.shields.io/badge/React-19-0b1f3a) ![MediaPipe](https://img.shields.io/badge/MediaPipe-Hands-14b8a6) ![Whisper](https://img.shields.io/badge/Whisper-offline%20STT-14b8a6) ![Tests](https://img.shields.io/badge/tests-57%20passing-14b8a6) ![License](https://img.shields.io/badge/license-MIT-lightgrey)

</div>

---

## What is Wesal?

A blind person relies on **sound**. A deaf person relies on **sight**. They have no shared channel, so they usually need an interpreter to talk.

Wesal connects them directly. Both people join the same session from their browsers:

| 🎙️ **Audio Mode** (blind user) | 🖐️ **Visual Mode** (deaf user) |
|---|---|
| Speaks. The speech is turned into text **on the computer** (Whisper) and shown to the partner. | Builds a sentence with **hand gestures** in front of the webcam, or types. |
| Hears every incoming message read aloud, and can replay it. | Sees incoming speech as large text, with matching gesture signs. |
| Uses only the keyboard (Space, R, T) and screen-reader announcements. | Sends hands-free: the sentence sends itself 3 seconds after the last gesture. |

> 🔒 **Privacy:** video and audio are processed live and never saved. Only hand-landmark numbers and text reach the server.

## Screenshots

**Landing page:** create a session or join one with a 6-letter code, and choose a mode.

![Landing page](docs/screenshots/landing.png)

**Visual Mode (deaf user):** live hand tracking, the recognised gesture with its hold ring, and the sentence that sends itself after 3 seconds.

![Visual Mode](docs/screenshots/visual-mode.png)

**Audio Mode (blind user):** press Space to speak (transcribed offline by Whisper), and hear every incoming message read aloud.

![Audio Mode](docs/screenshots/audio-mode.png)

---

## 🚀 Quick start (Windows)

### 1. Install the requirements (one time)

| Tool | Version | Download |
|---|---|---|
| Python | 3.11 or newer | `winget install Python.Python.3.12` |
| Node.js | 20 or newer | `winget install OpenJS.NodeJS.LTS` |
| Browser | Chrome or Edge | — |
| Hardware | Webcam and microphone | — |

After installing, **close and reopen** your terminal (or VS Code).

### 2. Get the code

```powershell
git clone https://github.com/Abode10000/wesal-ai-communication-bridge.git
cd wesal-ai-communication-bridge
```

### 3. Run the backend (Terminal 1)

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
python -m pytest            # should end with: 57 passed
python run.py               # http://127.0.0.1:5000
```

The first start downloads the Whisper speech model (about 145 MB). Keep this terminal open.

### 4. Run the frontend (Terminal 2)

```powershell
cd frontend
npm install
npm run dev                 # http://127.0.0.1:5173
```

### 5. Open the app

1. Go to **http://127.0.0.1:5173**, choose **Visual Mode**, then **Create session**, and copy the 6-letter code.
2. Open a **second tab** (or another device), choose **Join with code**, and pick **Audio Mode**.
3. Allow the camera and microphone when the browser asks.

<details>
<summary><b>Having trouble? Common fixes</b></summary>

| Problem | Fix |
|---|---|
| `running scripts is disabled` | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once. |
| `An Application Control policy has blocked this file` | Windows Smart App Control. Use `python -m pip …` instead of `pip …`. The frontend already avoids blocked native tools. |
| `npm` is not recognized | Install Node.js, then reopen the terminal. |
| Camera or microphone doesn't start | Click the icon left of the address bar → allow **Camera** and **Microphone**. Also check Windows **Settings → Privacy & security → Camera / Microphone**. |
| Voice says "Whisper unavailable" | Check the backend terminal. The app falls back to the browser's speech engine automatically. |
| `ws proxy socket error` in the frontend terminal | Harmless. It appears when a tab is reloaded or closed. |

There's also a one-click option: `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`, then `scripts\start.ps1`.
</details>

---

## 🧭 How to use it

**Visual Mode (deaf user)**
1. Hold a gesture for about 0.7 s. A ring fills, and the word is added to **Your sentence**.
2. Add more gestures to build a sentence, e.g. ✌️ + ☝️ → *"Thank you, I need help"*.
3. Stop moving. After **3 seconds** the sentence is sent automatically. You can also hold ✊ or press **Enter** to send right away.
4. **Backspace** removes the last word, and **Esc** clears the sentence.

**Audio Mode (blind user)**
- **Space**: start recording; press again to stop and send. Pauses are fine.
- **R**: replay the last message. **T**: type instead of speaking.

### Supported gestures

| | Gesture | Meaning | العربية |
|---|---|---|---|
| 🖐️ | Open palm | Hello | مرحبا |
| 👍 | Thumbs up | Yes | نعم |
| 👎 | Thumbs down | No | لا |
| ☝️ | Index finger | I need help | أحتاج مساعدة |
| ✌️ | Victory | Thank you | شكرا |
| 🤟 | I love you | I love you | أحبك |
| 🤙 | Call me | Call me | اتصل بي |
| 👌 | OK | OK | حسنا |
| ✊ | Fist | **Send the sentence** | إرسال |

These are Wesal's predefined command gestures, **not** a full sign-language translator.

---

## 🏗️ How it works

![Architecture](docs/architecture.png)

```
Gesture → speech:  Webcam → MediaPipe (21 hand landmarks, in the browser)
                   → Python classifier → confidence filter → stabilizer (0.7 s hold)
                   → sentence builder → auto-send → Edge-TTS voice for the blind user

Speech → text:     Microphone → recording in memory → 16 kHz WAV (in the browser)
                   → faster-whisper (offline, on the CPU) → text for the deaf user
```

| Layer | Technology |
|---|---|
| Computer vision | MediaPipe Hand Landmarker (WASM, in the browser), NumPy |
| Machine learning | Geometric rule classifier (default) · scikit-learn RandomForest (trained on your own samples) |
| Speech | faster-whisper (offline STT) · Edge-TTS (TTS) · Web Speech API (fallback) |
| Backend | Python, Flask, Flask-SocketIO, SQLite |
| Frontend | React 19, Vite 6, Tailwind CSS 4, socket.io-client |
| Quality | pytest: 57 tests covering logic, API, real-time events and speech |

📘 For the full design, the reasons behind each technology choice, and the trade-offs, see **[docs/Wesal-Technical-Guide.pdf](docs/Wesal-Technical-Guide.pdf)**.

<details>
<summary><b>Project structure</b></summary>

```
wesal-ai-communication-bridge/
├── backend/
│   ├── app/
│   │   ├── ai/            landmarks, rules classifier, stabilizer, gestures, stt (Whisper), tts
│   │   ├── sessions.py    session codes, tokens, validation, duplicate protection
│   │   ├── sockets.py     real-time events (Socket.IO)
│   │   ├── routes.py      REST API
│   │   └── db.py          SQLite
│   ├── scripts/           train_gesture_model.py, benchmark_inference.py
│   ├── tests/             pytest suite + synthetic hand generator
│   └── run.py
├── frontend/
│   └── src/
│       ├── pages/         Landing, AudioMode, VisualMode
│       ├── hooks/         useSession, useHandTracking, useAudioRecorder, useSpeechRecognition
│       ├── components/
│       └── lib/
├── docs/                  architecture diagram, technical guide (PDF)
└── scripts/               setup.ps1, start.ps1
```
</details>

---

## 📊 Results

| What | Result |
|---|---|
| Automated tests | **57 passing** (unit, REST, Socket.IO, speech-to-text with a fake model) |
| Gesture classification time (server) | **~0.15 ms** per frame (rules), **~8.5 ms** (RandomForest)\* |
| Gesture recognition on synthetic hands | 9/9 gestures, including rotated and mirrored hands (a logic check, not real-world accuracy) |

\* Measured with `scripts/benchmark_inference.py` on a 2-vCPU Xeon development machine.

**Real-world accuracy:** not claimed yet, because no labelled webcam dataset exists for this rebuild. To measure it:
1. In Visual Mode, open **Record training samples** and record a few 3-second takes per gesture.
2. Run `python -m scripts.train_gesture_model`.

This produces accuracy, precision, recall, F1 and a confusion matrix on held-out recordings, for the trained model and the rule baseline.

> The original graduation project reported **~86%** accuracy with a CNN/LSTM model. That is a historical result of a different system, not of this rebuild.

## ⚠️ Limitations

- 9 static, one-hand gestures. No moving signs and no full sign-language translation.
- Whisper `base` on a laptop CPU takes about 1–3 s per sentence.
- Edge-TTS needs internet. Without it, the app uses the browser's built-in voice.
- Built for local use (`127.0.0.1`), not for public deployment.

## 🔭 Future work

- Collect multi-person gesture data and report real accuracy.
- Recognise moving signs with a sequence model (GRU/LSTM over landmarks).
- Add the Arabic Sign Language (ArSL) alphabet for spelling any word.
- Offline text-to-speech (e.g. Piper) and streaming transcription.

---

## 🎓 Original project & attribution

Wesal began as a **Bachelor of Computer Science graduation project**, which used a CNN/LSTM gesture model.

**Original graduation project team:**

| | |
|---|---|
| Abdulrahim Gosere | Wleed Hawi |
| Nawaf Wadaani | Fahad Albagami |
| Almutasim Altheri | Muhammed Sabi |

**This repository (2026)** is a complete rebuild by [Abdulrahim Gosere](https://github.com/Abode10000) with new code: the architecture, landmark classifier, stabilizer, offline speech pipeline, real-time layer, UI, tests and documentation. It keeps the original idea and goal, and shares no code or model weights with the original.

## 📄 License

[MIT](LICENSE)