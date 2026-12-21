from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.models.database import Encounter, LoginSession, User, get_db
from app.utils.time import utcnow
from app.utils.auth import decode_token


def get_current_user(
    request: Request,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in required")
    token = authorization.split(" ", 1)[1]
    try:
        payload = decode_token(token)
    except ValueError:
        raise HTTPException(status_code=401, detail="Session expired")
    session = db.get(LoginSession, payload["jti"])
    if not session or session.user_id != payload["sub"] or session.expires_at <= utcnow():
        raise HTTPException(401, "Session expired")
    request.state.session_id = session.id
    user = db.get(User, session.user_id)
    if not user or not user.active:
        raise HTTPException(status_code=401, detail="Unknown user")
    return user


def require_roles(*roles: str):
    def _inner(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles and user.role != "ADMIN":
            raise HTTPException(status_code=403, detail="Not permitted for this role")
        return user

    return _inner


def can_access_encounter(user: User, encounter: Encounter) -> bool:
    if user.role in ("SUPERVISOR", "ADMIN"):
        return True
    return encounter.created_by == user.id
