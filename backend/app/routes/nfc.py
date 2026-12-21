import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import get_current_user, require_roles
from app.models.database import Encounter, Mother, User, get_db
from app.models.schemas import EncounterCreateRequest, EncounterResponse, NfcResolveRequest, NfcResolveResponse
from app.services.event_service import append_event, audit
from app.services.nfc_service import nfc_service
from app.utils.time import utcnow

router = APIRouter(tags=["nfc"])


@router.post("/api/nfc/resolve", response_model=NfcResolveResponse)
def resolve_nfc(body: NfcResolveRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    mother = nfc_service.resolve_token(db, body.token)
    if not mother:
        raise HTTPException(
            status_code=404,
            detail="Unknown mother token. NFC tags store only a pseudonymous ID, not clinical data.",
        )
    if user.role in ("ASHA", "ANM") and mother.assigned_worker_id and mother.assigned_worker_id != user.id:
        raise HTTPException(status_code=403, detail="This mother record is not assigned to you")
    audit(db, actor_id=user.id, action="nfc_resolve", detail=mother.token)
    db.commit()
    return NfcResolveResponse(
        mother_token=mother.token,
        display_label=mother.display_label,
        assigned_worker_id=mother.assigned_worker_id,
        demo_profile=mother.demo_profile,
        verification_status="verified",
    )


@router.post("/api/encounters", response_model=EncounterResponse)
def create_encounter(
    body: EncounterCreateRequest, db: Session = Depends(get_db),
    user: User = Depends(require_roles("ASHA", "ANM"))
):
    mother = db.get(Mother, body.mother_token)
    if not mother:
        raise HTTPException(status_code=404, detail="Mother token not found")
    if user.role != "ADMIN" and mother.assigned_worker_id and mother.assigned_worker_id != user.id:
        raise HTTPException(403, "This mother record is not assigned to you")
    enc = Encounter(
        id=str(uuid.uuid4()),
        mother_token=mother.token,
        created_at=utcnow(),
        created_by=user.id,
        source=body.source,
        verification_status="verified",
        remote_mode=body.remote_mode,
    )
    db.add(enc)
    db.flush()
    append_event(
        db,
        encounter_id=enc.id,
        event_type="ENCOUNTER_CREATED",
        source=body.source,
        actor_id=user.id,
        payload={"mother_token": mother.token, "remote_mode": body.remote_mode},
    )
    if body.source == "nfc":
        append_event(
            db,
            encounter_id=enc.id,
            event_type="NFC_VERIFIED",
            source="nfc",
            actor_id=user.id,
            payload={"token": mother.token, "note": "Token only; no clinical data on tag"},
        )
    db.commit()
    db.refresh(enc)
    return EncounterResponse(
        encounter_id=enc.id,
        mother_token=enc.mother_token,
        created_at=enc.created_at,
        created_by=enc.created_by,
        source=enc.source,
        verification_status=enc.verification_status,
        remote_mode=enc.remote_mode,
    )
