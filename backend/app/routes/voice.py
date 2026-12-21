from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.deps import can_access_encounter, get_current_user
from app.models.database import Encounter, User, get_db
from app.models.schemas import ExtractedVitals, VoiceParseRequest
from app.services.event_service import append_event
from app.services.stt_service import extract_from_transcript, transcribe_audio

router = APIRouter(tags=["voice"])


@router.post("/api/voice", response_model=ExtractedVitals)
async def post_voice(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    encounter_id: str | None = Form(default=None),
    transcript: str | None = Form(default=None),
    language_hint: str | None = Form(default=None),
    audio: UploadFile | None = File(default=None),
):
    if not encounter_id:
        raise HTTPException(status_code=400, detail="encounter_id is required")
    enc = db.get(Encounter, encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if not can_access_encounter(user, enc):
        raise HTTPException(status_code=403, detail="Not authorized")

    whisper_version = "none"
    text = (transcript or "").strip()
    if audio is not None:
        data = await audio.read()
        if data:
            t, ver = transcribe_audio(data, audio.filename or "audio.webm")
            whisper_version = ver
            if t:
                text = t
    if not text:
        raise HTTPException(
            status_code=422,
            detail="No transcript. Record again, type what you heard, or enable local Whisper.",
        )
    extracted = extract_from_transcript(text, whisper_version=whisper_version or "local-parser-v1")
    append_event(
        db,
        encounter_id=encounter_id,
        event_type="VOICE_TRANSCRIBED",
        source="whisper_local",
        actor_id=user.id,
        payload={
            "language": extracted.language,
            "whisper_version": extracted.whisper_version,
            "asr_confidence": extracted.confidence,
            "transcript_len": len(text),
            "language_hint": language_hint,
        },
    )
    db.commit()
    return extracted


@router.post("/api/voice/parse", response_model=ExtractedVitals)
def parse_text(body: VoiceParseRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    enc = db.get(Encounter, body.encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if not can_access_encounter(user, enc):
        raise HTTPException(status_code=403, detail="Not authorized")
    if not body.transcript:
        raise HTTPException(status_code=422, detail="Transcript required")
    extracted = extract_from_transcript(body.transcript)
    append_event(
        db,
        encounter_id=body.encounter_id,
        event_type="VOICE_TRANSCRIBED",
        source="whisper_local",
        actor_id=user.id,
        payload={
            "language": extracted.language,
            "whisper_version": extracted.whisper_version,
            "asr_confidence": extracted.confidence,
            "transcript_len": len(body.transcript),
        },
    )
    db.commit()
    return extracted
