from fastapi.testclient import TestClient

from tests.test_app import fresh_db, register, send  # noqa: F401
from app.main import app


def login(name, password="password123"):
    return send(TestClient(app), "POST", "/api/login", {"username": name, "password": password})


def test_login_with_username_or_email_in_any_case():
    user = register().get("/api/me").json()["user"]
    for name in (user["username"], user["email"], f"  {user['email'].upper()}  "):
        assert login(name).status_code == 200
    assert login(user["email"], "wrong-password").status_code == 401
    assert login("nobody@example.com").status_code == 401


def test_username_and_email_share_one_attempt_limit():
    user = register().get("/api/me").json()["user"]
    for name in [user["username"]] * 3 + [user["email"]] * 2:
        assert login(name, "wrong-password").status_code == 401
    assert login(user["email"], "wrong-password").status_code == 429
