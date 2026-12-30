

import os
import time
import logging

import certifi
from dotenv import load_dotenv
from sqlalchemy import create_engine, event, exc
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is not set. Configure it in your environment variables."
    )

# Safe database diagnostics (never print credentials).
try:
    db_url = make_url(DATABASE_URL)

    logger.info("Database host: %s", db_url.host)
    logger.info("Database name: %s", db_url.database)
    logger.info("Database driver: %s", db_url.drivername)

except Exception:
    logger.exception("Could not parse DATABASE_URL")
    raise

# SSL configuration
connect_args = {}

DB_SSL = os.getenv("DB_SSL", "false").lower() == "true"

if DB_SSL:
    connect_args = {
        "ssl_ca": certifi.where(),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }

# Database engine
engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_recycle=300,
    pool_pre_ping=True,
)

PING_AFTER_IDLE_SECONDS = 60


@event.listens_for(engine, "checkin")
def remember_idle_since(connection, record):
    record.info["idle_since"] = time.monotonic()


@event.listens_for(engine, "checkout")
def ping_if_idle(connection, record, proxy):
    idle_since = record.info.get("idle_since")

    if idle_since is None:
        return

    if time.monotonic() - idle_since < PING_AFTER_IDLE_SECONDS:
        return

    try:
        engine.dialect.do_ping(connection)
    except Exception as error:
        raise exc.DisconnectionError() from error


# Database sessions
SessionLocal = sessionmaker(
    bind=engine,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db