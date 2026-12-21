from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker

from app.config import get_settings

Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True)
    display_name = Column(String, nullable=False)
    role = Column(String, nullable=False)  # ASHA | ANM | SUPERVISOR | ADMIN
    pin_hash = Column(String, nullable=False)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, nullable=False)


class LoginSession(Base):
    __tablename__ = "login_sessions"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False, index=True)


class Mother(Base):
    __tablename__ = "mothers"
    token = Column(String, primary_key=True)  # pseudonymous NFC token
    display_label = Column(String, nullable=False)
    assigned_worker_id = Column(String, ForeignKey("users.id"), nullable=True)
    demo_profile = Column(String, nullable=True)  # A | B | C | null
    created_at = Column(DateTime, nullable=False)


class Encounter(Base):
    __tablename__ = "encounters"
    id = Column(String, primary_key=True)
    mother_token = Column(String, ForeignKey("mothers.token"), nullable=False)
    created_at = Column(DateTime, nullable=False)
    created_by = Column(String, ForeignKey("users.id"), nullable=False)
    source = Column(String, nullable=False)  # nfc | manual | remote
    verification_status = Column(String, nullable=False, default="verified")
    remote_mode = Column(Boolean, default=False)
    closed = Column(Boolean, default=False)

    events = relationship("Event", back_populates="encounter", order_by="Event.timestamp")


class Vital(Base):
    __tablename__ = "vitals"
    id = Column(String, primary_key=True)
    encounter_id = Column(String, ForeignKey("encounters.id"), nullable=False)
    age = Column(Float, nullable=False)
    systolic_bp = Column(Float, nullable=False)
    diastolic_bp = Column(Float, nullable=False)
    blood_sugar = Column(Float, nullable=False)
    body_temperature = Column(Float, nullable=False)
    heart_rate = Column(Float, nullable=False)
    source = Column(String, nullable=False)  # manual | voice | sensor
    captured_at = Column(DateTime, nullable=False)
    captured_by = Column(String, ForeignKey("users.id"), nullable=False)


class RiskPrediction(Base):
    __tablename__ = "risk_predictions"
    id = Column(String, primary_key=True)
    encounter_id = Column(String, ForeignKey("encounters.id"), nullable=False)
    risk_level = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    probabilities_json = Column(Text, nullable=False)
    shap_json = Column(Text, nullable=False)
    model_version = Column(String, nullable=False)
    created_at = Column(DateTime, nullable=False)


class Event(Base):
    __tablename__ = "events"
    id = Column(String, primary_key=True)
    encounter_id = Column(String, ForeignKey("encounters.id"), nullable=False)
    event_type = Column(String, nullable=False)
    timestamp = Column(DateTime, nullable=False)
    source = Column(String, nullable=False)
    actor_id = Column(String, nullable=True)
    verification_status = Column(String, nullable=False, default="verified")
    payload_json = Column(Text, nullable=True)
    encounter = relationship("Encounter", back_populates="events")


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(String, primary_key=True)
    encounter_id = Column(String, ForeignKey("encounters.id"), nullable=False)
    channel = Column(String, nullable=False)  # sms | in_app
    simulated = Column(Boolean, default=True)
    status = Column(String, nullable=False)  # queued | sent | failed | simulated
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False)
    recipient_role = Column(String, nullable=True)


class GuidelineChunk(Base):
    __tablename__ = "guideline_chunks"
    id = Column(String, primary_key=True)
    source = Column(String, nullable=False)
    section = Column(String, nullable=False)
    text = Column(Text, nullable=False)


class ApiUsage(Base):
    __tablename__ = "api_usage"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts = Column(DateTime, nullable=False)
    requests = Column(Integer, default=0)
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    estimated_cost_inr = Column(Float, default=0.0)
    blocked = Column(Boolean, default=False)
    reason = Column(String, nullable=True)


class SyncQueueItem(Base):
    __tablename__ = "sync_queue"
    id = Column(String, primary_key=True)
    client_event_id = Column(String, nullable=False)
    encounter_id = Column(String, nullable=True)
    payload_json = Column(Text, nullable=False)
    status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime, nullable=False)
    processed_at = Column(DateTime, nullable=True)
    __table_args__ = (UniqueConstraint("client_event_id", name="uq_sync_client_event"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String, primary_key=True)
    timestamp = Column(DateTime, nullable=False)
    actor_id = Column(String, nullable=True)
    action = Column(String, nullable=False)
    encounter_id = Column(String, nullable=True)
    detail = Column(Text, nullable=True)


_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        url = settings.resolved_db_url
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        _engine = create_engine(url, connect_args=connect_args, future=True)

        if url.startswith("sqlite"):

            @event.listens_for(_engine, "connect")
            def _fk(dbapi_connection, _rec):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

    return _engine


def get_session_factory():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), autocommit=False, autoflush=False, class_=Session)
    return _SessionLocal


def get_db():
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from pathlib import Path

    settings = get_settings()
    if settings.resolved_db_url.startswith("sqlite:///"):
        db_path = Path(settings.resolved_db_url.replace("sqlite:///", ""))
        db_path.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=get_engine())
