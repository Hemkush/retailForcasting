"""JWT creation/verification and bcrypt password hashing."""

from datetime import datetime, timedelta, timezone

import bcrypt
from jose import jwt

from core.config import settings

ALGORITHM = "HS256"


def hash_password(plain: str) -> str:
    """Return bcrypt hash. Encodes to UTF-8 and truncates to 72 bytes (bcrypt spec)."""
    return bcrypt.hashpw(plain.encode("utf-8")[:72], bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Return True if plain matches hashed."""
    return bcrypt.checkpw(plain.encode("utf-8")[:72], hashed.encode("utf-8"))


def create_access_token(data: dict) -> str:
    """Create a signed JWT with an expiry of ACCESS_TOKEN_EXPIRE_MINUTES."""
    payload = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload.update({"exp": expire})
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and verify a JWT; raises JWTError on failure."""
    return jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
