"""Attacks the app should withstand."""
import pytest
from fastapi.testclient import TestClient

from tests.test_app import add_bug, fresh_db, register, send  # noqa: F401 (sets up the test database)
from app.main import app

LOGIN = {"username": "asha", "password": "password123"}
WRONG = {"username": "asha", "password": "wrong-password"}


def test_copied_cookie_dies_on_logout():
    client = register()
    stolen = client.cookies["session"]
    send(client, "POST", "/api/logout")
    assert TestClient(app, cookies={"session": stolen}).get("/api/bugs").status_code == 401


def test_password_change_logs_out_other_devices():
    first = register()
    second = TestClient(app)
    send(second, "POST", "/api/login", LOGIN)
    body = {"current_password": "nope", "new_password": "brand-new-pass"}
    assert send(first, "POST", "/api/password", body).status_code == 400
    body["current_password"] = "password123"
    assert send(first, "POST", "/api/password", body).status_code == 200
    assert first.get("/api/bugs").status_code == 200
    assert second.get("/api/bugs").status_code == 401
    assert send(second, "POST", "/api/login", LOGIN).status_code == 401


def test_login_is_rate_limited():
    register()
    client = TestClient(app)
    codes = [send(client, "POST", "/api/login", WRONG).status_code for _ in range(7)]
    assert codes == [401] * 5 + [429] * 2
    assert send(client, "POST", "/api/login", LOGIN).status_code == 429


def test_oversized_request_refused():
    client = register()
    assert add_bug(client, error="x" * 300_000).status_code == 413


@pytest.mark.parametrize("method,path,body", [
    ("POST", "/api/bugs", '{"error_text": "\\ud800", "fix_text": "y"}'),
    ("POST", "/api/bugs", '{"error_text": "a", "fix_text": "y", "tag": "\\udfff"}'),
    ("POST", "/api/bugs", "{not json"),
    ("POST", "/api/bugs", "[1, 2]"),
    ("POST", "/api/bugs", "[" * 100_000),
    ("POST", "/api/login", '{"username": "\\ud800", "password": "x"}'),
    ("POST", "/api/login", '{"username": "asha", "password": "\\ud800"}'),
    ("POST", "/api/password", '{"current_password": "\\ud800", "new_password": "abcdefgh1"}'),
    ("DELETE", "/api/bugs/99999999999999999999999999", None),
    ("POST", "/api/review/99999999999999999999999999", '{"result": "forgot"}'),
    ("GET", "/api/bugs?offset=99999999999999999999999999", None),
    ("GET", "/..%2F..%2F.env", None),
])
def test_bad_input_never_crashes(method, path, body):
    client = register()
    token = client.get("/api/me").json()["csrf"]
    response = client.request(
        method, path, content=body,
        headers={"X-CSRF-Token": token, "Content-Type": "application/json"},
    )
    assert response.status_code < 500
    assert "SECRET_KEY" not in response.text
