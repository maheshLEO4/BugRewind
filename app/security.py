"""Login sessions, CSRF protection and rate limiting."""
import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .clock import now
from .database import get_db
from .models import Attempt, User, UserSession

SESSION_DAYS = 7
WINDOW = timedelta(minutes=15)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8", "replace")).hexdigest()


def create_session(request: Request, user: User, db: Session):
    end_session(request, db)
    db.execute(delete(UserSession).where(UserSession.expires_at < now()))
    token = secrets.token_urlsafe(32)
    db.add(UserSession(
        token_hash=digest(token), user_id=user.id,
        expires_at=now() + timedelta(days=SESSION_DAYS),
    ))
    db.commit()
    request.session["token"] = token


def end_session(request: Request, db: Session):
    token = request.session.get("token")
    if token:
        db.execute(delete(UserSession).where(UserSession.token_hash == digest(token)))
        db.commit()
    request.session.clear()


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = request.session.get("token")
    if not token:
        return None
    return db.scalar(
        select(User).join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == digest(token), UserSession.expires_at > now())
    )


def current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(401, "Please log in.")
    return user


def csrf_token(request: Request) -> str:
    if "csrf" not in request.session:
        request.session["csrf"] = secrets.token_urlsafe(32)
    return request.session["csrf"]


def verify_csrf(request: Request, x_csrf_token: str = Header("")):
    expected = request.session.get("csrf", "")
    if not expected or not secrets.compare_digest(x_csrf_token.encode(), expected.encode()):
        raise HTTPException(403, "Your session expired. Reload the page and try again.")


def limit_attempts(request: Request, db: Session, account: str, per_account: int, per_ip: int) -> str:
    """Record an attempt, then refuse it if there have been too many.

    Recording first means parallel requests cannot all slip past the count.
    Returns the account key so a success can clear its attempts.
    """
    ip = request.client.host if request.client else "unknown"
    ip_key = digest(ip)
    account_key = digest(f"{ip}|{account}")
    db.execute(delete(Attempt).where(Attempt.at < now() - WINDOW))
    db.commit()
    attempt = Attempt(ip_key=ip_key, account_key=account_key)
    db.add(attempt)
    db.commit()

    def count(column, value):
        return db.scalar(select(func.count()).select_from(Attempt).where(column == value))

    if count(Attempt.account_key, account_key) > per_account or count(Attempt.ip_key, ip_key) > per_ip:
        db.delete(attempt)  # refused attempts do not extend the wait
        db.commit()
        raise HTTPException(429, "Too many attempts. Wait 15 minutes and try again.")
    return account_key


def clear_attempts(db: Session, account_key: str):
    db.execute(delete(Attempt).where(Attempt.account_key == account_key))
    db.commit()
