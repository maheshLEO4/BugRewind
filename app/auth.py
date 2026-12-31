"""Registration, login and logout."""
import os

import bcrypt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from itsdangerous import BadData, URLSafeTimedSerializer
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import mailer
from .database import get_db
from .models import Reminder, User, UserSession
from .schemas import ForgotForm, LoginForm, PasswordForm, ProfileForm, RegisterForm, ResetForm
from .security import (
    clear_attempts, create_session, csrf_token, current_user, digest, end_session,
    limit_attempts, optional_user, verify_csrf,
)

router = APIRouter(prefix="/api")

# Checked when the username does not exist, so both failures take equally long.
DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def check_password(password: str, password_hash: str | None) -> bool:
    raw = password.encode()
    if len(raw) > 72:
        return False
    matches = bcrypt.checkpw(raw, password_hash.encode() if password_hash else DUMMY_HASH)
    return matches and password_hash is not None


def session_info(request: Request, user: User | None):
    return {
        "user": {"username": user.username, "email": user.email} if user else None,
        "csrf": csrf_token(request),
    }


@router.get("/me")
def me(request: Request, user: User | None = Depends(optional_user)):
    return session_info(request, user)


@router.post("/register", status_code=201, dependencies=[Depends(verify_csrf)])
def register(data: RegisterForm, request: Request, db: Session = Depends(get_db)):
    limit_attempts(request, db, "register", per_account=10, per_ip=30)
    taken = HTTPException(409, "That username or email is already registered.")
    exists = db.scalar(
        select(User.id).where(or_(User.username == data.username, User.email == data.email))
    )
    if exists:
        raise taken

    user = User(username=data.username, email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # someone registered the same name a moment earlier
        db.rollback()
        raise taken

    create_session(request, user, db)
    return session_info(request, user)


@router.post("/login", dependencies=[Depends(verify_csrf)])
def login(data: LoginForm, request: Request, db: Session = Depends(get_db)):
    name = data.username.strip().lower()
    # Usernames cannot contain "@", so one box can take either without confusion.
    user = db.scalar(select(User).where(User.email == name if "@" in name else User.username == name))
    # Count by account, so switching between username and email gives no extra tries.
    key = limit_attempts(request, db, user.username if user else name, per_account=5, per_ip=30)
    if not check_password(data.password, user.password_hash if user else None):
        raise HTTPException(401, "Wrong username, email or password.")
    clear_attempts(db, key)
    create_session(request, user, db)
    return session_info(request, user)


@router.post("/profile", dependencies=[Depends(verify_csrf)])
def change_profile(
    data: ProfileForm,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    key = limit_attempts(request, db, f"password:{user.id}", per_account=5, per_ip=30)
    if not check_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Current password is wrong.")
    clear_attempts(db, key)

    taken = HTTPException(409, "That username or email is already registered.")
    other = db.scalar(select(User.id).where(
        User.id != user.id, or_(User.username == data.username, User.email == data.email)
    ))
    if other:
        raise taken
    if data.email != user.email:
        # The new address has not been confirmed, so reminders stop until it is.
        reminder = db.get(Reminder, user.id)
        if reminder:
            reminder.enabled = reminder.confirmed = False
            reminder.last_sent = None
    user.username, user.email = data.username, data.email
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise taken
    return session_info(request, user)


@router.post("/password", dependencies=[Depends(verify_csrf)])
def change_password(
    data: PasswordForm,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    key = limit_attempts(request, db, f"password:{user.id}", per_account=5, per_ip=30)
    if not check_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Current password is wrong.")
    clear_attempts(db, key)
    user.password_hash = hash_password(data.new_password)
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))  # log out everywhere
    db.commit()
    create_session(request, user, db)
    return session_info(request, user)


@router.post("/logout", dependencies=[Depends(verify_csrf)])
def logout(request: Request, db: Session = Depends(get_db)):
    end_session(request, db)
    return session_info(request, None)


RESET_SECONDS = 30 * 60


def reset_signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(os.environ["SECRET_KEY"], salt="password-reset")


def send_reset_email(email: str, username: str, url: str):
    try:
        mailer.send(email, *mailer.reset_email(username, url))
    except mailer.MailError as exc:
        print(f"Password reset email failed: {exc}")


@router.post("/password/forgot", dependencies=[Depends(verify_csrf)])
def forgot_password(
    data: ForgotForm,
    request: Request,
    tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    if not mailer.configured():
        raise HTTPException(503, "Email is not set up on this server.")
    limit_attempts(request, db, f"forgot:{data.email}", per_account=3, per_ip=30)
    user = db.scalar(select(User).where(User.email == data.email))
    if user:
        # The old password's fingerprint makes the link stop working once it has been used.
        token = reset_signer().dumps([user.id, digest(user.password_hash)])
        # Sent after replying, so the reply takes as long whether or not the account exists.
        tasks.add_task(send_reset_email, user.email, user.username, mailer.app_url(f"/email#reset={token}"))
    return {"message": "If an account uses that email, we sent it a link. It works for 30 minutes."}


@router.post("/password/reset", dependencies=[Depends(verify_csrf)])
def reset_password(data: ResetForm, db: Session = Depends(get_db)):
    invalid = HTTPException(400, "This link is invalid or has expired.")
    try:
        user_id, fingerprint = reset_signer().loads(data.token, max_age=RESET_SECONDS)
    except (BadData, ValueError, TypeError):
        raise invalid
    user = db.get(User, user_id, with_for_update=True)
    if user is None or digest(user.password_hash) != fingerprint:
        raise invalid
    user.password_hash = hash_password(data.new_password)
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))  # log out everywhere
    db.commit()
    return {"message": "Password changed. Log in with your new password."}
