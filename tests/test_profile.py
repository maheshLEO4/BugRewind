from fastapi.testclient import TestClient

from tests.test_app import add_bug, fresh_db, register, send  # noqa: F401
from app.database import SessionLocal
from app.main import app
from app.models import Reminder, User


def profile(**changes):
    return {"username": "asha", "email": "asha@example.com", "current_password": "password123", **changes}


def test_change_name_and_email():
    client = register()
    add_bug(client)
    response = send(client, "POST", "/api/profile", profile(username="Asha_R", email="New@Example.com"))
    assert response.json()["user"] == {"username": "asha_r", "email": "new@example.com"}
    assert client.get("/api/bugs").json()["total"] == 1  # still logged in, bugs kept
    fresh = TestClient(app)
    login = {"username": "asha_r", "password": "password123"}
    assert send(fresh, "POST", "/api/login", login).status_code == 200


def test_profile_change_is_protected():
    client = register()
    register("ravi")
    path = "/api/profile"
    assert send(client, "POST", path, profile(current_password="wrong")).status_code == 400
    assert send(client, "POST", path, profile(username="ravi")).status_code == 409
    assert send(client, "POST", path, profile(email="ravi@example.com")).status_code == 409
    assert send(client, "POST", path, profile(email="nope")).status_code == 422
    assert send(TestClient(app), "POST", path, profile()).status_code == 401


def test_new_email_must_be_confirmed_again():
    client = register()
    with SessionLocal() as db:
        user_id = db.query(User).one().id
        db.add(Reminder(user_id=user_id, enabled=True, confirmed=True))
        db.commit()
    send(client, "POST", "/api/profile", profile(username="asha2"))
    with SessionLocal() as db:
        assert db.get(Reminder, user_id).confirmed  # same address
    send(client, "POST", "/api/profile", profile(username="asha2", email="other@example.com"))
    with SessionLocal() as db:
        reminder = db.get(Reminder, user_id)
        assert not reminder.enabled and not reminder.confirmed
