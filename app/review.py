"""Show due bugs one at a time and record the answer."""
from datetime import date, datetime, time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .clock import today
from .bugs import own_bug
from .database import get_db
from .models import Bug, ReviewHistory, User
from .scheduler import schedule
from .schemas import BugId, BugOut, ReviewForm
from .security import current_user, verify_csrf

router = APIRouter(prefix="/api/review")


def due_filter(user: User):
    return (Bug.user_id == user.id, Bug.next_review_date <= today())


@router.get("")
def next_due(user: User = Depends(current_user), db: Session = Depends(get_db)):
    due_count = db.scalar(select(func.count()).select_from(Bug).where(*due_filter(user)))
    bug = db.scalar(
        select(Bug).where(*due_filter(user)).order_by(Bug.next_review_date, Bug.id).limit(1)
    )
    upcoming = db.scalar(select(func.min(Bug.next_review_date)).where(Bug.user_id == user.id))
    return {
        "bug": BugOut.model_validate(bug) if bug else None,
        "due_count": due_count,
        "upcoming": upcoming,
    }


def reviewed_today(db: Session, bug_id: int, lock: bool = False) -> bool:
    query = select(ReviewHistory.id).where(
        ReviewHistory.bug_id == bug_id,
        ReviewHistory.reviewed_at >= datetime.combine(today(), time.min),
    ).limit(1)
    if lock:  # read the latest committed rows, not this transaction's earlier snapshot
        query = query.with_for_update()
    return db.scalar(query) is not None


@router.get("/{bug_id}")
def one_bug(bug_id: BugId, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Review now: any bug, due or not."""
    bug = own_bug(bug_id, user, db)
    due = bug.next_review_date <= today()
    return {"bug": BugOut.model_validate(bug), "can_record": due or not reviewed_today(db, bug.id)}


@router.post("/{bug_id}", response_model=BugOut, dependencies=[Depends(verify_csrf)])
def submit_review(
    bug_id: BugId,
    data: ReviewForm,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    # Lock the row so a double click cannot move the bug two boxes.
    bug = db.scalar(select(Bug).where(Bug.id == bug_id, Bug.user_id == user.id).with_for_update())
    if bug is None:
        raise HTTPException(404, "Bug not found.")
    # A due bug can always be reviewed. An early review counts once a day.
    if bug.next_review_date > today() and reviewed_today(db, bug.id, lock=True):
        raise HTTPException(409, "That bug was already reviewed today.")

    previous = bug.box
    bug.box, bug.next_review_date = schedule(previous, data.result == "remembered")
    db.add(ReviewHistory(bug_id=bug.id, result=data.result, previous_box=previous, new_box=bug.box))
    db.commit()
    return bug
