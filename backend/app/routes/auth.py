"""Sign-in and per-device revocation for the single-process demo."""
from collections import OrderedDict
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import get_current_user
from app.models.database import LoginSession, User, get_db
from app.models.schemas import LoginRequest, LoginResponse
from app.utils.auth import create_token, hash_pin, verify_pin
from app.utils.time import utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])
_dummy = hash_pin(token_urlsafe(16))
_windows: OrderedDict[str, tuple[float, int]] = OrderedDict()
_lock = Lock()


def check_rate(host: str) -> None:
    """Bound both per-client work and memory. Use a shared limiter across replicas."""
    now = monotonic()
    with _lock:
        start, count = _windows.get(host, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        if count >= 12:
            raise HTTPException(429, "Try again later", headers={"Retry-After": "60"})
        _windows[host] = (start, count + 1)
        _windows.move_to_end(host)
        if len(_windows) > 4096:
            _windows.popitem(last=False)


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    check_rate(request.client.host if request.client else "local")
    user = db.get(User, body.user_id.strip().lower())
    valid = verify_pin(body.pin, user.pin_hash if user else _dummy)
    if not valid or not user or not user.active:
        raise HTTPException(401, "Unknown worker ID or PIN")
    if body.role and body.role != user.role:
        raise HTTPException(403, "Selected role does not match this account")
    token, session_id, expires = create_token(user.id, user.role)
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= utcnow()))
    db.add(LoginSession(id=session_id, user_id=user.id, expires_at=expires.replace(tzinfo=None)))
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return LoginResponse(
        token=token, expires_at=expires, user_id=user.id, display_name=user.display_name,
        role=user.role, remote_operations_mode=get_settings().remote_operations_mode,
    )


@router.post("/logout", status_code=204)
def logout(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(delete(LoginSession).where(
        LoginSession.id == request.state.session_id, LoginSession.user_id == user.id
    ))
    db.commit()
    return Response(status_code=204)
