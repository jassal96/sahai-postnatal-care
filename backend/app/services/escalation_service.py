import uuid

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.database import Notification
from app.services.event_service import append_event
from app.utils.time import utcnow


def escalate(
    db: Session,
    *,
    encounter_id: str,
    actor_id: str,
    risk_level: str,
    reason: str | None = None,
) -> dict:
    settings = get_settings()
    simulated = settings.simulate_sms
    body = (
        f"SahAI escalation: encounter {encounter_id} classified {risk_level.upper()} "
        f"by local classifier. {reason or 'Automatic high-risk pathway.'} "
        "This is decision support, not a diagnosis. Review remotely."
    )
    status = "simulated" if simulated else "queued"
    note = Notification(
        id=str(uuid.uuid4()),
        encounter_id=encounter_id,
        channel="sms",
        simulated=simulated,
        status=status,
        body=body,
        created_at=utcnow(),
        recipient_role="SUPERVISOR",
    )
    db.add(note)
    append_event(
        db,
        encounter_id=encounter_id,
        event_type="ESCALATION_TRIGGERED",
        source="rule_engine",
        actor_id=actor_id,
        payload={"notification_id": note.id, "simulated": simulated, "risk_level": risk_level},
    )
    append_event(
        db,
        encounter_id=encounter_id,
        event_type="SUPERVISOR_NOTIFIED",
        source="notification_service",
        actor_id=actor_id,
        payload={"channel": "sms", "simulated": simulated, "status": status},
    )
    return {
        "notification_id": note.id,
        "status": status,
        "simulated": simulated,
        "message": "SIMULATED NOTIFICATION" if simulated else "Notification queued",
        "body": body,
    }
