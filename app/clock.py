"""The app's clock. A hosted server usually runs on UTC, which would start each day at the wrong time."""
import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()


def now() -> datetime:
    """Local time in APP_TIMEZONE, without zone info, as stored in the database."""
    name = os.getenv("APP_TIMEZONE", "Asia/Kolkata")
    return datetime.now(ZoneInfo(name)).replace(tzinfo=None) if name else datetime.now()


def today() -> date:
    return now().date()
