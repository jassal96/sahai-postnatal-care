"""Isolate PIN verification from bearer-token signing."""
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from jose import JWTError, jwt

from app.config import get_settings

_hasher = PasswordHasher()


def hash_pin(pin: str) -> str:
    return _hasher.hash(pin)


def verify_pin(pin: str, pin_hash: str) -> bool:
    try:
        return _hasher.verify(pin_hash, pin)
    except (InvalidHashError, VerificationError):
        return False


def create_token(user_id: str, role: str) -> tuple[str, str, datetime]:
    settings = get_settings()
    expires = datetime.now(timezone.utc) + timedelta(hours=settings.auth_token_hours)
    session_id = token_urlsafe(32)
    claims = {"sub": user_id, "role": role, "exp": expires, "jti": session_id}
    token = jwt.encode(claims, settings.auth_secret, algorithm="HS256")
    return token, session_id, expires


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(
            token, get_settings().auth_secret, algorithms=["HS256"],
            options={"require_exp": True, "require_sub": True, "require_jti": True},
        )
    except JWTError as exc:
        raise ValueError("Invalid session") from exc
