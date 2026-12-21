"""Local operator command. Never accept a PIN on the command line."""
from argparse import ArgumentParser
from getpass import getpass
from typing import get_args

from sqlalchemy import delete

from app.models.database import LoginSession, Mother, User, get_session_factory, init_db
from app.models.schemas import Role
from app.utils.auth import hash_pin
from app.utils.time import utcnow


def main():
    parser = ArgumentParser(description="Create an account or reset an existing PIN")
    parser.add_argument("user_id")
    parser.add_argument("--role", choices=get_args(Role))
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--demo-cases", action="store_true", help="Create three synthetic identities in an empty demo DB")
    args = parser.parse_args()
    uid = args.user_id.strip().lower()
    if not uid or len(uid) > 80:
        parser.error("Enter a worker ID of 1 to 80 characters")
    init_db()
    with get_session_factory()() as db:
        account = db.get(User, uid)
        if args.reset:
            if account is None or args.role:
                parser.error("Reset requires an existing ID and preserves its role")
        elif account or not args.role:
            parser.error("New accounts need an unused ID and --role")
        if args.demo_cases and (args.reset or args.role != "ASHA" or db.query(Mother).first()):
            parser.error("Demo cases require a new ASHA and an empty mother table")
        pin = getpass("New PIN (8 to 32 digits): ")
        if not 8 <= len(pin) <= 32 or not pin.isascii() or not pin.isdigit() or pin != getpass("Repeat PIN: "):
            parser.error("Invalid or mismatched PIN")
        if account is None:
            account = User(id=uid, display_name=uid, role=args.role, active=True, created_at=utcnow())
            db.add(account)
        else:
            db.execute(delete(LoginSession).where(LoginSession.user_id == uid))
        account.pin_hash = hash_pin(pin)
        if args.demo_cases:
            db.flush()
            for label in "ABC":
                db.add(Mother(token=f"SAHAI-M-DEMO{label}", display_label=f"Demo record {label}",
                              assigned_worker_id=uid, created_at=utcnow(), demo_profile=label))
        db.commit()


if __name__ == "__main__":
    main()
