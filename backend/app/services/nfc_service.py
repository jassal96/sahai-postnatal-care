"""NFC identifies a mother via a pseudonymous token only. No clinical data on the tag."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.database import Mother


class NFCService:
    def scan_tag(self, raw: str) -> str:
        token = raw.strip().upper()
        if token.startswith("SAHAI-M-"):
            return token
        if token.startswith("SAHAI"):
            return token
        return f"SAHAI-M-{token}" if not token.startswith("SAHAI-M-") else token

    def resolve_token(self, db: Session, token: str) -> Mother | None:
        normalized = self.scan_tag(token)
        mother = db.get(Mother, normalized)
        if mother:
            return mother
        # allow lookup without prefix
        return db.execute(select(Mother).where(Mother.token == token.strip().upper())).scalar_one_or_none()


nfc_service = NFCService()
