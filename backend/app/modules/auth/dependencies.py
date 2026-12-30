from collections.abc import Callable
from datetime import datetime, timezone
from uuid import UUID

import jwt
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.modules.auth.models import AccountStatus, User, UserSession


def _extract_access_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    return request.cookies.get(settings.cookie_access_name)


def _resolve_user_from_token(token: str, db: Session) -> tuple[User, UserSession]:
    try:
        payload = decode_access_token(token)
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise AppError("Invalid or expired access token.", status_code=401, code="invalid_token")

    now = datetime.now(timezone.utc)
    user_session = db.scalar(select(UserSession).where(UserSession.id == session_id))
    if (
        not user_session
        or user_session.user_id != user_id
        or user_session.revoked_at is not None
        or _ensure_aware(user_session.expires_at) <= now
    ):
        raise AppError("Session is invalid or has expired.", status_code=401, code="session_expired")

    user = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == user_id)
    )
    if not user:
        raise AppError("User account not found.", status_code=401, code="invalid_token")

    if user.status in (AccountStatus.SUSPENDED.value, AccountStatus.DEACTIVATED.value):
        raise AppError(
            f"Account is {user.status}.",
            status_code=403,
            code="account_inactive",
        )

    return user, user_session


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def get_current_auth(
    request: Request,
    db: Session = Depends(get_db),
) -> tuple[User, UserSession]:
    token = _extract_access_token(request)
    if not token:
        raise AppError("Authentication required.", status_code=401, code="auth_required")
    return _resolve_user_from_token(token, db)


def get_current_user(
    auth: tuple[User, UserSession] = Depends(get_current_auth),
) -> User:
    return auth[0]


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User | None:
    token = _extract_access_token(request)
    if not token:
        return None
    try:
        user, _ = _resolve_user_from_token(token, db)
        return user
    except AppError:
        return None


def require_verified_email(user: User = Depends(get_current_user)) -> User:
    if not user.is_email_verified:
        raise AppError(
            "Please verify your email address to perform this action.",
            status_code=403,
            code="email_not_verified",
        )
    return user


def require_roles(*roles: str) -> Callable[..., User]:
    allowed = set(roles)

    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise AppError(
                "You do not have permission to perform this action.",
                status_code=403,
                code="forbidden",
            )
        return user

    return dependency
