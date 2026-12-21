from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import can_access_encounter, get_current_user, require_roles
from app.models.database import Encounter, RiskPrediction, User, get_db
from app.models.schemas import EscalateRequest
from app.services.escalation_service import escalate

router = APIRouter(tags=["escalation"])


@router.post("/api/escalate")
def post_escalate(body: EscalateRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    enc = db.get(Encounter, body.encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if not can_access_encounter(user, enc):
        raise HTTPException(status_code=403, detail="Not authorized")
    pred = (
        db.query(RiskPrediction)
        .filter(RiskPrediction.encounter_id == body.encounter_id)
        .order_by(RiskPrediction.created_at.desc())
        .first()
    )
    risk = pred.risk_level if pred else "unknown"
    result = escalate(db, encounter_id=body.encounter_id, actor_id=user.id, risk_level=risk, reason=body.reason)
    db.commit()
    return result
