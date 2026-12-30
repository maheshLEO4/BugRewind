"""End-to-end tests. Uses a throwaway SQLite file unless TEST_DATABASE_URL is set."""
import os
import tempfile
from datetime import date, timedelta

url = os.getenv("TEST_DATABASE_URL")
if url:
    # The tests drop every table, so refuse anything that is not clearly a test database.
    if not url.split("?")[0].endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL must name a database ending in _test")
else:
    url = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["DATABASE_URL"] = url
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-123"
os.environ["HTTPS_ONLY"] = "false"
os.environ["APP_TIMEZONE"] = ""  # the tests compare against the machine's own date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import Bug, ReviewHistory, User


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def send(client, method, path, body=None):
    token = client.get("/api/me").json()["csrf"]
    return client.request(method, path, json=body, headers={"X-CSRF-Token": token})


def register(name="asha"):
    client = TestClient(app)
    data = {"username": name, "email": f"{name}@example.com", "password": "password123"}
    assert send(client, "POST", "/api/register", data).status_code == 201
    return client


def add_bug(client, error="KeyError: 'id'", fix="Use dict.get()"):
    body = {"error_text": error, "fix_text": fix, "language": "Python"}
    return send(client, "POST", "/api/bugs", body)


def first_bug():
    with SessionLocal() as db:
        return db.scalar(select(Bug))


def make_due():
    with SessionLocal() as db:
        db.scalar(select(Bug)).next_review_date = date.today()
        db.commit()


def test_api_requires_login():
    client = TestClient(app)
    for path in ("/api/dashboard", "/api/bugs", "/api/review"):
        assert client.get(path).status_code == 401


def test_register_login_logout():
    client = register()
    with SessionLocal() as db:
        assert db.scalar(select(User)).password_hash.startswith("$2b$")
    assert send(client, "POST", "/api/logout").json()["user"] is None
    assert client.get("/api/bugs").status_code == 401
    bad = send(client, "POST", "/api/login", {"username": "asha", "password": "wrong"})
    assert bad.status_code == 401
    good = send(client, "POST", "/api/login", {"username": "ASHA", "password": "password123"})
    assert good.json()["user"] == {"username": "asha", "email": "asha@example.com"}


def test_duplicate_and_invalid_registration():
    register()
    client = TestClient(app)
    dup = {"username": "asha", "email": "x@example.com", "password": "password123"}
    assert send(client, "POST", "/api/register", dup).status_code == 409
    short = {"username": "bo", "email": "nope", "password": "1"}
    response = send(client, "POST", "/api/register", short)
    assert response.status_code == 422 and "Username" in response.json()["detail"]


def test_bug_crud():
    client = register()
    add_bug(client, fix="    indented\r\nline")
    bug = first_bug()
    assert bug.box == 1 and bug.next_review_date == date.today() + timedelta(days=1)
    assert bug.fix_text == "    indented\nline"
    send(client, "PUT", f"/api/bugs/{bug.id}", {"error_text": "new", "fix_text": "newer"})
    assert client.get("/api/bugs").json()["items"][0]["error_text"] == "new"
    assert send(client, "DELETE", f"/api/bugs/{bug.id}").status_code == 204
    assert first_bug() is None


def test_empty_bug_rejected():
    client = register()
    assert add_bug(client, error="   ").status_code == 422
    assert first_bug() is None


def test_review_flow_and_double_submit():
    client = register()
    add_bug(client)
    assert client.get("/api/review").json()["bug"] is None
    make_due()
    assert client.get("/api/review").json()["due_count"] == 1
    bug_id = first_bug().id
    path = f"/api/review/{bug_id}"
    assert send(client, "POST", path, {"result": "remembered"}).status_code == 200
    assert send(client, "POST", path, {"result": "remembered"}).status_code == 409  # already reviewed today
    assert first_bug().box == 2
    make_due()
    send(client, "POST", path, {"result": "forgot"})
    assert first_bug().box == 1
    with SessionLocal() as db:
        history = db.scalars(select(ReviewHistory).order_by(ReviewHistory.id)).all()
        assert [(h.previous_box, h.new_box) for h in history] == [(1, 2), (2, 1)]
    assert client.get("/api/dashboard").json()["recall"] == 50
    send(client, "DELETE", f"/api/bugs/{bug_id}")
    with SessionLocal() as db:
        assert db.scalars(select(ReviewHistory)).all() == []


def test_users_cannot_touch_each_others_bugs():
    owner = register("owner")
    add_bug(owner)
    make_due()
    bug_id = first_bug().id
    other = register("intruder")
    body = {"error_text": "x", "fix_text": "y"}
    assert other.get("/api/bugs").json() == {"items": [], "total": 0}
    assert send(other, "PUT", f"/api/bugs/{bug_id}", body).status_code == 404
    assert send(other, "DELETE", f"/api/bugs/{bug_id}").status_code == 404
    assert send(other, "POST", f"/api/review/{bug_id}", {"result": "forgot"}).status_code == 404
    assert first_bug() is not None


def test_csrf_required():
    client = register()
    response = client.post("/api/bugs", json={"error_text": "a", "fix_text": "b"})
    assert response.status_code == 403
