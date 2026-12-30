import re

from fastapi.testclient import TestClient

from tests.test_app import fresh_db, register, send  # noqa: F401
from tests.test_reminders import outbox  # noqa: F401
from app.main import app


def test_reset_link_works_once_and_logs_other_devices_out(outbox):
    owner = register()
    visitor = TestClient(app)
    email = owner.get("/api/me").json()["user"]["email"]
    reply = send(visitor, "POST", "/api/password/forgot", {"email": email.upper()})
    assert reply.status_code == 200
    token = re.search(r"#reset=([\w.-]+)", outbox[0]["text"]).group(1)

    body = {"token": token, "new_password": "brand-new-pass1"}
    assert send(visitor, "POST", "/api/password/reset", body).status_code == 200
    assert owner.get("/api/dashboard").status_code == 401
    assert send(visitor, "POST", "/api/password/reset", body).status_code == 400
    username = "asha"
    assert send(visitor, "POST", "/api/login", {"username": username, "password": "brand-new-pass1"}).status_code == 200


def test_unknown_email_gets_the_same_reply_and_requests_are_limited(outbox):
    register()
    visitor = TestClient(app)
    for _ in range(3):
        assert send(visitor, "POST", "/api/password/forgot", {"email": "nobody@example.com"}).status_code == 200
    assert send(visitor, "POST", "/api/password/forgot", {"email": "nobody@example.com"}).status_code == 429
    assert outbox == []
    bad = {"token": "made-up", "new_password": "brand-new-pass1"}
    assert send(visitor, "POST", "/api/password/reset", bad).status_code == 400
