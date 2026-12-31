"""Database engine and session setup."""
import os
import time

import certifi
from dotenv import load_dotenv
from sqlalchemy import create_engine, event, exc
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and edit it.")

# Hosted databases such as TiDB Cloud require an encrypted, verified connection.
connect_args = {}
if os.getenv("DB_SSL", "false").lower() == "true":
    connect_args = {"ssl_ca": certifi.where(), "ssl_verify_cert": True, "ssl_verify_identity": True}

engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_recycle=300)
PING_AFTER_IDLE_SECONDS = 60


# Testing a connection costs a round trip, so only test one that has been idle for a while.
@event.listens_for(engine, "checkin")
def remember_idle_since(connection, record):
    record.info["idle_since"] = time.monotonic()


@event.listens_for(engine, "checkout")
def ping_if_idle(connection, record, proxy):
    idle_since = record.info.get("idle_since")
    if idle_since is None or time.monotonic() - idle_since < PING_AFTER_IDLE_SECONDS:
        return
    try:
        engine.dialect.do_ping(connection)
    except Exception as error:
        raise exc.DisconnectionError() from error  # the pool opens a new connection
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
