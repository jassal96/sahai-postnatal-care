from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import can_access_encounter, get_current_user
from app.models.database import Encounter, User, get_db
from app.models.schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["chat"])


@router.post("/api/chat", response_model=ChatResponse)
def post_chat(body: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    enc = db.get(Encounter, body.encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if not can_access_encounter(user, enc):
        raise HTTPException(status_code=403, detail="Not authorized")
    from app.services.gemini_service import chat

    try:
        result = chat(db, body.encounter_id, body.message, user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return result
