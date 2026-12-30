"""Bug journal: add, view, edit, delete."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import Bug, BugDetail, BugTag, Favourite, ReviewHistory, User
from .scheduler import next_review_date
from .schemas import BugForm, BugId, BugOut, BugPage, FavouriteForm, HistoryOut
from .security import current_user, verify_csrf

router = APIRouter(prefix="/api/bugs")


def own_bug(bug_id: BugId, user: User, db: Session) -> Bug:
    bug = db.get(Bug, bug_id)
    if bug is None or bug.user_id != user.id:
        raise HTTPException(404, "Bug not found.")
    return bug


SORTS = {
    "newest": (Bug.created_at.desc(), Bug.id.desc()),
    "oldest": (Bug.created_at, Bug.id),
    "due": (Bug.next_review_date, Bug.id),
    "box": (Bug.box, Bug.next_review_date, Bug.id),
}


def apply(bug: Bug, data: BugForm):
    for name in ("error_text", "fix_text", "language"):
        setattr(bug, name, getattr(data, name))
    bug.tag = data.tags[0] if data.tags else ""
    bug.extra_tags = [BugTag(position=i, tag=tag) for i, tag in enumerate(data.tags[1:])]
    notes, links = data.notes, "\n".join(data.links)
    if not (notes or links):
        bug.detail = None
    elif bug.detail:
        bug.detail.notes, bug.detail.links = notes, links
    else:
        bug.detail = BugDetail(notes=notes, links=links)


def save(db: Session):
    try:
        db.commit()
    except IntegrityError:  # the same bug was saved from two places at once
        db.rollback()
        raise HTTPException(409, "This bug changed elsewhere. Reload and try again.")


@router.get("", response_model=BugPage)
def list_bugs(
    offset: int = Query(0, ge=0, le=1_000_000),
    limit: int = Query(20, ge=1, le=100),
    q: str = Query("", max_length=100),
    language: str = Query("", max_length=50),
    tag: str = Query("", max_length=50),
    favourite: bool = False,
    sort: Literal["newest", "oldest", "due", "box"] = "newest",
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    filters = [Bug.user_id == user.id]
    if q.strip():
        # icontains ignores case on every database; autoescape treats % and _ as plain text.
        def matches(column):
            return column.icontains(q.strip(), autoescape=True)

        filters.append(or_(
            *(matches(column) for column in (Bug.error_text, Bug.fix_text, Bug.tag, Bug.language)),
            Bug.extra_tags.any(matches(BugTag.tag)),
            Bug.detail.has(matches(BugDetail.notes)),
        ))
    if language:
        filters.append(Bug.language == language)
    if tag:
        filters.append(or_(Bug.tag == tag, Bug.extra_tags.any(BugTag.tag == tag)))
    if favourite:
        filters.append(Bug.star.has())
    items = db.scalars(
        select(Bug).where(*filters).order_by(*SORTS[sort])
        .offset(offset).limit(limit)
    ).all()
    return {"items": items, "total": db.scalar(select(func.count()).select_from(Bug).where(*filters))}


@router.get("/filters")
def filter_options(user: User = Depends(current_user), db: Session = Depends(get_db)):
    def used(column):
        query = select(column).where(Bug.user_id == user.id, column != "").distinct()
        return sorted(db.scalars(query).all(), key=str.lower)

    total = db.scalar(select(func.count()).select_from(Bug).where(Bug.user_id == user.id))
    extra = db.scalars(
        select(BugTag.tag).join(Bug, Bug.id == BugTag.bug_id).where(Bug.user_id == user.id).distinct()
    ).all()
    tags = sorted({*used(Bug.tag), *extra}, key=str.lower)
    return {"languages": used(Bug.language), "tags": tags, "total": total}


@router.get("/{bug_id}/history", response_model=list[HistoryOut])
def history(bug_id: BugId, user: User = Depends(current_user), db: Session = Depends(get_db)):
    own_bug(bug_id, user, db)
    return db.scalars(
        select(ReviewHistory).where(ReviewHistory.bug_id == bug_id)
        .order_by(ReviewHistory.reviewed_at.desc(), ReviewHistory.id.desc()).limit(50)
    ).all()


@router.put("/{bug_id}/favourite", response_model=BugOut, dependencies=[Depends(verify_csrf)])
def set_favourite(
    bug_id: BugId,
    data: FavouriteForm,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    bug = own_bug(bug_id, user, db)
    if data.favourite and bug.star is None:
        bug.star = Favourite()
    elif not data.favourite:
        bug.star = None
    try:
        db.commit()
    except IntegrityError:  # two clicks at once; the other one already saved it
        db.rollback()
        bug = own_bug(bug_id, user, db)
    return bug


@router.post("", status_code=201, response_model=BugOut, dependencies=[Depends(verify_csrf)])
def add_bug(data: BugForm, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bug = Bug(user_id=user.id, box=1, next_review_date=next_review_date(1))
    apply(bug, data)
    db.add(bug)
    save(db)
    return bug


@router.put("/{bug_id}", response_model=BugOut, dependencies=[Depends(verify_csrf)])
def edit_bug(
    bug_id: BugId,
    data: BugForm,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    bug = own_bug(bug_id, user, db)
    apply(bug, data)
    save(db)
    return bug


@router.delete("/{bug_id}", status_code=204, dependencies=[Depends(verify_csrf)])
def delete_bug(bug_id: BugId, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own_bug(bug_id, user, db))
    db.commit()
