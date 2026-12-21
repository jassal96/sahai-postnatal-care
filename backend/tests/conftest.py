"""Every test uses an isolated database, fresh keys and fake people."""
import secrets
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import get_settings
from app.models import database as db
from app.routes import auth
from app.utils.auth import hash_pin
from app.utils.time import utcnow


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTH_SECRET", secrets.token_urlsafe(48))
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "test.db"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "no-model"))
    monkeypatch.setenv("WHO_CHUNKS_PATH", str(tmp_path / "no-chunks"))
    get_settings.cache_clear()
    auth._windows.clear()
    try:
        with TestClient(app) as c:
            yield c
    finally:
        if db._engine is not None:
            db._engine.dispose()
        db._engine = db._SessionLocal = None
        get_settings.cache_clear()


@pytest.fixture
def worker(client):
    pin = str(10000000 + secrets.randbelow(90000000))
    with db.get_session_factory()() as session:
        session.add(db.User(id="worker", display_name="Synthetic", role="ASHA",
                            pin_hash=hash_pin(pin), created_at=utcnow()))
        session.commit()
    return {"user_id": "worker", "pin": pin}


@pytest.fixture
def headers(client, worker):
    r = client.post("/api/auth/login", json=worker)
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["token"]}
