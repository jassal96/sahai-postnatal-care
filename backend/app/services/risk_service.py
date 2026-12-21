import json
import uuid

from sqlalchemy.orm import Session

from app.models.database import Encounter, RiskPrediction, Vital
from app.models.risk_model import get_risk_model
from app.models.schemas import FactorImpact, VitalsInput, VitalsScoreResponse
from app.services.event_service import append_event
from app.services.shap_service import shap_top_factors, technical_shap
from app.utils.time import utcnow

DISCLAIMER = (
    "SahAI is a clinical decision-support and escalation tool. "
    "It is not a diagnosis and does not replace a doctor, nurse, or midwife. "
    "The current assessment indicates a risk category for worker review. "
    "Follow local referral protocols. Never treat a 'low' score as proof of safety."
)


def score_vitals(db: Session, payload: VitalsInput, actor_id: str, demo_profile: str | None) -> VitalsScoreResponse:
    encounter = db.get(Encounter, payload.encounter_id)
    if not encounter:
        raise ValueError("Encounter not found")

    now = utcnow()
    vital = Vital(
        id=str(uuid.uuid4()),
        encounter_id=payload.encounter_id,
        age=payload.age,
        systolic_bp=payload.systolic_bp,
        diastolic_bp=payload.diastolic_bp,
        blood_sugar=payload.blood_sugar,
        body_temperature=payload.body_temperature,
        heart_rate=payload.heart_rate,
        source=payload.source,
        captured_at=now,
        captured_by=actor_id,
    )
    db.add(vital)
    append_event(
        db,
        encounter_id=payload.encounter_id,
        event_type="VITALS_CAPTURED",
        source=payload.source,
        actor_id=actor_id,
        payload={"vital_id": vital.id, "source": payload.source},
    )

    features = {
        "age": payload.age,
        "systolic_bp": payload.systolic_bp,
        "diastolic_bp": payload.diastolic_bp,
        "blood_sugar": payload.blood_sugar,
        "body_temperature": payload.body_temperature,
        "heart_rate": payload.heart_rate,
    }
    prediction = get_risk_model().predict(features)
    all_factors = shap_top_factors(features, prediction, top_k=6)
    factors = all_factors[:3]
    tech = technical_shap(features, prediction, all_factors)

    pred_row = RiskPrediction(
        id=str(uuid.uuid4()),
        encounter_id=payload.encounter_id,
        risk_level=prediction["risk_level"],
        confidence=prediction["confidence"],
        probabilities_json=json.dumps(prediction["probabilities"]),
        shap_json=json.dumps(tech),
        model_version=prediction["model_version"],
        created_at=now,
    )
    db.add(pred_row)

    append_event(
        db,
        encounter_id=payload.encounter_id,
        event_type="RISK_SCORED",
        source="local_ml",
        actor_id=actor_id,
        payload={
            "risk_level": prediction["risk_level"],
            "confidence": prediction["confidence"],
            "model_version": prediction["model_version"],
            "probabilities": prediction["probabilities"],
        },
    )
    append_event(
        db,
        encounter_id=payload.encounter_id,
        event_type="SHAP_GENERATED",
        source="local_ml",
        actor_id=actor_id,
        payload={"top_factors": factors, "model_version": prediction["model_version"]},
    )

    escalate = prediction["risk_level"] == "high"
    return VitalsScoreResponse(
        encounter_id=payload.encounter_id,
        risk_level=prediction["risk_level"],
        confidence=round(prediction["confidence"], 4),
        top_factors=[FactorImpact(**f) for f in factors[:3]],
        model_version=prediction["model_version"],
        timestamp=now,
        probabilities={k: round(v, 4) for k, v in prediction["probabilities"].items()},
        escalation_triggered=escalate,
        disclaimer=DISCLAIMER,
        simulated_demo=bool(demo_profile),
    )
