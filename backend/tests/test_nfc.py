"""Exercise the actual SQLAlchemy / FastAPI NFC contract."""
from app.models.database import Mother, User, Encounter, get_session_factory
from app.utils.time import utcnow


def test_assigned_record(client, headers):
    with get_session_factory()() as db:
        db.add(Mother(token="SYNTHETIC", display_label="Example",
                      assigned_worker_id="worker", created_at=utcnow()))
        db.commit()
    assert client.post("/api/nfc/resolve", json={"token": "SYNTHETIC"}).status_code == 401
    r = client.post("/api/nfc/resolve", headers=headers, json={"token": "SYNTHETIC"})
    assert r.status_code == 200
    r = client.post("/api/encounters", headers=headers, json={"mother_token": "SYNTHETIC"})
    assert r.status_code == 200
    path = "/api/encounters/" + r.json()["encounter_id"]
    assert client.get(path, headers=headers).status_code == 200


def test_assignment_and_sync_boundaries(client, headers):
    with get_session_factory()() as db:
        db.add(User(id="second", display_name="Example", role="ANM", active=False,
                    pin_hash="disabled", created_at=utcnow()))
        db.flush()
        db.add(Mother(token="SYNTHETIC", display_label="Example",
                      assigned_worker_id="second", created_at=utcnow()))
        db.flush()
        db.add(Encounter(id="example", mother_token="SYNTHETIC", created_by="second",
                         source="manual", created_at=utcnow()))
        db.commit()
    for path, payload in [
        ("/api/nfc/resolve", {"token": "SYNTHETIC"}),
        ("/api/encounters", {"mother_token": "SYNTHETIC"}),
        ("/api/sync", {"items": [{"client_event_id": "sample", "encounter_id": "example",
                                  "event_type": "example", "timestamp": utcnow().isoformat(),
                                  "payload": {}}]}),
    ]:
        assert client.post(path, headers=headers, json=payload).status_code == 403
    assert client.get("/api/encounters/example", headers=headers).status_code == 403
    assert client.get("/api/dashboard", headers=headers).json()["cases"] == []
    with get_session_factory()() as db:
        db.get(User, "worker").role = "SUPERVISOR"
        db.commit()
    assert client.get("/api/encounters/example", headers=headers).status_code == 200
    assert client.post("/api/encounters", headers=headers, json={"mother_token":"SYNTHETIC"}).status_code == 403


def test_missing_artifact_never_returns_a_risk_estimate(client, headers):
    with get_session_factory()() as db:
        db.add(Mother(token="FIXTURE", display_label="Example", created_at=utcnow()))
        db.flush()
        db.add(Encounter(id="example", mother_token="FIXTURE", created_by="worker",
                         source="manual", created_at=utcnow()))
        db.commit()
    r = client.post("/api/vitals", headers=headers, json=dict(
        encounter_id="example", age=30, systolic_bp=115, diastolic_bp=75,
        blood_sugar=6, body_temperature=37, heart_rate=76))
    assert r.status_code == 503 and "risk_level" not in r.json()
