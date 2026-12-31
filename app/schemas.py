"""Pydantic validation for request bodies, and the shapes sent back."""
import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

BugId = Annotated[int, Field(ge=1, le=2_147_483_647)]  # the MySQL INT range


def fits_bcrypt(value: str) -> str:
    if len(value.encode()) > 72:  # bcrypt ignores anything past 72 bytes
        raise ValueError("Password is too long (72 bytes maximum).")
    return value


class RegisterForm(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,32}$")
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8)

    @field_validator("username", "email")
    @classmethod
    def lowercase(cls, value: str) -> str:
        return value.lower()

    _password = field_validator("password")(fits_bcrypt)


class ProfileForm(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,32}$")
    email: EmailStr = Field(max_length=254)
    current_password: str = Field(max_length=200)

    @field_validator("username", "email")
    @classmethod
    def lowercase(cls, value: str) -> str:
        return value.lower()


class LoginForm(BaseModel):
    username: str = Field(max_length=254)  # a username or an email
    password: str = Field(max_length=200)


class PasswordForm(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(min_length=8)

    _new_password = field_validator("new_password")(fits_bcrypt)


class ForgotForm(BaseModel):
    email: EmailStr = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def lowercase(cls, value: str) -> str:
        return value.lower()


class ResetForm(BaseModel):
    token: str = Field(max_length=500)
    new_password: str = Field(min_length=8)

    _new_password = field_validator("new_password")(fits_bcrypt)


class BugForm(BaseModel):
    error_text: str = Field(min_length=1, max_length=10_000)
    fix_text: str = Field(min_length=1, max_length=10_000)
    language: str = Field(default="", max_length=50)
    tags: list[str] = Field(default_factory=list, max_length=8)
    notes: str = Field(default="", max_length=5_000)
    links: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("tags")
    @classmethod
    def tidy_tags(cls, values: list[str]) -> list[str]:
        unique = {}
        for value in (v.strip() for v in values):
            if len(value) > 50:
                raise ValueError("Tag is too long.")
            if value:
                unique.setdefault(value.lower(), value)
        return list(unique.values())

    @field_validator("links")
    @classmethod
    def web_links_only(cls, values: list[str]) -> list[str]:
        links = [v.strip() for v in values if v.strip()]
        for link in links:
            # Only web addresses, so a saved link can never run a script.
            if len(link) > 500 or not re.fullmatch(r"https?://[^\s]+", link, re.IGNORECASE):
                raise ValueError("Not a web link.")
        return list(dict.fromkeys(links))

    @field_validator("*", mode="before")
    @classmethod
    def clean(cls, value):
        if not isinstance(value, str):
            return value  # let the type check reject it
        # Trim blank edges but keep the indentation of code.
        return value.replace("\r\n", "\n").rstrip().lstrip("\n")


class ReviewForm(BaseModel):
    result: Literal["remembered", "forgot"]


class BugOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    error_text: str
    fix_text: str
    language: str
    tags: list[str]
    notes: str
    links: list[str]
    box: int
    next_review_date: date
    favourite: bool


class FavouriteForm(BaseModel):
    favourite: bool


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reviewed_at: datetime
    result: str
    previous_box: int
    new_box: int


class BugPage(BaseModel):
    items: list[BugOut]
    total: int


FRIENDLY = {
    "current_password": "Enter your current password.",
    "new_password": "New password must be 8 to 72 characters.",
    "username": "Username must be 3-32 letters, numbers or underscores.",
    "email": "Enter a valid email address.",
    "password": "Password must be 8 to 72 characters.",
    "error_text": "Error is required (10,000 characters maximum).",
    "fix_text": "Fix is required (10,000 characters maximum).",
    "tags": "Use up to 8 tags of 50 characters each.",
    "notes": "Notes can be at most 5,000 characters.",
    "links": "Add up to 5 links, each starting with http:// or https://.",
    "language": "Language can be at most 50 characters.",
}
