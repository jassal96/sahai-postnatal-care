from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import can_access_encounter, get_current_user
from app.models.database import Encounter, Mother, User, get_db
from app.models.schemas import EncounterResponse, LiveStateResponse
from app.services.live_state_service import compute_live_state, event_to_record

router = APIRouter(prefix="/api/encounters", tags=["encounters"])


@router.get("/{encounter_id}", response_model=EncounterResponse)
def get_encounter(encounter_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    enc = db.get(Encounter, encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if not can_access_encounter(user, enc):
        raise HTTPException(status_code=403, detail="Not authorized for this encounter")
    return EncounterResponse(
        encounter_id=enc.id,
        mother_token=enc.mother_token,
        created_at=enc.created_at,
        created_by=enc.created_by,
        source=enc.source,
        verification_status=enc.verification_status,
        remote_mode=enc.remote_mode,
    )


@router.get("/{encounter_id}/state", response_model=LiveStateResponse)
def get_state(encounter_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    enc = db.get(Encounter, encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if not can_access_encounter(user, enc):
        raise HTTPException(status_code=403, detail="Not authorized for this encounter")
    return compute_live_state(db, encounter_id)


@router.get("/{encounter_id}/events")
def get_events(encounter_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    enc = db.get(Encounter, encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if not can_access_encounter(user, enc):
        raise HTTPException(status_code=403, detail="Not authorized for this encounter")
    state = compute_live_state(db, encounter_id)
    mother = db.get(Mother, enc.mother_token)
    return {
        "encounter_id": encounter_id,
        "mother_token": enc.mother_token,
        "mother_label": mother.display_label if mother else enc.mother_token,
        "demo_profile": mother.demo_profile if mother else None,
        "events": [e.model_dump() for e in state.events],
    }
