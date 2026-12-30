import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit_event
from app.core.config import settings
from app.core.email import send_password_reset_email, send_verification_email
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    needs_rehash,
    verify_password,
)
from app.core.storage import build_avatar_url
from app.modules.auth.models import (
    AccountStatus,
    Profile,
    User,
    UserRole,
    UserSession,
    VerificationPurpose,
    VerificationToken,
)
from app.modules.auth.schemas import ProfileResponse, RegisterRequest, UserSummaryResponse


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def serialize_profile(profile: Profile) -> ProfileResponse:
    return ProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        display_name=profile.display_name,
        bio=profile.bio,
        branch=profile.branch,
        institution=profile.institution,
        learning_goals=profile.learning_goals,
        avatar_url=build_avatar_url(profile.avatar_key),
        privacy_profile_visibility=profile.privacy_profile_visibility,
        privacy_show_email=profile.privacy_show_email,
        privacy_show_activity=profile.privacy_show_activity,
        updated_at=profile.updated_at,
    )


def serialize_user(user: User) -> UserSummaryResponse:
    return UserSummaryResponse(
        id=user.id,
        email=user.email,
        username=user.username,
        role=user.role,
        status=user.status,
        is_email_verified=user.is_email_verified,
        email_verified_at=user.email_verified_at,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        profile=serialize_profile(user.profile),
    )


def _issue_verification_token(
    db: Session,
    *,
    user: User,
    purpose: VerificationPurpose,
    ttl: timedelta,
) -> str:
    # Invalidate prior unused tokens for the same purpose
    db.execute(
        update(VerificationToken)
        .where(
            VerificationToken.user_id == user.id,
            VerificationToken.purpose == purpose.value,
            VerificationToken.used_at.is_(None),
        )
        .values(used_at=_utcnow())
    )
    raw = generate_opaque_token(32)
    record = VerificationToken(
        user_id=user.id,
        token_hash=hash_token(raw),
        purpose=purpose.value,
        expires_at=_utcnow() + ttl,
    )
    db.add(record)
    return raw


def _create_session(
    db: Session,
    *,
    user: User,
    user_agent: str | None,
    ip_address: str | None,
    token_family: uuid.UUID | None = None,
) -> tuple[UserSession, str, str]:
    raw_refresh = generate_opaque_token(48)
    now = _utcnow()
    session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        token_family=token_family or uuid.uuid4(),
        user_agent=(user_agent or "")[:255] or None,
        ip_address=(ip_address or "")[:64] or None,
        expires_at=now + timedelta(days=settings.refresh_token_ttl_days),
        last_used_at=now,
    )
    db.add(session)
    db.flush()
    access_token = create_access_token(
        user_id=user.id,
        session_id=session.id,
        role=user.role,
    )
    return session, access_token, raw_refresh


