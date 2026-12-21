import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.database import Event, RiskPrediction
from app.models.schemas import EventRecord, LiveStateResponse
from app.utils.time import utcnow

STATE_FROM_EVENT = {
    "ENCOUNTER_CREATED": "encounter_created",
    "NFC_VERIFIED": "nfc_verified",
    "VITALS_CAPTURED": "vitals_captured",
    "VOICE_TRANSCRIBED": "voice_transcribed",
    "RISK_SCORED": "risk_scored",
    "SHAP_GENERATED": "shap_generated",
    "GUIDELINE_RETRIEVED": "guideline_retrieved",
    "SUPERVISOR_NOTIFIED": "supervisor_notified",
    "ESCALATION_TRIGGERED": "escalation_triggered",
    "FOLLOWUP_COMPLETED": "followup_completed",
    "SYNCED": "synced",
    "CHAT_RESPONDED": "chat_responded",
}


def _payload(event: Event) -> dict | None:
    if not event.payload_json:
        return None
    try:
        return json.loads(event.payload_json)
    except json.JSONDecodeError:
        return None


def event_to_record(event: Event) -> EventRecord:
    return EventRecord(
        event_id=event.id,
        encounter_id=event.encounter_id,
        event_type=event.event_type,
        timestamp=event.timestamp,
        source=event.source,
        actor_id=event.actor_id,
        verification_status=event.verification_status,
        payload=_payload(event),
    )


def compute_live_state(db: Session, encounter_id: str) -> LiveStateResponse:
    settings = get_settings()
    events = (
        db.execute(
            select(Event)
            .where(Event.encounter_id == encounter_id)
            .order_by(Event.timestamp.asc(), Event.id.asc())
        )
        .scalars()
        .all()
    )
    if not events:
        return LiveStateResponse(
            encounter_id=encounter_id,
            current_state="unknown",
            risk_level=None,
            last_updated=None,
            freshness_seconds=None,
            freshness="unknown",
            source=None,
            verification_status="unverified",
            events=[],
            medical_safety_note=(
                "Fresh or current information means the record is recent and verified. "
                "It does not mean the mother is medically safe."
            ),
        )

    latest = events[-1]
    now = utcnow()
    last = latest.timestamp
    if last.tzinfo:
        last = last.replace(tzinfo=None)
    freshness_seconds = int((now - last).total_seconds())
    stale_after = settings.stale_after_seconds
    freshness = "live" if freshness_seconds <= stale_after else "stale"

    risk_level = None
    pred = (
        db.execute(
            select(RiskPrediction)
            .where(RiskPrediction.encounter_id == encounter_id)
            .order_by(RiskPrediction.created_at.desc())
        )
        .scalars()
        .first()
    )
    if pred:
        risk_level = pred.risk_level
    else:
        for ev in reversed(events):
            if ev.event_type == "RISK_SCORED":
                p = _payload(ev) or {}
                risk_level = p.get("risk_level")
                break

    return LiveStateResponse(
        encounter_id=encounter_id,
        current_state=STATE_FROM_EVENT.get(latest.event_type, latest.event_type.lower()),
        risk_level=risk_level,
        last_updated=latest.timestamp,
        freshness_seconds=freshness_seconds,
        freshness=freshness,
        source=latest.source,
        verification_status=latest.verification_status,
        events=[event_to_record(e) for e in events],
        medical_safety_note=(
            "LIVE/current describes data freshness and verification, not medical safety. "
            "A high-risk mother can have a LIVE record. Escalate according to local protocol."
        ),
    )
