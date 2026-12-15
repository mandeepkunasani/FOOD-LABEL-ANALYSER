"""Password hashing (Argon2id), JWT access tokens and rotating refresh tokens."""
import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .config import get_settings
from .models import RefreshToken

_ph = PasswordHasher()
_DUMMY_HASH = _ph.hash("timing-equaliser-password")
REFRESH_COOKIE = "foodde_refresh"


def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(hashed: str | None, pw: str) -> bool:
    try:
        return _ph.verify(hashed or _DUMMY_HASH, pw) and hashed is not None
    except (VerificationError, InvalidHashError):
        return False


def create_access_token(user_id: uuid.UUID) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=s.access_token_minutes), "typ": "access"}
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> uuid.UUID | None:
    try:
        data = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})
        if data.get("typ") != "access":
            return None
        return uuid.UUID(data["sub"])
    except (jwt.PyJWTError, ValueError):
        return None


def _sha(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()


def issue_refresh_token(db: Session, user_id: uuid.UUID, family_id: uuid.UUID | None = None, user_agent: str | None = None) -> str:
    token = secrets.token_urlsafe(48)
    db.add(
        RefreshToken(
            user_id=user_id,
            token_hash=_sha(token),
            family_id=family_id or uuid.uuid4(),
            user_agent=(user_agent or "")[:300],
            expires_at=datetime.now(UTC) + timedelta(days=get_settings().refresh_token_days),
        )
    )
    return token


def rotate_refresh_token(db: Session, token: str, user_agent: str | None) -> tuple[uuid.UUID, str] | None:
    """Single-use refresh tokens. Re-using a rotated token revokes the whole family (theft detection)."""
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == _sha(token)))
    now = datetime.now(UTC)
    if not row:
        return None
    if row.rotated_at or row.revoked_at:
        if row.rotated_at:
            revoke_family(db, row.family_id)
        return None
    if row.expires_at < now:
        return None
    claimed = db.execute(
        update(RefreshToken)
        .where(RefreshToken.id == row.id, RefreshToken.rotated_at.is_(None), RefreshToken.revoked_at.is_(None))
        .values(rotated_at=now)
    )
    if claimed.rowcount == 0:  # concurrent refresh already used it
        revoke_family(db, row.family_id)
        return None
    new = issue_refresh_token(db, row.user_id, row.family_id, user_agent)
    return row.user_id, new


def revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.family_id == family_id).values(revoked_at=datetime.now(UTC)))
    db.commit()


def revoke_token(db: Session, token: str) -> None:
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == _sha(token)))
    if row:
        revoke_family(db, row.family_id)


def revoke_all_for_user(db: Session, user_id: uuid.UUID) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id).values(revoked_at=datetime.now(UTC)))