def register_user(
    db: Session,
    *,
    data: RegisterRequest,
    ip_address: str | None,
) -> User:
    existing = db.scalar(
        select(User).where(or_(User.email == data.email, User.username == data.username))
    )
    if existing:
        if existing.email == data.email:
            raise AppError(
                "An account with this email already exists.",
                status_code=409,
                code="email_already_exists",
            )
        raise AppError(
            "This username is already taken.",
            status_code=409,
            code="username_already_exists",
        )

    user = User(
        email=data.email,
        username=data.username,
        password_hash=hash_password(data.password),
        role=UserRole.LEARNER.value,
        status=AccountStatus.PENDING_VERIFICATION.value,
        is_email_verified=False,
    )
    profile = Profile(
        display_name=data.display_name,
        branch=data.branch,
    )
    user.profile = profile
    db.add(user)
    db.flush()

    raw_token = _issue_verification_token(
        db,
        user=user,
        purpose=VerificationPurpose.EMAIL_VERIFICATION,
        ttl=timedelta(hours=settings.email_verification_ttl_hours),
    )
    record_audit_event(
        db,
        event="user.registered",
        user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    send_verification_email(to_email=user.email, token=raw_token)
    return user


def authenticate_user(
    db: Session,
    *,
    identifier: str,
    password: str,
    user_agent: str | None,
    ip_address: str | None,
) -> tuple[User, UserSession, str, str]:
    lookup = identifier.strip().lower()
    user = db.scalar(
        select(User)
        .options(joinedload(User.profile))
        .where(or_(User.email == lookup, User.username == lookup))
    )
    if not user or not verify_password(password, user.password_hash):
        record_audit_event(
            db,
            event="auth.login_failed",
            user_id=user.id if user else None,
            ip_address=ip_address,
            metadata={"identifier": lookup},
        )
        db.commit()
        raise AppError("Invalid credentials.", status_code=401, code="invalid_credentials")

    if user.status == AccountStatus.SUSPENDED.value:
        raise AppError(
            "This account has been suspended. Please contact support.",
            status_code=403,
            code="account_suspended",
        )
    if user.status == AccountStatus.DEACTIVATED.value:
        raise AppError(
            "This account has been deactivated.",
            status_code=403,
            code="account_deactivated",
        )

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    user.last_login_at = _utcnow()
    session, access_token, refresh_token = _create_session(
        db,
        user=user,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    record_audit_event(
        db,
        event="auth.login_success",
        user_id=user.id,
        ip_address=ip_address,
        metadata={"session_id": str(session.id)},
    )
    db.commit()
    return user, session, access_token, refresh_token


def rotate_refresh_session(
    db: Session,
    *,
    raw_refresh_token: str,
    user_agent: str | None,
    ip_address: str | None,
) -> tuple[User, UserSession, str, str]:
    token_digest = hash_token(raw_refresh_token)
    session = db.scalar(
        select(UserSession).where(UserSession.refresh_token_hash == token_digest)
    )
    if not session:
        raise AppError("Invalid refresh token.", status_code=401, code="invalid_refresh_token")

    now = _utcnow()
    # Reuse detection: if an already-revoked token is replayed, revoke its entire family!
    if session.revoked_at is not None:
        db.execute(
            update(UserSession)
            .where(
                UserSession.token_family == session.token_family,
                UserSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        record_audit_event(
            db,
            event="auth.token_reuse_detected",
            user_id=session.user_id,
            ip_address=ip_address,
            metadata={"token_family": str(session.token_family)},
        )
        db.commit()
        raise AppError(
            "Refresh token reuse detected. Please sign in again.",
            status_code=401,
            code="token_reuse_detected",
        )

    if _aware(session.expires_at) <= now:
        session.revoked_at = now
        db.commit()
        raise AppError("Session has expired. Please sign in again.", status_code=401, code="session_expired")

    user = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == session.user_id)
    )
    if not user or user.status in (AccountStatus.SUSPENDED.value, AccountStatus.DEACTIVATED.value):
        session.revoked_at = now
        db.commit()
        raise AppError("Account is not active.", status_code=403, code="account_inactive")

    new_session, new_access, new_refresh = _create_session(
        db,
        user=user,
        user_agent=user_agent,
        ip_address=ip_address,
        token_family=session.token_family,
    )
    session.revoked_at = now
    session.last_used_at = now
    session.replaced_by_session_id = new_session.id
    db.commit()
    return user, new_session, new_access, new_refresh


def revoke_session(db: Session, *, session: UserSession, ip_address: str | None) -> None:
    if session.revoked_at is None:
        session.revoked_at = _utcnow()
        record_audit_event(
            db,
            event="auth.session_revoked",
            user_id=session.user_id,
            ip_address=ip_address,
            metadata={"session_id": str(session.id)},
        )
        db.commit()


def revoke_all_user_sessions(
    db: Session,
    *,
    user_id: uuid.UUID,
    ip_address: str | None,
    except_session_id: uuid.UUID | None = None,
) -> int:
    stmt = (
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=_utcnow())
    )
    if except_session_id is not None:
        stmt = stmt.where(UserSession.id != except_session_id)
    result = db.execute(stmt)
    record_audit_event(
        db,
        event="auth.sessions_revoked_all",
        user_id=user_id,
        ip_address=ip_address,
        metadata={"count": result.rowcount},
    )
    db.commit()
    return int(result.rowcount or 0)


def request_email_verification(db: Session, *, email: str) -> None:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if not user or user.is_email_verified:
        return
    raw_token = _issue_verification_token(
        db,
        user=user,
        purpose=VerificationPurpose.EMAIL_VERIFICATION,
        ttl=timedelta(hours=settings.email_verification_ttl_hours),
    )
    db.commit()
    send_verification_email(to_email=user.email, token=raw_token)


def confirm_email_verification(
    db: Session,
    *,
    raw_token: str,
    ip_address: str | None,
) -> User:
    record = db.scalar(
        select(VerificationToken).where(
            VerificationToken.token_hash == hash_token(raw_token),
            VerificationToken.purpose == VerificationPurpose.EMAIL_VERIFICATION.value,
        )
    )
    now = _utcnow()
    if not record or record.used_at is not None or _aware(record.expires_at) <= now:
        raise AppError(
            "Verification token is invalid or has expired.",
            status_code=400,
            code="invalid_verification_token",
        )

    user = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == record.user_id)
    )
    if not user:
        raise AppError("User account not found.", status_code=404, code="user_not_found")

    record.used_at = now
    user.is_email_verified = True
    user.email_verified_at = now
    if user.status == AccountStatus.PENDING_VERIFICATION.value:
        user.status = AccountStatus.ACTIVE.value

    record_audit_event(
        db,
        event="auth.email_verified",
        user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user


def request_password_reset(db: Session, *, email: str, ip_address: str | None) -> None:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if not user or user.status == AccountStatus.DEACTIVATED.value:
        return
    raw_token = _issue_verification_token(
        db,
        user=user,
        purpose=VerificationPurpose.PASSWORD_RESET,
        ttl=timedelta(minutes=settings.password_reset_ttl_minutes),
    )
    record_audit_event(
        db,
        event="auth.password_reset_requested",
        user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    send_password_reset_email(to_email=user.email, token=raw_token)


def confirm_password_reset(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
    ip_address: str | None,
) -> None:
    record = db.scalar(
        select(VerificationToken).where(
            VerificationToken.token_hash == hash_token(raw_token),
            VerificationToken.purpose == VerificationPurpose.PASSWORD_RESET.value,
        )
    )
    now = _utcnow()
    if not record or record.used_at is not None or _aware(record.expires_at) <= now:
        raise AppError(
            "Password reset token is invalid or has expired.",
            status_code=400,
            code="invalid_reset_token",
        )

    user = db.scalar(select(User).where(User.id == record.user_id))
    if not user:
        raise AppError("User account not found.", status_code=404, code="user_not_found")

    record.used_at = now
    user.password_hash = hash_password(new_password)
    # Revoke all existing sessions on password reset
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    record_audit_event(
        db,
        event="auth.password_reset_completed",
        user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()


def change_password(
    db: Session,
    *,
    user: User,
    current_session: UserSession,
    current_password: str,
    new_password: str,
    ip_address: str | None,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise AppError("Current password is incorrect.", status_code=400, code="invalid_password")

    user.password_hash = hash_password(new_password)
    db.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.id != current_session.id,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=_utcnow())
    )
    record_audit_event(
        db,
        event="auth.password_changed",
        user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
