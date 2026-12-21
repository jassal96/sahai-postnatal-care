from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

Role = Literal["ASHA", "ANM", "SUPERVISOR", "ADMIN"]
RiskLevel = Literal["low", "mid", "high"]
Verification = Literal["verified", "unverified", "pending"]


class LoginRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=80)
    pin: str = Field(min_length=1, max_length=128, repr=False)
    role: Role | None = None


class LoginResponse(BaseModel):
    token: str
    expires_at: datetime
    user_id: str
    display_name: str
    role: Role
    remote_operations_mode: bool
    hardware_independent: bool = True


class NfcResolveRequest(BaseModel):
    token: str
    source: Literal["nfc", "manual"] = "nfc"


class NfcResolveResponse(BaseModel):
    mother_token: str
    display_label: str
    assigned_worker_id: str | None
    demo_profile: str | None
    verification_status: str


class EncounterCreateRequest(BaseModel):
    mother_token: str
    source: Literal["nfc", "manual", "remote"] = "nfc"
    remote_mode: bool = False


class EncounterResponse(BaseModel):
    encounter_id: str
    mother_token: str
    created_at: datetime
    created_by: str
    source: str
    verification_status: str
    remote_mode: bool


class VitalsInput(BaseModel):
    encounter_id: str
    age: float = Field(..., ge=12, le=60)
    systolic_bp: float = Field(..., ge=70, le=250)
    diastolic_bp: float = Field(..., ge=40, le=150)
    blood_sugar: float = Field(..., ge=2.0, le=30.0)
    body_temperature: float = Field(..., ge=34.0, le=42.0)
    heart_rate: float = Field(..., ge=40, le=200)
    source: Literal["manual", "voice", "sensor"] = "manual"

    @field_validator("diastolic_bp")
    @classmethod
    def diastolic_lt_systolic(cls, v, info):
        sbp = info.data.get("systolic_bp")
        if sbp is not None and v >= sbp:
            raise ValueError("Diastolic BP must be lower than systolic BP")
        return v


class FactorImpact(BaseModel):
    feature: str
    impact: float
    direction: str
    plain_language: str


class VitalsScoreResponse(BaseModel):
    model_config = {"protected_namespaces": ("model_validate", "model_dump")}
    encounter_id: str
    risk_level: RiskLevel
    confidence: float
    top_factors: list[FactorImpact]
    model_version: str
    timestamp: datetime
    probabilities: dict[str, float]
    escalation_triggered: bool
    disclaimer: str
    simulated_demo: bool = False


class VoiceParseRequest(BaseModel):
    encounter_id: str
    transcript: str | None = None
    language_hint: str | None = None


class ExtractedVitals(BaseModel):
    age: float | None = None
    systolic_bp: float | None = None
    diastolic_bp: float | None = None
    blood_sugar: float | None = None
    body_temperature: float | None = None
    heart_rate: float | None = None
    heard: str
    confidence: float
    language: str
    whisper_version: str
    needs_confirmation: bool = True
    missing_fields: list[str] = []


class ChatRequest(BaseModel):
    encounter_id: str
    message: str


class EvidenceChunk(BaseModel):
    chunk_id: str
    section: str
    source: str
    snippet: str


class ChatResponse(BaseModel):
    reply: str
    evidence: list[EvidenceChunk]
    used_gemini: bool
    fallback_reason: str | None = None
    usage_status: str


class EventRecord(BaseModel):
    event_id: str
    encounter_id: str
    event_type: str
    timestamp: datetime
    source: str
    actor_id: str | None
    verification_status: str
    payload: dict[str, Any] | None = None


class LiveStateResponse(BaseModel):
    encounter_id: str
    current_state: str
    risk_level: str | None
    last_updated: datetime | None
    freshness_seconds: int | None
    freshness: Literal["live", "stale", "unknown"]
    source: str | None
    verification_status: str
    events: list[EventRecord]
    medical_safety_note: str


class EscalateRequest(BaseModel):
    encounter_id: str
    reason: str | None = None


class UsageResponse(BaseModel):
    monthly_budget_inr: float
    estimated_spend_inr: float
    remaining_inr: float
    requests_today: int
    status: str
    circuit_open: bool
    last_reset: str


class HealthResponse(BaseModel):
    status: str
    database: str
    ml_model: str
    whisper: str
    rag: str
    gemini: str
    notification_service: str
    sync_queue: str
    remote_operations_mode: bool


class DashboardSummary(BaseModel):
    total_active_encounters: int
    high_risk: int
    mid_risk: int
    low_risk: int
    unknown_risk: int
    pending_escalations: int
    last_sync: datetime | None
    connectivity: str
    api_budget: UsageResponse
    remote_operations_mode: bool


class CaseCard(BaseModel):
    encounter_id: str
    mother_token: str
    mother_label: str
    risk_level: str | None
    last_update: datetime | None
    verification_status: str
    escalation_status: str
    freshness: str
    worker_id: str


class SyncItem(BaseModel):
    client_event_id: str
    encounter_id: str | None = None
    event_type: str
    payload: dict[str, Any]
    timestamp: datetime


class SyncRequest(BaseModel):
    items: list[SyncItem]


class SyncResponse(BaseModel):
    accepted: int
    duplicates: int
    errors: list[str]
