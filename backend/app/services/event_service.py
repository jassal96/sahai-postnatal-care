import json
import logging
import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.database import AuditLog, Event
from app.utils.time import utcnow

logger = logging.getLogger("sahai")

EVENT_TYPES = (
    "ENCOUNTER_CREATED",
    "NFC_VERIFIED",
    "VITALS_CAPTURED",
    "VOICE_TRANSCRIBED",
    "RISK_SCORED",
    "SHAP_GENERATED",
    "GUIDELINE_RETRIEVED",
    "SUPERVISOR_NOTIFIED",
    "FOLLOWUP_COMPLETED",
    "SYNCED",
    "ESCALATION_TRIGGERED",
    "CHAT_RESPONDED",
)


def append_event(
    db: Session,
    *,
    encounter_id: str,
    event_type: str,
    source: str,
    actor_id: str | None,
    verification_status: str = "verified",
    payload: dict | None = None,
    timestamp: datetime | None = None,
) -> Event:
    event = Event(
        id=str(uuid.uuid4()),
        encounter_id=encounter_id,
        event_type=event_type,
        timestamp=timestamp or utcnow(),
        source=source,
        actor_id=actor_id,
        verification_status=verification_status,
        payload_json=json.dumps(payload) if payload else None,
    )
    db.add(event)
    logger.info(
        json.dumps(
            {
                "timestamp": event.timestamp.isoformat(),
                "event_type": event_type,
                "encounter_id": encounter_id,
                "source": source,
                "status": verification_status,
            }
        )
    )
    return event


def audit(
    db: Session,
    *,
    actor_id: str | None,
    action: str,
    encounter_id: str | None = None,
    detail: str | None = None,
) -> None:
    db.add(
        AuditLog(
            id=str(uuid.uuid4()),
            timestamp=utcnow(),
            actor_id=actor_id,
            action=action,
            encounter_id=encounter_id,
            detail=detail,
        )
    )
