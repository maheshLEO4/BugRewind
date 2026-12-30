"""Leitner system. Pure functions, no database, easy to test."""
from datetime import date, timedelta

from .clock import today as current_date

INTERVALS = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30}  # box -> days until next review
MAX_BOX = 5


def next_review_date(box: int, today: date | None = None) -> date:
    return (today or current_date()) + timedelta(days=INTERVALS[box])


def schedule(box: int, remembered: bool, today: date | None = None) -> tuple[int, date]:
    """Return (new_box, next_review_date) after a review."""
    new_box = min(box + 1, MAX_BOX) if remembered else 1
    return new_box, next_review_date(new_box, today)
