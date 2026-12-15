"""SQLAlchemy ORM models. Schema changes go through Alembic migrations (see alembic/)."""
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    age: Mapped[int | None] = mapped_column(Integer)
    gender: Mapped[str | None] = mapped_column(String(20))
    location: Mapped[str | None] = mapped_column(String(100))

    health: Mapped["HealthProfile | None"] = relationship(back_populates="user", cascade="all, delete-orphan", uselist=False)
    scans: Mapped[list["Scan"]] = relationship(back_populates="user", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("age IS NULL OR (age > 0 AND age < 150)", name="ck_users_age"),
        CheckConstraint(
            "gender IS NULL OR gender IN ('male','female','other','prefer-not-to-say')", name="ck_users_gender"
        ),
    )


class HealthProfile(Base):
    """Dietary needs used to personalise every analysis (allergies, diet, medical conditions)."""

    __tablename__ = "health_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    allergies: Mapped[list[str]] = mapped_column(ARRAY(String(40)), nullable=False, server_default="{}")
    diet: Mapped[str] = mapped_column(String(20), nullable=False, server_default="none")
    conditions: Mapped[list[str]] = mapped_column(ARRAY(String(40)), nullable=False, server_default="{}")
    avoid_ingredients: Mapped[list[str]] = mapped_column(ARRAY(String(60)), nullable=False, server_default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped[User] = relationship(back_populates="health")


class RefreshToken(Base):
    """Server-side record of each refresh token (only its SHA-256 hash is stored)."""

    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    family_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(String(300))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Scan(TimestampMixin, Base):
    __tablename__ = "scans"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    source: Mapped[str] = mapped_column(String(10), nullable=False)
    product_name: Mapped[str | None] = mapped_column(String(160))
    brand: Mapped[str | None] = mapped_column(String(120))
    raw_text: Mapped[str | None] = mapped_column(Text)
    ingredients: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    # What Gemini extracted from the label (nutrition facts, allergen statements…)
    extraction: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # Gemini's per-ingredient assessment, summary, recommendations…
    analysis: Mapped[dict] = mapped_column(JSONB, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    band: Mapped[str] = mapped_column(String(20), nullable=False)
    nova_group: Mapped[int | None] = mapped_column(Integer)
    ai_model: Mapped[str] = mapped_column(String(60), nullable=False)
    saved: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    user: Mapped[User] = relationship(back_populates="scans")
    image: Mapped["ScanImage | None"] = relationship(cascade="all, delete-orphan", uselist=False, lazy="noload")
    messages: Mapped[list["ChatMessage"]] = relationship(cascade="all, delete-orphan", order_by="ChatMessage.created_at")

    __table_args__ = (
        CheckConstraint("source IN ('image','text')", name="ck_scans_source"),
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_scans_score"),
        Index("ix_scans_user_created", "user_id", "created_at"),
        Index("ix_scans_user_saved", "user_id", "saved"),
    )


class ScanImage(Base):
    """Compressed copy of the uploaded label photo (≈100 KB), kept out of the scans table."""

    __tablename__ = "scan_images"

    scan_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("scans.id", ondelete="CASCADE"), primary_key=True)
    mime_type: Mapped[str] = mapped_column(String(30), nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    scan_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("role IN ('user','assistant')", name="ck_chat_role"),
        Index("ix_chat_scan_created", "scan_id", "created_at"),
    )
