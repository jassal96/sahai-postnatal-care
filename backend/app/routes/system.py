from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import get_current_user, can_access_encounter
from fastapi import HTTPException
from app.models.database import Encounter, SyncQueueItem, User, get_db
from app.models.risk_model import get_risk_model
from app.models.schemas import HealthResponse, SyncRequest
from app.services.rag_service import get_rag
from app.services.sync_service import ingest_sync
from app.services.usage_meter import summarize_usage

router = APIRouter(tags=["system"])


@router.get("/api/system/usage")
def usage(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return summarize_usage(db)


@router.get("/api/system/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)):
    settings = get_settings()
    db_ok = "ok"
    try:
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
    except Exception:
        db_ok = "error"
    ml = "ok" if get_risk_model().ready else "missing_artifact"
    whisper = "optional_disabled" if not settings.whisper_enabled else "enabled"
    rag = "ok" if get_rag().ready else "missing_chunks"
    gemini = "configured" if settings.gemini_api_key else "unconfigured_fallback"
    pending = db.query(SyncQueueItem).filter(SyncQueueItem.status == "pending").count()
    return HealthResponse(
        status="ok" if db_ok == "ok" and ml == "ok" else "degraded",
        database=db_ok,
        ml_model=ml,
        whisper=whisper,
        rag=rag,
        gemini=gemini,
        notification_service="simulate" if settings.simulate_sms else "live",
        sync_queue=f"pending:{pending}",
        remote_operations_mode=settings.remote_operations_mode,
    )


@router.post("/api/sync")
def sync(body: SyncRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Check the whole batch before staging any events.
    for encounter_id in {item.encounter_id for item in body.items if item.encounter_id}:
        encounter = db.get(Encounter, encounter_id)
        if not encounter or not can_access_encounter(user, encounter):
            raise HTTPException(403, "Cannot sync this encounter")
    result = ingest_sync(db, body, user.id)
    db.commit()
    return result
