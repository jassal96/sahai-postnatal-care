from unittest.mock import patch
import secrets
from app.accounts import main


def test_provision_and_reset(client):
    def provision(*args):
        pin = str(10000000 + secrets.randbelow(90000000))
        with patch("sys.argv", ["accounts", "tester", *args]), patch("app.accounts.getpass", return_value=pin):
            main()
        r = client.post("/api/auth/login", json={"user_id": "tester", "pin": pin})
        assert r.status_code == 200
        return {"Authorization": "Bearer " + r.json()["token"]}

    initial = provision("--role", "ASHA", "--demo-cases")
    assert client.get("/api/dashboard", headers=initial).status_code == 200
    current = provision("--reset")
    assert client.get("/api/dashboard", headers=initial).status_code == 401
    assert client.get("/api/dashboard", headers=current).status_code == 200
