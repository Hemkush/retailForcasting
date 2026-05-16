"""Auth routes: login, register, and JWT token issuance."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.limiter import limiter
from core.auth import create_access_token, hash_password, verify_password
from core.database import get_db
from core.exceptions import CredentialsException
from schemas.user import LoginRequest, Token, UserCreate, UserRead

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=Token)
@limiter.limit("10/minute")
async def login(
    request: Request,
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> Token:
    """Authenticate with email + password and return a signed JWT.

    Rate-limited to 10 attempts per minute per IP to mitigate brute-force attacks.
    """
    result = await db.execute(
        text("""
            SELECT id, hashed_password, role, is_active
            FROM users
            WHERE email = :email
        """),
        {"email": body.email},
    )
    row = result.fetchone()
    if row is None or not row[3] or not verify_password(body.password, row[1]):
        raise CredentialsException()
    token = create_access_token({"sub": str(row[0]), "role": row[2]})
    return Token(access_token=token)


@router.post("/register", response_model=UserRead, status_code=201)
@limiter.limit("5/minute")
async def register(
    request: Request,
    body: UserCreate,
    db: AsyncSession = Depends(get_db),
) -> UserRead:
    """Create a new user account. Disable or guard with an admin secret in production."""
    if body.role not in ("PLANNER", "ANALYST"):
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="role must be PLANNER or ANALYST")

    hashed = hash_password(body.password)
    result = await db.execute(
        text("""
            INSERT INTO users (email, hashed_password, role)
            VALUES (:email, :pw, :role)
            RETURNING id, email, role, is_active
        """),
        {"email": body.email, "pw": hashed, "role": body.role},
    )
    row = result.fetchone()
    await db.commit()
    return UserRead(id=str(row[0]), email=row[1], role=row[2], is_active=row[3])
