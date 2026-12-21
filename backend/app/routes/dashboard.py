from collections import Counter
from datetime import timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import get_current_user
from app.models.database import Encounter, Event, Mother, Notification, RiskPrediction, User, get_db
from app.models.schemas import CaseCard, DashboardSummary
from app.services.usage_meter import summarize_usage
from app.utils.time import utcnow

router = APIRouter(tags=["dashboard"])


def _latest(visible, model, clock, *fields):
    """Rank only rows visible to this account. Break equal timestamps consistently."""
    position = func.row_number().over(
        partition_by=model.encounter_id, order_by=(clock.desc(), model.id.desc())
    )
    return (
        select(model.encounter_id, *fields, position.label("position"))
        .join(visible, visible.c.id == model.encounter_id)
        .subquery()
    )


def _case_rows(db, user):
    query = select(Encounter).where(Encounter.closed.is_(False))
    if user.role not in ("ADMIN", "SUPERVISOR"):
        query = query.where(Encounter.created_by == user.id)
    visible = query.cte("open_cases")
    risk = _latest(visible, RiskPrediction, RiskPrediction.created_at, RiskPrediction.risk_level)
    note = _latest(visible, Notification, Notification.created_at, Notification.status)
    update = _latest(visible, Event, Event.timestamp, Event.timestamp, Event.verification_status)
    case = visible.c
    query = (
        select(case.id, case.created_at, case.created_by, case.mother_token, Mother.display_label,
               risk.c.risk_level, note.c.status, update.c.timestamp, update.c.verification_status)
        .select_from(visible)
        .outerjoin(Mother, Mother.token == case.mother_token)
        .order_by(case.created_at.desc(), case.id)
    )
    for latest in (risk, note, update):
        query = query.outerjoin(latest, (latest.c.encounter_id == case.id) & (latest.c.position == 1))
    return db.execute(query)


@router.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    settings = get_settings()
    now = utcnow()
    counts = Counter()
    cards = []
    pending = today = 0
    last_update = None
    for row in _case_rows(db, user):
        today += row.created_at.date() == now.date()
        counts[row.risk_level] += 1
        high = row.risk_level == "high"
        status = row.status or ("needed" if high else "none")
        pending += high and status in ("needed", "queued", "simulated", "failed")
        freshness = "unknown"
        timestamp = None
        if row.timestamp is not None:
            age = (now - row.timestamp).total_seconds()
            freshness = "live" if age <= settings.stale_after_seconds else "stale"
            timestamp = row.timestamp.replace(tzinfo=timezone.utc)
            if last_update is None or timestamp > last_update:
                last_update = timestamp
        cards.append(CaseCard(
            encounter_id=row.id, mother_token=row.mother_token,
            mother_label=row.display_label or row.mother_token, risk_level=row.risk_level,
            last_update=timestamp, verification_status=row.verification_status or "unverified",
            escalation_status=status, freshness=freshness, worker_id=row.created_by,
        ))
    summary = DashboardSummary(
        total_active_encounters=len(cards), high_risk=counts["high"], mid_risk=counts["mid"],
        low_risk=counts["low"], unknown_risk=counts[None], pending_escalations=pending,
        last_sync=last_update, connectivity="online", api_budget=summarize_usage(db),
        remote_operations_mode=settings.remote_operations_mode,
    )
    return {
        "summary": summary.model_dump(), "today_encounters": today,
        "cases": [card.model_dump() for card in cards],
        "hardware_independent": True,
        "sensor_note": "Sensors improve convenience but never block triage.",
    }
