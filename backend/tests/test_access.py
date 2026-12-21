from datetime import timedelta
from app.models.database import User, LoginSession, get_session_factory
from app.utils.auth import hash_pin, verify_pin
from app.utils.time import utcnow
from app.routes.auth import check_rate
from fastapi import HTTPException
import pytest


def test_unique_salts():
    value = "synthetic-test-input"
    a, b = hash_pin(value), hash_pin(value)
    assert a != b and verify_pin(value, a) and verify_pin(value, b)
    assert not verify_pin(value, "unsupported")


def test_role_checked_against_database(client, worker):
    r = client.post("/api/auth/login", json={**worker, "role": "ADMIN"})
    assert r.status_code == 403


def test_bearer_and_logout(client, headers, worker):
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/dashboard", headers=headers).status_code == 200
    other = client.post("/api/auth/login", json=worker).json()
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/dashboard", headers=headers).status_code == 401
    second = {"Authorization": "Bearer " + other["token"]}
    assert client.get("/api/dashboard", headers=second).status_code == 200


def test_inactive_worker(client, headers):
    with get_session_factory()() as db:
        db.get(User, "worker").active = False
        db.commit()
    assert client.get("/api/dashboard", headers=headers).status_code == 401


def test_expired_session(client, headers):
    with get_session_factory()() as db:
        db.query(LoginSession).one().expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    assert client.get("/api/dashboard", headers=headers).status_code == 401


def test_login_limit(client):
    for _ in range(12):
        check_rate("example")
    with pytest.raises(HTTPException) as rejected:
        check_rate("example")
    assert rejected.value.status_code == 429
