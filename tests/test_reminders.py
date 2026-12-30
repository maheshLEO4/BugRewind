import re

import pytest
from fastapi.testclient import TestClient

from tests.test_app import add_bug, fresh_db, make_due, register, send  # noqa: F401
from app import mailer
from app.database import SessionLocal
from app.main import app
from app.reminders import send_due_reminders


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setattr(mailer, "send", lambda to, subject, html, text, idempotency_key=None:
                        sent.append({"to": to, "subject": subject, "html": html, "text": text}))
    return sent


def token(message, kind):
    return re.search(rf"#{kind}=([\w.-]+)", message["text"]).group(1)


def run_job():
    with SessionLocal() as db:
        return send_due_reminders(db)


def test_confirm_then_one_reminder_a_day_then_turn_off(outbox):
    client = register()
    add_bug(client)
    make_due()
    assert run_job() == (0, 0)  # off by default
    state = send(client, "POST", "/api/reminders", {"enabled": True}).json()
    assert state["enabled"] and not state["confirmed"]
    assert run_job() == (0, 0)  # not confirmed yet

    visitor = TestClient(app)  # the link works without logging in
    assert send(visitor, "POST", "/api/email/confirm", {"token": token(outbox[0], "confirm")}).status_code == 200
    assert run_job() == (1, 0)
    assert run_job() == (0, 0)  # already sent today
    assert outbox[-1]["to"] == "asha@example.com" and outbox[-1]["subject"] == "1 bug to review today"
    assert "KeyError" not in outbox[-1]["html"]  # saved errors stay private

    assert "#stop=" not in outbox[-1]["html"]
    send(client, "POST", "/api/reminders", {"enabled": False})  # turned off from the Account page
    assert client.get("/api/reminders").json()["enabled"] is False


def test_nothing_due_means_no_email(outbox):
    client = register()
    add_bug(client)  # due tomorrow
    send(client, "POST", "/api/reminders", {"enabled": True})
    send(client, "POST", "/api/email/confirm", {"token": token(outbox[0], "confirm")})
    assert run_job() == (0, 0)


def test_tokens_cannot_be_forged_or_swapped(outbox):
    client = register()
    send(client, "POST", "/api/reminders", {"enabled": True})
    good = token(outbox[0], "confirm")
    for value in ("junk", good + "x"):
        assert send(client, "POST", "/api/email/confirm", {"token": value}).status_code == 400


def test_failed_send_is_reported_and_retried(outbox, monkeypatch):
    client = register()
    add_bug(client)
    make_due()
    send(client, "POST", "/api/reminders", {"enabled": True})
    send(client, "POST", "/api/email/confirm", {"token": token(outbox[0], "confirm")})

    def fail(*args, **kwargs):
        raise mailer.MailError("nope", 403)

    working = mailer.send
    monkeypatch.setattr(mailer, "send", fail)
    assert run_job() == (0, 1)
    monkeypatch.setattr(mailer, "send", working)
    assert run_job() == (1, 0)


def test_confirmation_failure_and_limit(outbox, monkeypatch):
    client = register()
    for _ in range(3):
        assert send(client, "POST", "/api/reminders", {"enabled": True}).status_code == 200
    assert send(client, "POST", "/api/reminders", {"enabled": True}).status_code == 429
    other = register("ravi")

    def fail(*args, **kwargs):
        raise mailer.MailError("nope", 403)

    monkeypatch.setattr(mailer, "send", fail)
    assert send(other, "POST", "/api/reminders", {"enabled": True}).status_code == 502
    assert other.get("/api/reminders").json()["enabled"] is False


def test_email_carries_the_logo(monkeypatch):
    posted = {}

    def fake_post(url, json, headers, timeout):
        posted.update(json)
        return mailer.httpx.Response(200)

    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setattr(mailer.httpx, "post", fake_post)
    mailer.send("a@example.com", *mailer.confirmation_email("asha", "http://x/email"))
    logo = posted["attachments"][0]
    assert logo["content"] and f'cid:{logo["content_id"]}' in posted["html"]
