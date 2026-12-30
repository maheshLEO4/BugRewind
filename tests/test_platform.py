"""Security headers, size limits, the clock, the mailer and the daily job."""
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from tests.test_app import add_bug, fresh_db, make_due, register, send  # noqa: F401
from tests.test_reminders import outbox, token  # noqa: F401
from app import clock, mailer, reminders
from app.main import app


def test_security_headers_and_hidden_api_docs():
    client = TestClient(app)
    response = client.get("/api/me")
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert client.get("/api/nothing-here").status_code == 404


def test_oversized_request_is_refused():
    client = register()
    assert add_bug(client, error="x" * 300_000).status_code == 413


def test_clock_uses_the_configured_time_zone(monkeypatch):
    monkeypatch.setenv("APP_TIMEZONE", "Asia/Kolkata")
    utc = datetime.now(timezone.utc).replace(tzinfo=None)
    assert abs(clock.now() - utc - timedelta(hours=5, minutes=30)) < timedelta(seconds=5)
    monkeypatch.setenv("APP_TIMEZONE", "")
    assert clock.today() == date.today()


def test_mailer_reports_problems(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    with pytest.raises(mailer.MailError):
        mailer.send("a@example.com", "s", "h", "t")

    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setattr(mailer.httpx, "post", lambda *a, **k: mailer.httpx.Response(403, text="domain"))
    with pytest.raises(mailer.MailError) as refused:
        mailer.send("a@example.com", "s", "h", "t", idempotency_key="abc")
    assert refused.value.status == 403

    def offline(*args, **kwargs):
        raise mailer.httpx.ConnectError("offline")

    monkeypatch.setattr(mailer.httpx, "post", offline)
    with pytest.raises(mailer.MailError, match="Could not reach Resend"):
        mailer.send("a@example.com", "s", "h", "t")


def test_email_text_is_escaped():
    _, html, _ = mailer.reset_email("<script>", "http://x/email#reset=1")
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_daily_job_command(outbox, capsys):
    client = register()
    add_bug(client)
    make_due()
    send(client, "POST", "/api/reminders", {"enabled": True})
    send(TestClient(app), "POST", "/api/email/confirm", {"token": token(outbox[0], "confirm")})
    reminders.main()
    assert "1 reminder(s) sent, 0 failed." in capsys.readouterr().out


def test_daily_job_needs_a_key(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        reminders.main()


def test_reset_needs_email_to_be_set_up(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    reply = send(TestClient(app), "POST", "/api/password/forgot", {"email": "a@example.com"})
    assert reply.status_code == 503
