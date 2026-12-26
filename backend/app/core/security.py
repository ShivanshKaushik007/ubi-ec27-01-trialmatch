"""JWT authentication (OAuth2 password flow) and role-based access control (RBAC).

How authentication & authorization work here:
- Authentication (401): "Who are you?" — validates the Bearer JWT signature & expiry.
- Authorization  (403): "Are you allowed?" — checks `user.role` on the server (e.g. 'approver').
  Hiding a button in React is only UX; real security ALWAYS happens here on the server.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.models.entities import User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Matches POST /auth/login so Swagger UI's "Authorize" button works automatically
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def hash_password(plain_password: str) -> str:
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(user: User) -> str:
    """Issue a signed JWT containing the user's email (sub), role, and expiry (exp)."""
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": user.email,
        "role": user.role,
        "user_id": user.id,
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Decode Bearer JWT and load the active User from DB (raises 401 if invalid/missing)."""
    settings = get_settings()
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        email: str | None = payload.get("sub")
        if not email:
            raise credentials_error
    except JWTError as exc:
        raise credentials_error from exc

    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None or not user.is_active:
        raise credentials_error
    return user


def require_role(*allowed_roles: str) -> Callable[..., User]:
    """Dependency factory that enforces RBAC server-side (raises HTTP 403 for wrong role)."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Action requires role {list(allowed_roles)}, "
                    f"but current user has role '{current_user.role}'."
                ),
            )
        return current_user

    return _checker
