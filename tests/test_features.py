from datetime import date, datetime, timedelta

from sqlalchemy import select

from tests.test_app import add_bug, first_bug, fresh_db, make_due, register, send  # noqa: F401
from app.database import SessionLocal
from app.models import Bug, BugDetail, BugTag, Favourite, ReviewHistory
from app.streak import streaks

TODAY = date(2027, 1, 2)


def test_streak_counting():
    days = lambda *ago: {TODAY - timedelta(days=n) for n in ago}
    assert streaks(set(), TODAY) == (0, 0)
    assert streaks(days(0, 1, 2), TODAY) == (3, 3)
    assert streaks(days(1, 2), TODAY) == (2, 2)  # not reviewed yet today
    assert streaks(days(2, 3, 4), TODAY) == (0, 3)  # broken


def test_search_and_filters():
    client = register()
    add_bug(client, error="KeyError: 'Name'", fix="use get")
    send(client, "POST", "/api/bugs", {"error_text": "100% CPU", "fix_text": "loop", "language": "Go", "tags": ["perf"]})
    find = lambda query: [b["error_text"] for b in client.get(f"/api/bugs?{query}").json()["items"]]
    assert find("q=keyerror") == ["KeyError: 'Name'"]
    assert find("q=%25") == ["100% CPU"]  # a percent sign is not a wildcard
    assert find("q=_") == []
    assert find("language=Go") == ["100% CPU"]
    assert find("tag=perf&q=loop") == ["100% CPU"]
    options = client.get("/api/bugs/filters").json()
    assert options == {"languages": ["Go", "Python"], "tags": ["perf"], "total": 2}


def test_favourites():
    client = register()
    add_bug(client)
    path = f"/api/bugs/{first_bug().id}/favourite"
    for _ in range(2):
        assert send(client, "PUT", path, {"favourite": True}).json()["favourite"] is True
    assert client.get("/api/bugs?favourite=true").json()["total"] == 1
    assert send(client, "PUT", path, {"favourite": False}).json()["favourite"] is False
    send(client, "PUT", path, {"favourite": True})
    send(client, "DELETE", f"/api/bugs/{first_bug().id}")
    with SessionLocal() as db:
        assert db.scalars(select(Favourite)).all() == []


def test_review_now_counts_once_a_day_and_shows_history():
    client = register()
    add_bug(client)
    bug_id = first_bug().id
    assert client.get(f"/api/review/{bug_id}").json()["can_record"] is True
    path = f"/api/review/{bug_id}"
    assert send(client, "POST", path, {"result": "remembered"}).json()["box"] == 2
    assert send(client, "POST", path, {"result": "remembered"}).status_code == 409
    assert client.get(path).json()["can_record"] is False
    history = client.get(f"/api/bugs/{bug_id}/history").json()
    assert [(h["previous_box"], h["new_box"]) for h in history] == [(1, 2)]
    streak = client.get("/api/dashboard").json()["streak"]
    assert streak["current"] == 1 and streak["reviewed_today"] and streak["days"][-1]["count"] == 1
    make_due()  # a due bug can be reviewed even if already reviewed today
    assert send(client, "POST", path, {"result": "forgot"}).json()["box"] == 1


def test_others_cannot_use_new_routes():
    owner = register("owner")
    add_bug(owner)
    bug_id = first_bug().id
    other = register("intruder")
    assert other.get(f"/api/bugs/{bug_id}/history").status_code == 404
    assert other.get(f"/api/review/{bug_id}").status_code == 404
    assert send(other, "PUT", f"/api/bugs/{bug_id}/favourite", {"favourite": True}).status_code == 404
    assert other.get("/api/bugs/filters").json() == {"languages": [], "tags": [], "total": 0}


def bug_body(**extra):
    return {"error_text": "Boom", "fix_text": "Fix", **extra}


def test_multiple_tags():
    client = register()
    body = bug_body(tags=["react", " Hooks ", "REACT", "", "state"])
    bug = send(client, "POST", "/api/bugs", body).json()
    assert bug["tags"] == ["react", "Hooks", "state"]
    for query in ("tag=react", "tag=state", "q=hook"):
        assert client.get(f"/api/bugs?{query}").json()["total"] == 1
    assert client.get("/api/bugs/filters").json()["tags"] == ["Hooks", "react", "state"]
    path = f"/api/bugs/{bug['id']}"
    assert send(client, "PUT", path, bug_body(tags=["state", "new"])).json()["tags"] == ["state", "new"]
    assert client.get("/api/bugs?tag=Hooks").json()["total"] == 0
    assert send(client, "PUT", path, bug_body(tags=[])).json()["tags"] == []
    for bad in ([str(n) for n in range(9)], ["x" * 51]):
        assert send(client, "PUT", path, bug_body(tags=bad)).status_code == 422


def test_tag_saved_by_the_old_version_still_shows():
    client = register()
    add_bug(client)
    with SessionLocal() as db:
        db.scalar(select(Bug)).tag = "legacy"
        db.commit()
    assert client.get("/api/bugs?tag=legacy").json()["items"][0]["tags"] == ["legacy"]


def test_notes_and_links():
    client = register()
    body = bug_body(notes="Happens on Windows only", links=["https://example.com/a", " "])
    bug = send(client, "POST", "/api/bugs", body).json()
    assert bug["links"] == ["https://example.com/a"]
    assert client.get("/api/bugs?q=windows").json()["total"] == 1
    path = f"/api/bugs/{bug['id']}"
    changed = send(client, "PUT", path, bug_body(notes="", links=["http://example.com/b"])).json()
    assert changed["notes"] == "" and changed["links"] == ["http://example.com/b"]
    for link in ("javascript:alert(1)", "data:text/html,x", "example.com", "https://a b"):
        assert send(client, "PUT", path, bug_body(links=[link])).status_code == 422
    send(client, "DELETE", path)
    with SessionLocal() as db:
        assert db.scalars(select(BugDetail)).all() == [] and db.scalars(select(BugTag)).all() == []


def test_sorting():
    client = register()
    for name in ("first", "second", "third"):
        add_bug(client, error=name)
    with SessionLocal() as db:
        for bug, box, ahead in zip(db.scalars(select(Bug).order_by(Bug.id)), (3, 1, 2), (1, 3, 2)):
            bug.box, bug.next_review_date = box, date.today() + timedelta(days=ahead)
        db.commit()
    order = lambda sort: [b["error_text"] for b in client.get(f"/api/bugs?sort={sort}").json()["items"]]
    assert order("newest") == ["third", "second", "first"]
    assert order("oldest") == ["first", "second", "third"]
    assert order("due") == ["first", "third", "second"]
    assert order("box") == ["second", "third", "first"]
    assert client.get("/api/bugs?sort=nonsense").status_code == 422
