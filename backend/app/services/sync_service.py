import json
import uuid

from sqlalchemy.orm import Session

from app.models.database import SyncQueueItem
from app.models.schemas import SyncRequest, SyncResponse
from app.services.event_service import append_event
from app.utils.time import utcnow


def ingest_sync(db: Session, payload: SyncRequest, actor_id: str) -> SyncResponse:
    accepted = 0
    duplicates = 0
    errors: list[str] = []
    for item in payload.items:
        existing = (
            db.query(SyncQueueItem).filter(SyncQueueItem.client_event_id == item.client_event_id).first()
        )
        if existing:
            duplicates += 1
            continue
        row = SyncQueueItem(
            id=str(uuid.uuid4()),
            client_event_id=item.client_event_id,
            encounter_id=item.encounter_id,
            payload_json=json.dumps({"event_type": item.event_type, "payload": item.payload}),
            status="accepted",
            created_at=item.timestamp.replace(tzinfo=None) if item.timestamp.tzinfo else item.timestamp,
            processed_at=utcnow(),
        )
        db.add(row)
        if item.encounter_id:
            try:
                append_event(
                    db,
                    encounter_id=item.encounter_id,
                    event_type="SYNCED",
                    source="sync_engine",
                    actor_id=actor_id,
                    payload={"client_event_id": item.client_event_id, "event_type": item.event_type},
                )
            except Exception as exc:
                errors.append(str(exc))
                continue
        accepted += 1
    return SyncResponse(accepted=accepted, duplicates=duplicates, errors=errors)
