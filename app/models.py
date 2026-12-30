"""The three tables: users, bugs, review_history."""
from datetime import date, datetime

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .clock import now
from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(60))


class Bug(Base):
    __tablename__ = "bugs"
    __table_args__ = (Index("ix_bugs_user_due", "user_id", "next_review_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    error_text: Mapped[str] = mapped_column(Text)
    tag: Mapped[str] = mapped_column(String(50), default="")
    language: Mapped[str] = mapped_column(String(50), default="")
    fix_text: Mapped[str] = mapped_column(Text)
    box: Mapped[int] = mapped_column(default=1)
    next_review_date: Mapped[date] = mapped_column(index=True)
    created_at: Mapped[datetime] = mapped_column(default=now)

    history: Mapped[list["ReviewHistory"]] = relationship(cascade="all, delete-orphan")
    star: Mapped["Favourite | None"] = relationship(cascade="all, delete-orphan", lazy="selectin")

    # The first tag stays in bugs.tag and any others go in bug_tags, so old data needs no migration.
    extra_tags: Mapped[list["BugTag"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="BugTag.position"
    )
    detail: Mapped["BugDetail | None"] = relationship(cascade="all, delete-orphan", lazy="selectin")

    @property
    def favourite(self) -> bool:
        return self.star is not None

    @property
    def tags(self) -> list[str]:
        names = [self.tag, *(extra.tag for extra in self.extra_tags)]
        return list(dict.fromkeys(name for name in names if name))

    @property
    def notes(self) -> str:
        return self.detail.notes if self.detail else ""

    @property
    def links(self) -> list[str]:
        return self.detail.links.split() if self.detail else []


class BugTag(Base):
    __tablename__ = "bug_tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    bug_id: Mapped[int] = mapped_column(ForeignKey("bugs.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    tag: Mapped[str] = mapped_column(String(50), index=True)


class BugDetail(Base):
    """Optional notes and links for a bug. Links are stored one per line."""
    __tablename__ = "bug_details"

    bug_id: Mapped[int] = mapped_column(
        ForeignKey("bugs.id", ondelete="CASCADE"), primary_key=True, autoincrement=False
    )
    notes: Mapped[str] = mapped_column(Text)
    links: Mapped[str] = mapped_column(Text)


class Favourite(Base):
    """A starred bug. A separate table, so existing databases need no ALTER TABLE."""
    __tablename__ = "favourites"

    bug_id: Mapped[int] = mapped_column(
        ForeignKey("bugs.id", ondelete="CASCADE"), primary_key=True, autoincrement=False
    )


class ReviewHistory(Base):
    __tablename__ = "review_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    bug_id: Mapped[int] = mapped_column(ForeignKey("bugs.id", ondelete="CASCADE"), index=True)
    reviewed_at: Mapped[datetime] = mapped_column(default=now)
    result: Mapped[str] = mapped_column(String(10))  # "remembered" or "forgot"
    previous_box: Mapped[int]
    new_box: Mapped[int]


class UserSession(Base):
    """One row per login. Deleting the row logs that cookie out."""
    __tablename__ = "user_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(index=True)


class Attempt(Base):
    """Recent login and registration attempts, used for rate limiting."""
    __tablename__ = "attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    ip_key: Mapped[str] = mapped_column(String(64), index=True)
    account_key: Mapped[str] = mapped_column(String(64), index=True)
    at: Mapped[datetime] = mapped_column(default=now, index=True)


class Reminder(Base):
    """A user's daily email setting. Emails are sent only after the address is confirmed."""
    __tablename__ = "reminders"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, autoincrement=False
    )
    enabled: Mapped[bool] = mapped_column(default=False)
    confirmed: Mapped[bool] = mapped_column(default=False)
    last_sent: Mapped[date | None]
