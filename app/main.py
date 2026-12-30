"""Application entry point and dashboard."""
import os
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from .clock import today
from . import auth, bugs, reminders, review
from .database import Base, engine, get_db
from .limits import BodyLimit
from .models import Bug, ReviewHistory, User
from .scheduler import INTERVALS
from .schemas import FRIENDLY
from .security import SESSION_DAYS, current_user
from .streak import streaks

DIST = Path(__file__).parent.parent / "frontend" / "dist"

SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    raise RuntimeError("SECRET_KEY must be at least 32 characters. See .env.example.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)  # creates any missing tables
    yield


app = FastAPI(title="BugRewind", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
HTTPS_ONLY = os.getenv("HTTPS_ONLY", "false").lower() == "true"
app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    same_site="lax",
    https_only=HTTPS_ONLY,
    max_age=SESSION_DAYS * 24 * 3600,
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.mount("/assets", StaticFiles(directory=DIST / "assets", check_dir=False), name="assets")
app.include_router(auth.router)
app.include_router(bugs.router)
app.include_router(review.router)
app.include_router(reminders.router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    elif request.url.path.startswith("/assets/") and response.status_code == 200:
        # Built file names change with their content, so they can be cached for good.
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    if HTTPS_ONLY:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


app.add_middleware(BodyLimit, max_bytes=256 * 1024)  # added last, so it runs first


@app.exception_handler(RequestValidationError)
def invalid_input(request: Request, exc: RequestValidationError):
    messages = [FRIENDLY.get(str(err["loc"][-1]), "Invalid request.") for err in exc.errors()]
    return JSONResponse({"detail": " ".join(dict.fromkeys(messages))}, status_code=422)


@app.get("/api/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    # Two queries only: each one is a round trip to the database.
    current_day = today()
    boxes = db.execute(
        select(Bug.box, func.count(), func.sum(case((Bug.next_review_date <= current_day, 1), else_=0)))
        .where(Bug.user_id == user.id)
        .group_by(Bug.box)
    ).all()
    box_counts = {box: count for box, count, _ in boxes}
    due = sum(int(waiting) for _, _, waiting in boxes)

    day = func.date(ReviewHistory.reviewed_at)
    history = db.execute(
        select(day, ReviewHistory.result, func.count())
        .join(Bug, Bug.id == ReviewHistory.bug_id)
        .where(Bug.user_id == user.id)
        .group_by(day, ReviewHistory.result)
    ).all()
    results, per_day = Counter(), Counter()
    for reviewed, result, count in history:
        results[result] += count
        # MySQL returns dates here and SQLite returns text.
        per_day[date.fromisoformat(str(reviewed)[:10])] += count
    reviews = sum(results.values())
    days = set(per_day)
    current, best = streaks(days, current_day)
    start = current_day - timedelta(days=13)
    return {
        "total": sum(box_counts.values()),
        "due": due,
        "reviews": reviews,
        "recall": round(100 * results.get("remembered", 0) / reviews) if reviews else None,
        "streak": {
            "current": current,
            "best": best,
            "reviewed_today": current_day in days,
            "days": [
                {"date": start + timedelta(days=i), "count": per_day[start + timedelta(days=i)]}
                for i in range(14)
            ],
        },
        "boxes": [
            {"box": box, "days": days, "count": box_counts.get(box, 0)}
            for box, days in INTERVALS.items()
        ],
    }


# Keep this last: every other address is a page inside the React app.
@app.get("/{path:path}")
def frontend(path: str):
    if path == "api" or path.startswith("api/"):
        raise HTTPException(404, "Not found.")
    index = DIST / "index.html"
    if not index.is_file():
        raise HTTPException(503, "Frontend not built. Run: cd frontend && npm install && npm run build")
    return FileResponse(index)
