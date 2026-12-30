"""Sends email through Resend, styled like the app."""
import base64
import html
import os
from pathlib import Path

import httpx

APP_NAME = "BugRewind"

# Sent inside each email, so it shows even when the app runs only on your own computer.
LOGO_ID = "bugrewind-logo"
LOGO = base64.b64encode((Path(__file__).parent / "email_logo.png").read_bytes()).decode()


class MailError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def configured() -> bool:
    return bool(os.getenv("RESEND_API_KEY"))


def app_url(path: str = "") -> str:
    return os.getenv("APP_URL", "http://127.0.0.1:8000").rstrip("/") + path


def send(to: str, subject: str, html_body: str, text: str, idempotency_key: str | None = None):
    key = os.getenv("RESEND_API_KEY")
    if not key:
        raise MailError("RESEND_API_KEY is not set.")
    headers = {"Authorization": f"Bearer {key}"}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    message = {
        "from": os.getenv("MAIL_FROM") or f"{APP_NAME} <onboarding@resend.dev>",
        "to": [to], "subject": subject, "html": html_body, "text": text,
        "attachments": [{"filename": "logo.png", "content": LOGO,
                         "content_type": "image/png", "content_id": LOGO_ID}],
    }
    try:
        response = httpx.post("https://api.resend.com/emails", json=message, headers=headers, timeout=15)
    except httpx.HTTPError as exc:
        raise MailError(f"Could not reach Resend: {exc}") from exc
    if response.status_code >= 300:
        raise MailError(f"Resend answered {response.status_code}: {response.text[:300]}", response.status_code)


FONT = "font-family:'IBM Plex Sans',Segoe UI,Helvetica,Arial,sans-serif;"


def layout(title: str, message: str, button: str, url: str, footer: str) -> str:
    """Tables and inline styles, because email programs ignore most modern CSS."""
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark"><title>{html.escape(title)}</title></head>
<body style="margin:0;padding:0;background:#000000;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#000000">
<tr><td align="center" style="padding:32px 16px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:480px;">
    <tr><td style="{FONT}font-size:20px;font-weight:600;color:#d1d5db;padding:0 0 16px;">
      <img src="cid:{LOGO_ID}" width="28" height="28" alt="" style="vertical-align:middle;border:0;margin-right:8px;">Bug<span style="color:#3b82f6;">Rewind</span></td></tr>
    <tr><td bgcolor="#0a0c10" style="background:#0a0c10;border:1px solid #262a32;border-radius:12px;padding:28px 24px;">
      <h1 style="{FONT}margin:0 0 12px;font-size:22px;line-height:1.3;color:#d1d5db;">{html.escape(title)}</h1>
      <p style="{FONT}margin:0 0 24px;font-size:15px;line-height:1.6;color:#9ca3af;">{html.escape(message)}</p>
      <a href="{html.escape(url)}" style="{FONT}display:inline-block;background:#3b82f6;color:#000000;font-size:15px;font-weight:600;text-decoration:none;padding:12px 22px;border-radius:8px;">{html.escape(button)}</a>
    </td></tr>
    <tr><td style="{FONT}font-size:12px;line-height:1.6;color:#9ca3af;padding:16px 4px 0;">{footer}</td></tr>
  </table>
</td></tr>
</table>
</body>
</html>"""


def confirmation_email(username: str, url: str):
    title = "Confirm your email reminders"
    message = f"Hi {username}, confirm this address to get a reminder on days when bugs are due."
    note = "If you did not ask for this, ignore this email. The link works for 24 hours."
    return (title, layout(title, message, "Confirm reminders", url, note),
            f"{message}\n\nConfirm: {url}\n\n{note}")


def reminder_email(username: str, due: int, review_url: str):
    noun = "bug" if due == 1 else "bugs"
    title = f"{due} {noun} to review today"
    message = f"Hi {username}, try to recall each fix before you reveal it. A few minutes is enough."
    footer = "You get this because you turned on email reminders. You can turn them off on your Account page."
    return (title, layout(title, message, "Start review", review_url, footer),
            f"{title}\n\n{message}\n\nStart review: {review_url}\n\n{footer}")


def reset_email(username: str, url: str):
    title = "Reset your password"
    message = f"Hi {username}, choose a new password with the button below."
    note = "If you did not ask for this, ignore this email. Your password stays the same. The link works for 30 minutes."
    return (title, layout(title, message, "Choose new password", url, note),
            f"{message}\n\nReset: {url}\n\n{note}")
