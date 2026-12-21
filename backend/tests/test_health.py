from app.models.database import User, get_session_factory


def test_empty_start(client):
    assert client.get("/").json()["name"] == "SahAI"
    assert client.get("/api/system/health").status_code == 200
    with get_session_factory()() as db:
        assert db.query(User).count() == 0


def test_login_with_worker(client, worker):
    res = client.post("/api/auth/login", json={**worker, "user_id": " WORKER "})
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-store"
    assert "token" in res.json() and "expires_at" in res.json()
    assert not {"pin", "pin_hash"} & res.json().keys()


def test_wrong_pin_rejected(client, worker):
    assert client.post("/api/auth/login", json={**worker, "pin": "invalid"}).status_code == 401


def test_invalid_login_body_does_not_echo_sensitive_fields(client):
    marker = "synthetic-value" * 10
    reply = client.post("/api/auth/login", json={"user_id": "sample", "pin": marker})
    assert reply.status_code == 422 and marker not in reply.text
