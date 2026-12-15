"""Pydantic request/response models for the REST API."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .vocab import ALLERGENS, CONDITIONS, DIETS


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _password(v: str) -> str:
    if len(v) < 8 or not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
        raise ValueError("Password must be at least 8 characters and include a letter and a number")
    return v


class RegisterIn(Strict):
    email: EmailStr
    password: str = Field(max_length=128)
    full_name: str = Field(min_length=1, max_length=100)

    _pw = field_validator("password")(_password)

    @field_validator("email")
    @classmethod
    def lower(cls, v: str) -> str:
        return v.lower()


class LoginIn(Strict):
    email: EmailStr
    password: str = Field(max_length=128)


class ChangePasswordIn(Strict):
    current_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)

    _pw = field_validator("new_password")(_password)


class DeleteAccountIn(Strict):
    password: str = Field(max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    full_name: str
    age: int | None
    gender: str | None
    location: str | None
    created_at: datetime


class SessionOut(BaseModel):
    user: UserOut
    access_token: str


class ProfileIn(Strict):
    full_name: str | None = Field(None, min_length=1, max_length=100)
    age: int | None = Field(None, gt=0, lt=150)
    gender: Literal["male", "female", "other", "prefer-not-to-say"] | None = None
    location: str | None = Field(None, max_length=100)


class HealthIn(Strict):
    allergies: list[str] = Field(default_factory=list, max_length=len(ALLERGENS))
    diet: str = "none"
    conditions: list[str] = Field(default_factory=list, max_length=len(CONDITIONS))
    avoid_ingredients: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("allergies")
    @classmethod
    def v_allergies(cls, v: list[str]) -> list[str]:
        bad = [a for a in v if a not in ALLERGENS]
        if bad:
            raise ValueError(f"Unknown allergens: {', '.join(bad)}")
        return sorted(set(v))

    @field_validator("conditions")
    @classmethod
    def v_conditions(cls, v: list[str]) -> list[str]:
        bad = [c for c in v if c not in CONDITIONS]
        if bad:
            raise ValueError(f"Unknown conditions: {', '.join(bad)}")
        return sorted(set(v))

    @field_validator("diet")
    @classmethod
    def v_diet(cls, v: str) -> str:
        if v not in DIETS:
            raise ValueError("Unknown diet")
        return v

    @field_validator("avoid_ingredients")
    @classmethod
    def v_avoid(cls, v: list[str]) -> list[str]:
        cleaned = [w.strip().lower()[:60] for w in v if w.strip()]
        return sorted(set(cleaned))


class HealthOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    allergies: list[str]
    diet: str
    conditions: list[str]
    avoid_ingredients: list[str]


class ScanPatch(Strict):
    product_name: str | None = Field(None, max_length=160)
    saved: bool | None = None


class ScanSummary(BaseModel):
    id: uuid.UUID
    product_name: str | None
    brand: str | None
    source: str
    score: int
    band: str
    nova_group: int | None
    saved: bool
    has_image: bool
    alert_count: int
    created_at: datetime


class ScanList(BaseModel):
    items: list[ScanSummary]
    total: int


class ChatIn(Strict):
    message: str = Field(min_length=1, max_length=1000)


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    role: str
    content: str
    created_at: datetime
