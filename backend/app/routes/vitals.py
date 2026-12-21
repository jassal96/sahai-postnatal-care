from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import can_access_encounter, get_current_user
from app.models.database import Encounter, Mother, User, get_db
from app.models.schemas import VitalsInput, VitalsScoreResponse
from app.services.escalation_service import escalate
from app.services.risk_service import score_vitals
from app.models.risk_model import get_risk_model

router = APIRouter(tags=["vitals"])


@router.post("/api/vitals", response_model=VitalsScoreResponse)
def post_vitals(body: VitalsInput, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    enc = db.get(Encounter, body.encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if not can_access_encounter(user, enc):
        raise HTTPException(status_code=403, detail="Not authorized for this encounter")
    if not get_risk_model().ready:
        raise HTTPException(503, "No validated risk model is installed. No assessment was made.")
    mother = db.get(Mother, enc.mother_token)
    try:
        result = score_vitals(db, body, user.id, mother.demo_profile if mother else None)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if result.escalation_triggered:
        note = escalate(
            db,
            encounter_id=body.encounter_id,
            actor_id=user.id,
            risk_level=result.risk_level,
            reason="Automatic high-risk pathway after local classifier",
        )
        result_dict = result.model_dump()
        result_dict["escalation"] = note
        db.commit()
        return result
    db.commit()
    return result
