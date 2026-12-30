from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.core.security import clear_auth_cookies, set_auth_cookies
from app.modules.auth.dependencies import get_current_auth, get_current_user
from app.modules.auth.models import User, UserSession
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    EmailRequest,
    LoginRequest,
    MessageResponse,
    PasswordResetConfirmRequest,
    RegisterRequest,
    SessionResponse,
    TokenVerifyRequest,
    UserSummaryResponse,
)
from app.modules.auth.service import (
    authenticate_user,
    change_password,
    confirm_email_verification,
    confirm_password_reset,
    register_user,
    request_email_verification,
    request_password_reset,
    revoke_all_user_sessions,
    revoke_session,
    rotate_refresh_session,
    serialize_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post(
    "/register",
    response_model=UserSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("auth_register", limit=10, window_seconds=300))],
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserSummaryResponse:
    user = register_user(db, data=payload, ip_address=_client_ip(request))
    return serialize_user(user)


@router.post(
    "/login",
    response_model=UserSummaryResponse,
    dependencies=[Depends(rate_limit("auth_login", limit=15, window_seconds=60))],
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> UserSummaryResponse:
    user, _, access_token, refresh_token = authenticate_user(
        db,
        identifier=payload.identifier,
        password=payload.password,
        user_agent=request.headers.get("User-Agent"),
        ip_address=_client_ip(request),
    )
    set_auth_cookies(response, access_token=access_token, refresh_token=refresh_token)
    return serialize_user(user)


@router.post(
    "/refresh",
    response_model=UserSummaryResponse,
    dependencies=[Depends(rate_limit("auth_refresh", limit=30, window_seconds=60))],
)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> UserSummaryResponse:
    raw_refresh = request.cookies.get(settings.cookie_refresh_name)
    if not raw_refresh:
        raise AppError("Refresh token missing.", status_code=401, code="refresh_token_missing")

    try:
        user, _, access_token, new_refresh = rotate_refresh_session(
            db,
            raw_refresh_token=raw_refresh,
            user_agent=request.headers.get("User-Agent"),
            ip_address=_client_ip(request),
        )
    except AppError:
        clear_auth_cookies(response)
        raise

    set_auth_cookies(response, access_token=access_token, refresh_token=new_refresh)
    return serialize_user(user)


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    auth: tuple[User, UserSession] = Depends(get_current_auth),
) -> MessageResponse:
    _, current_session = auth
    revoke_session(db, session=current_session, ip_address=_client_ip(request))
    clear_auth_cookies(response)
    return MessageResponse(message="Signed out successfully.")


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MessageResponse:
    count = revoke_all_user_sessions(db, user_id=user.id, ip_address=_client_ip(request))
    clear_auth_cookies(response)
    return MessageResponse(message=f"Signed out from {count} active session(s).")


@router.post(
    "/verify-email",
    response_model=UserSummaryResponse,
    dependencies=[Depends(rate_limit("auth_verify_email", limit=20, window_seconds=300))],
)
def verify_email(
    payload: TokenVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserSummaryResponse:
    user = confirm_email_verification(
        db,
        raw_token=payload.token,
        ip_address=_client_ip(request),
    )
    return serialize_user(user)


@router.post(
    "/verify-email/request",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit("auth_verify_resend", limit=5, window_seconds=300))],
)
def resend_verification(
    payload: EmailRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    request_email_verification(db, email=payload.email)
    return MessageResponse(
        message="If an unverified account matches that email, a verification link has been sent."
    )


@router.post(
    "/password-reset/request",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit("auth_pw_reset_req", limit=5, window_seconds=300))],
)
def password_reset_request(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    request_password_reset(db, email=payload.email, ip_address=_client_ip(request))
    return MessageResponse(
        message="If an account matches that email, a password reset link has been sent."
    )


@router.post(
    "/password-reset/confirm",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit("auth_pw_reset_confirm", limit=10, window_seconds=300))],
)
def password_reset_confirm(
    payload: PasswordResetConfirmRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> MessageResponse:
    confirm_password_reset(
        db,
        raw_token=payload.token,
        new_password=payload.new_password,
        ip_address=_client_ip(request),
    )
    clear_auth_cookies(response)
    return MessageResponse(message="Password has been reset. Please sign in with your new password.")


@router.post(
    "/change-password",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit("auth_pw_change", limit=10, window_seconds=300))],
)
def password_change(
    payload: ChangePasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    auth: tuple[User, UserSession] = Depends(get_current_auth),
) -> MessageResponse:
    user, current_session = auth
    change_password(
        db,
        user=user,
        current_session=current_session,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_address=_client_ip(request),
    )
    return MessageResponse(message="Password updated. Other active sessions were signed out.")


@router.get("/me", response_model=UserSummaryResponse)
def me(user: User = Depends(get_current_user)) -> UserSummaryResponse:
    return serialize_user(user)


@router.get("/sessions", response_model=list[SessionResponse])
def list_sessions(
    db: Session = Depends(get_db),
    auth: tuple[User, UserSession] = Depends(get_current_auth),
) -> list[SessionResponse]:
    user, current_session = auth
    now = datetime.now(timezone.utc)
    sessions = db.scalars(
        select(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
        .order_by(UserSession.last_used_at.desc())
    ).all()
    return [
        SessionResponse(
            id=s.id,
            user_agent=s.user_agent,
            ip_address=s.ip_address,
            created_at=s.created_at,
            last_used_at=s.last_used_at,
            expires_at=s.expires_at,
            is_current=s.id == current_session.id,
        )
        for s in sessions
    ]


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
def delete_session(
    session_id: UUID,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    auth: tuple[User, UserSession] = Depends(get_current_auth),
) -> MessageResponse:
    user, current_session = auth
    target = db.scalar(
        select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user.id)
    )
    if not target:
        raise AppError("Session not found.", status_code=404, code="session_not_found")
    revoke_session(db, session=target, ip_address=_client_ip(request))
    if target.id == current_session.id:
        clear_auth_cookies(response)
    return MessageResponse(message="Session revoked.")
