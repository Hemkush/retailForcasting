"""Shared FastAPI dependencies: DB session, current user, role guards."""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import decode_access_token
from core.database import get_db
from core.exceptions import CredentialsException, PermissionDeniedException

_bearer = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Decode JWT, verify the user exists and is active in the DB, return payload.

    Always reads the role from the DB rather than trusting the token, so that
    role changes take effect on the next request without requiring a new token.
    """
    try:
        payload = decode_access_token(credentials.credentials)
        user_id: str = payload.get("sub", "")
        if not user_id:
            raise CredentialsException()
        result = await db.execute(
            text("SELECT role, is_active FROM users WHERE id = CAST(:uid AS uuid)"),
            {"uid": user_id},
        )
        row = result.fetchone()
        if row is None or not row[1]:
            raise CredentialsException()
        payload["role"] = row[0]
        return payload
    except JWTError:
        raise CredentialsException()


async def get_ws_user(token: str) -> dict:
    """Decode JWT for WebSocket connections (token passed as query param).

    Does not hit the DB — used during initial WS handshake where we have no session.
    """
    try:
        payload = decode_access_token(token)
        if not payload.get("sub"):
            raise CredentialsException()
        return payload
    except JWTError:
        raise CredentialsException()


async def require_planner(
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Guard that allows only PLANNER role; raises 403 otherwise."""
    if current_user.get("role") != "PLANNER":
        raise PermissionDeniedException()
    return current_user
