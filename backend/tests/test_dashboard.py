
import pytest
from sqlalchemy import event

from app.models.database import Event, Notification, RiskPrediction, get_engine, get_session_factory
from app.utils.time import utcnow
from checks.fixtures import seed_cases


@pytest.mark.parametrize("count", [1, 100])
def test_dashboard_reads(client, headers, count):
    with get_session_factory()() as db:
        seed_cases(db, "worker", count)

    queries = []

    def capture(conn, cursor, statement, *args):
        if statement.lstrip().upper().startswith(("SELECT", "WITH")):
            queries.append(statement)

    engine = get_engine()
    event.listen(engine, "before_cursor_execute", capture)
    try:
        response = client.get("/api/dashboard", headers=headers)
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert response.status_code == 200
    body = response.json()
    assert len(body["cases"]) == count
    assert body["summary"]["pending_escalations"] == (count+7)//8
    print(f"{count} encounters: {len(queries)} SQL reads")
    assert len(queries) <= 4


def test_latest_updates_and_no_join_duplicates(client, headers):
    with get_session_factory()() as db:
        seed_cases(db, "worker", 2)
        time = utcnow()
        ident = "sample-0000"
        db.add(Event(id="new", encounter_id=ident, timestamp=time, source="test",
                     verification_status="pending", event_type="SYNCED"))
        db.add(RiskPrediction(id="new", encounter_id=ident, risk_level="mid",
                              confidence=0, probabilities_json="{}", shap_json="{}",
                              model_version="synthetic", created_at=time))
        db.add(Notification(id="new", encounter_id=ident, status="sent", simulated=True,
                            channel="in_app", body="Sample", created_at=time))
        db.commit()
    data = client.get("/api/dashboard", headers=headers).json()
    assert len(data["cases"]) == 2
    assert data["summary"]["last_sync"] == data["cases"][0]["last_update"]
    assert data["summary"]["pending_escalations"] == 0
    assert data["cases"][0]["verification_status"] == "pending"
    assert data["cases"][0]["escalation_status"] == "sent"
    assert data["cases"][0]["risk_level"] == "mid"
