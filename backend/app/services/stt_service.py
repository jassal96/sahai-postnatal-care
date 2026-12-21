"""Local speech-to-text. Whisper is optional; core workflow never requires a cloud STT API."""

from __future__ import annotations

import re
from typing import Any

from app.config import get_settings
from app.models.schemas import ExtractedVitals

WHISPER_VERSION = "local-parser-v1"

# Spoken vitals in English, Hindi, Punjabi-ish code-mix.
PATTERNS = {
    "systolic_bp": [
        r"(?:bp|blood pressure|बीपी|ब्लड प्रेशर)\s*(?:is|था|hai)?\s*(\d{2,3})\s*(?:over|/|upon|पे|पर)\s*(\d{2,3})",
        r"(\d{2,3})\s*(?:over|/)\s*(\d{2,3})",
        r"systolic\s*(\d{2,3})",
    ],
    "age": [r"age\s*(?:is|of)?\s*(\d{1,2})", r"उम्र\s*(\d{1,2})", r"(\d{1,2})\s*(?:years?|साल)"],
    "heart_rate": [r"(?:heart rate|pulse|pulse rate|नब्ज|हार्ट रेट)\s*(?:is|of)?\s*(\d{2,3})", r"(\d{2,3})\s*(?:bpm)"],
    "body_temperature": [
        r"(?:temp(?:erature)?|बुखार|तापमान)\s*(?:is|of)?\s*(\d{2}(?:\.\d)?)",
        r"(\d{2}(?:\.\d)?)\s*(?:celsius|degree|°c|c\b)",
    ],
    "blood_sugar": [
        r"(?:blood sugar|glucose|शुगर|sugar)\s*(?:is|of)?\s*(\d{1,2}(?:\.\d)?)",
        r"(\d{1,2}(?:\.\d)?)\s*(?:mmol)",
    ],
}


def _lang(text: str) -> str:
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    if re.search(r"[\u0A00-\u0A7F]", text):
        return "pa"
    return "en"


def extract_from_transcript(transcript: str, whisper_version: str = WHISPER_VERSION) -> ExtractedVitals:
    text = transcript.strip()
    lang = _lang(text)
    found: dict[str, Any] = {}
    heard_bits = []

    m = None
    for pat in PATTERNS["systolic_bp"]:
        m = re.search(pat, text, re.I)
        if m:
            if m.lastindex and m.lastindex >= 2:
                found["systolic_bp"] = float(m.group(1))
                found["diastolic_bp"] = float(m.group(2))
                heard_bits.append(f"Blood pressure {int(found['systolic_bp'])} over {int(found['diastolic_bp'])}")
            else:
                found["systolic_bp"] = float(m.group(1))
                heard_bits.append(f"Systolic {int(found['systolic_bp'])}")
            break

    for key in ("age", "heart_rate", "body_temperature", "blood_sugar"):
        for pat in PATTERNS[key]:
            mm = re.search(pat, text, re.I)
            if mm:
                found[key] = float(mm.group(1))
                label = key.replace("_", " ")
                heard_bits.append(f"{label} {found[key]}")
                break

    required = ["age", "systolic_bp", "diastolic_bp", "blood_sugar", "body_temperature", "heart_rate"]
    missing = [f for f in required if f not in found]
    heard = "I heard: " + ("; ".join(heard_bits) if heard_bits else "no vital values yet") + "."
    filled = len(required) - len(missing)
    conf = 0.35 + 0.1 * filled
    if not heard_bits:
        conf = 0.2
    return ExtractedVitals(
        age=found.get("age"),
        systolic_bp=found.get("systolic_bp"),
        diastolic_bp=found.get("diastolic_bp"),
        blood_sugar=found.get("blood_sugar"),
        body_temperature=found.get("body_temperature"),
        heart_rate=found.get("heart_rate"),
        heard=heard,
        confidence=round(min(conf, 0.92), 3),
        language=lang,
        whisper_version=whisper_version,
        needs_confirmation=True,
        missing_fields=missing,
    )


def transcribe_audio(data: bytes, filename: str = "audio.webm") -> tuple[str, str]:
    """Attempt local Whisper; otherwise instruct the client to send a transcript.

    Cloud speech APIs are never called.
    """
    settings = get_settings()
    if not settings.whisper_enabled:
        return "", "disabled"
    try:
        import tempfile
        from pathlib import Path

        import whisper  # type: ignore

        suffix = Path(filename).suffix or ".webm"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
            tmp.write(data)
            tmp.flush()
            model = whisper.load_model(settings.whisper_model)
            result = model.transcribe(tmp.name)
            return str(result.get("text", "")).strip(), f"whisper-{settings.whisper_model}"
    except Exception:
        return "", "whisper_unavailable"
