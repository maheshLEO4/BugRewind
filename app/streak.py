"""Review streak: how many days in a row had at least one review."""
from datetime import date, timedelta


def streaks(days: set[date], today: date) -> tuple[int, int]:
    """Return (current, best). Today not being reviewed yet does not break the streak."""
    current = 0
    day = today if today in days else today - timedelta(days=1)
    while day in days:
        current += 1
        day -= timedelta(days=1)

    best = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        best = max(best, run)
        previous = day
    return current, best
