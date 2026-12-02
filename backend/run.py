"""Start the Wesal backend: python run.py"""
from app import create_app, socketio

app = create_app()

if __name__ == "__main__":
    if socketio is None:
        raise SystemExit("flask-socketio is not installed. Run: pip install -r requirements.txt")
    cfg = app.config
    if cfg["STT_PRELOAD"]:
        app.extensions["wesal"].stt.preload()  # loads (and first time downloads) Whisper in the background
    print(f"Wesal backend on http://{cfg['HOST']}:{cfg['PORT']}  "
          f"(gesture backend: {app.extensions['wesal'].classifier.backend}, TTS: {cfg['TTS_ENABLED']}, "
          f"STT: {'whisper-' + cfg['STT_MODEL'] if app.extensions['wesal'].stt.available else 'browser only'})")
    # Local development server. The app binds to 127.0.0.1 by default and is not meant for public deployment.
    socketio.run(app, host=cfg["HOST"], port=cfg["PORT"], allow_unsafe_werkzeug=True)
