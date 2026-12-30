"""Email reminder settings, and the daily job: python -m app.reminders"""
import os
import time
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from itsdangerous import BadData, URLSafeTimedSerializer
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .clock import today as current_date
from . import mailer
from .database import Base, SessionLocal, engine, get_db
from .models import Bug, Reminder, User
from .security import current_user, limit_attempts, verify_csrf

router = APIRouter(prefix="/api")
CONFIRM_SECONDS = 24 * 3600


def signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(os.environ["SECRET_KEY"], salt="email-confirm")


def make_token(user: User) -> str:
    return signer().dumps([user.id, user.email])


def read_token(token: str, db: Session) -> Reminder:
    """The token travels after # in the link, so it never appears in server logs."""
    invalid = HTTPException(400, "This link is invalid or has expired.")
    try:
        user_id, email = signer().loads(token, max_age=CONFIRM_SECONDS)
    except (BadData, ValueError, TypeError):
        raise invalid
    user = db.get(User, user_id)
    reminder = db.get(Reminder, user_id)
    if user is None or user.email != email or reminder is None:
        raise invalid
    return reminder


def status(user: User, reminder: Reminder | None) -> dict:
    return {
        "available": mailer.configured(),
        "email": user.email,
        "enabled": bool(reminder and reminder.enabled),
        "confirmed": bool(reminder and reminder.confirmed),
    }


class ReminderForm(BaseModel):
    enabled: bool


class TokenForm(BaseModel):
    token: str = Field(max_length=500)


@router.get("/reminders")
def get_setting(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return status(user, db.get(Reminder, user.id))


@router.post("/reminders", dependencies=[Depends(verify_csrf)])
def set_setting(
    data: ReminderForm,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    reminder = db.get(Reminder, user.id)
    if data.enabled and not (reminder and reminder.confirmed):
        if not mailer.configured():
            raise HTTPException(503, "Email is not set up on this server.")
        limit_attempts(request, db, f"reminder:{user.id}", per_account=3, per_ip=30)
        url = mailer.app_url(f"/email#confirm={make_token(user)}")
        try:
            mailer.send(user.email, *mailer.confirmation_email(user.username, url))
        except mailer.MailError as exc:
            print(f"Confirmation email failed: {exc}")
            raise HTTPException(
                502, "Could not send the email. Without a verified domain, Resend only sends "
                     "to the address on your Resend account.")
    if reminder is None:
        reminder = Reminder(user_id=user.id)
        db.add(reminder)
    reminder.enabled = data.enabled
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Please try again.")
    return status(user, reminder)


@router.post("/email/confirm", dependencies=[Depends(verify_csrf)])
def confirm(data: TokenForm, db: Session = Depends(get_db)):
    reminder = read_token(data.token, db)
    if not reminder.enabled:
        raise HTTPException(400, "Reminders were turned off. Turn them on again from your Account page.")
    reminder.confirmed = True
    db.commit()
    return {"message": "Email reminders are on."}


def send_due_reminders(db: Session, today: date | None = None) -> tuple[int, int]:
    """Send at most one email a day to each confirmed user with due bugs."""
    day = today or current_date()
    rows = db.execute(
        select(User, func.count(Bug.id))
        .join(Reminder, Reminder.user_id == User.id)
        .join(Bug, Bug.user_id == User.id)
        .where(Reminder.enabled, Reminder.confirmed, Bug.next_review_date <= day)
        .group_by(User.id)
    ).all()
    sent = failed = 0
    for user, due in rows:
        # Claim day's email first, so two runs at once cannot both send it.
        claimed = db.execute(
            update(Reminder)
            .where(Reminder.user_id == user.id, or_(Reminder.last_sent.is_(None), Reminder.last_sent < day))
            .values(last_sent=day)
        ).rowcount
        db.commit()
        if not claimed:
            continue
        try:
            mailer.send(user.email, *mailer.reminder_email(user.username, due, mailer.app_url("/review")),
                        idempotency_key=f"reminder-{user.id}-{day.isoformat()}")
            sent += 1
        except mailer.MailError as exc:
            failed += 1
            print(f"Reminder for user {user.id} failed: {exc}")
            db.execute(update(Reminder).where(Reminder.user_id == user.id).values(last_sent=None))
            db.commit()
            if exc.status == 429:  # daily quota reached; try again on the next run
                break
        time.sleep(0.2)  # stay under Resend's request rate limit
    return sent, failed


def main():
    if not mailer.configured():
        raise SystemExit("RESEND_API_KEY is not set in .env")
    if len(os.getenv("SECRET_KEY", "")) < 32:
        raise SystemExit("SECRET_KEY is missing from .env")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        sent, failed = send_due_reminders(db)
    print(f"{current_date()}: {sent} reminder(s) sent, {failed} failed.")


if __name__ == "__main__":
    main()
