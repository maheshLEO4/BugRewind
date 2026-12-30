from datetime import date, timedelta

import pytest

from app.scheduler import next_review_date, schedule

TODAY = date(2026, 12, 28)


@pytest.mark.parametrize("box,days", [(1, 1), (2, 3), (3, 7), (4, 14), (5, 30)])
def test_intervals(box, days):
    assert next_review_date(box, TODAY) == TODAY + timedelta(days=days)


@pytest.mark.parametrize("box,new_box", [(1, 2), (2, 3), (3, 4), (4, 5), (5, 5)])
def test_remembered_moves_up_to_box_five(box, new_box):
    assert schedule(box, True, TODAY) == (new_box, next_review_date(new_box, TODAY))


@pytest.mark.parametrize("box", [1, 2, 3, 4, 5])
def test_forgot_returns_to_box_one(box):
    assert schedule(box, False, TODAY) == (1, TODAY + timedelta(days=1))


def test_crosses_year_end():
    assert next_review_date(3, TODAY) == date(2027, 1, 4)
