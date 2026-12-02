"""Supported gesture vocabulary.

These are Wesal's own predefined hand gestures. Most are common hand shapes
(open palm, thumbs up, OK sign); "I love you" matches the ASL handshape.
They are NOT a sign-language translation system.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Gesture:
    label: str
    phrase_en: str
    phrase_ar: str
    description: str


GESTURES: dict[str, Gesture] = {
    g.label: g
    for g in [
        Gesture("OPEN_PALM", "Hello", "مرحبا", "All five fingers extended, palm facing the camera."),
        Gesture("FIST", "Stop", "توقف", "All fingers curled into a closed fist."),
        Gesture("THUMBS_UP", "Yes", "نعم", "Fist with the thumb pointing up."),
        Gesture("THUMBS_DOWN", "No", "لا", "Fist with the thumb pointing down."),
        Gesture("POINT", "I need help", "أحتاج مساعدة", "Only the index finger extended."),
        Gesture("VICTORY", "Thank you", "شكرا", "Index and middle fingers extended in a V."),
        Gesture("I_LOVE_YOU", "I love you", "أحبك", "Thumb, index and little finger extended."),
        Gesture("CALL_ME", "Call me", "اتصل بي", "Thumb and little finger extended."),
        Gesture("OK", "OK", "حسنا", "Thumb and index tips touching, other fingers extended."),
    ]
}


def phrase_for(label: str, lang: str = "en") -> str:
    g = GESTURES[label]
    return g.phrase_ar if lang == "ar" else g.phrase_en


def vocabulary(lang: str = "en") -> list[dict]:
    return [
        {"label": g.label, "phrase": phrase_for(g.label, lang), "description": g.description}
        for g in GESTURES.values()
    ]
