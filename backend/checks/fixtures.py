"""Synthetic records for tests only. No model inference or live notifications."""
from datetime import timedelta

from app.models.database import Encounter, Event, Mother, Notification, RiskPrediction
from app.utils.time import utcnow


def seed_cases(db, worker, count):
    now = utcnow()
    levels = ("high", "mid", "low", None, "mid", "low", "low", None)
    for i in range(count):
        key = f"sample-{i:04d}"
        when = now - timedelta(minutes=i * 8)
        level = levels[i % len(levels)]
        db.add(Mother(token=key, display_label=f"Demo record {i+1:02d}",
                      assigned_worker_id=worker, created_at=when))
        db.flush()
        db.add(Encounter(id=key, mother_token=key, created_at=when,
                         created_by=worker, source="manual"))
        db.flush()
        db.add(Event(id=key, encounter_id=key, event_type="ENCOUNTER_CREATED",
                     timestamp=when, source="fixture", actor_id=worker, verification_status="verified"))
        if level:
            db.add(RiskPrediction(id=key, encounter_id=key, risk_level=level,
                                  confidence=0, probabilities_json="{}", shap_json="{}",
                                  model_version="synthetic", created_at=when))
        if level == "high":
            db.add(Notification(id=key, encounter_id=key, channel="in_app", body="Sample",
                                simulated=True, status="simulated", created_at=when))
    db.commit()
