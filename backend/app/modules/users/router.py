from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit_event
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import clear_auth_cookies, verify_password
from app.core.storage import build_avatar_url, delete_avatar, save_avatar
from app.modules.auth.dependencies import get_current_user, get_optional_user, require_roles
from app.modules.auth.models import AccountStatus, ProfileVisibility, User, UserRole
from app.modules.auth.schemas import (
    DeactivateAccountRequest,
    MessageResponse,
    ProfileResponse,
    PublicProfileResponse,
    UpdateAccountStatusRequest,
    UpdateProfileRequest,
    UserSummaryResponse,
)
from app.modules.auth.service import revoke_all_user_sessions, serialize_profile, serialize_user

router = APIRouter(prefix="/users", tags=["Users & Profiles"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/me/profile", response_model=ProfileResponse)
def get_my_profile(user: User = Depends(get_current_user)) -> ProfileResponse:
    return serialize_profile(user.profile)


@router.patch("/me/profile", response_model=ProfileResponse)
def update_my_profile(
    payload: UpdateProfileRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProfileResponse:
    profile = user.profile
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip() or None
        if field == "display_name" and value is None:
            raise AppError("Display name cannot be empty.", status_code=400, code="invalid_display_name")
        setattr(profile, field, value)

    record_audit_event(
        db,
        event="profile.updated",
        user_id=user.id,
        ip_address=_client_ip(request),
        metadata={"fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(profile)
    return serialize_profile(profile)


@router.post("/me/avatar", response_model=ProfileResponse)
async def upload_my_avatar(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProfileResponse:
    old_key = user.profile.avatar_key
    new_key = await save_avatar(file)
    user.profile.avatar_key = new_key
    record_audit_event(
        db,
        event="profile.avatar_updated",
        user_id=user.id,
        ip_address=_client_ip(request),
    )
    db.commit()
    db.refresh(user.profile)
    if old_key and old_key != new_key:
        delete_avatar(old_key)
    return serialize_profile(user.profile)


@router.delete("/me/avatar", response_model=ProfileResponse)
def remove_my_avatar(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProfileResponse:
    old_key = user.profile.avatar_key
    user.profile.avatar_key = None
    record_audit_event(
        db,
        event="profile.avatar_removed",
        user_id=user.id,
        ip_address=_client_ip(request),
    )
    db.commit()
    db.refresh(user.profile)
    delete_avatar(old_key)
    return serialize_profile(user.profile)


@router.post("/me/deactivate", response_model=MessageResponse)
def deactivate_my_account(
    payload: DeactivateAccountRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MessageResponse:
    if not verify_password(payload.password, user.password_hash):
        raise AppError("Password is incorrect.", status_code=400, code="invalid_password")

    user.status = AccountStatus.DEACTIVATED.value
    record_audit_event(
        db,
        event="account.deactivated",
        user_id=user.id,
        ip_address=_client_ip(request),
    )
    revoke_all_user_sessions(db, user_id=user.id, ip_address=_client_ip(request))
    clear_auth_cookies(response)
    return MessageResponse(message="Your account has been deactivated and all sessions signed out.")


@router.get("/me/export")
def export_my_data(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Export the authenticated user's personal identity, skills, goals, and study history."""
    from app.modules.analytics.models import StudyActivity
    from app.modules.discovery.models import LearningGoal, UserSkill

    skills = db.scalars(
        select(UserSkill).options(joinedload(UserSkill.skill)).where(UserSkill.user_id == user.id)
    ).all()
    goals = db.scalars(select(LearningGoal).where(LearningGoal.user_id == user.id)).all()
    activities = db.scalars(select(StudyActivity).where(StudyActivity.user_id == user.id)).all()

    return {
        "user": {
            "id": str(user.id),
            "email": user.email,
            "username": user.username,
            "role": user.role,
            "status": user.status,
            "is_email_verified": user.is_email_verified,
            "created_at": user.created_at.isoformat(),
        },
        "profile": serialize_profile(user.profile).model_dump(mode="json"),
        "skills": [{"skill": s.skill.name, "kind": s.kind, "proficiency": s.proficiency} for s in skills],
        "goals": [
            {"title": g.title, "status": g.status, "progress_pct": g.progress_pct, "target_minutes": g.target_minutes}
            for g in goals
        ],
        "study_activities": [
            {"title": a.title, "duration_minutes": a.duration_minutes, "source": a.source, "occurred_at": a.occurred_at.isoformat()}
            for a in activities
        ],
    }


@router.delete("/me", response_model=MessageResponse)
def permanently_delete_my_account(
    payload: DeactivateAccountRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MessageResponse:
    """Permanently delete the authenticated user's account and cascade owned records."""
    if not verify_password(payload.password, user.password_hash):
        raise AppError("Password is incorrect.", status_code=400, code="invalid_password")

    avatar_key = user.profile.avatar_key if user.profile else None
    record_audit_event(
        db,
        event="account.permanently_deleted",
        user_id=None,
        ip_address=_client_ip(request),
        metadata={"deleted_username": user.username},
    )
    db.delete(user)
    db.commit()
    delete_avatar(avatar_key)
    clear_auth_cookies(response)
    return MessageResponse(message="Your account and associated personal data have been permanently deleted.")


@router.get("/{username}", response_model=PublicProfileResponse)
def get_public_profile(
    username: str,
    db: Session = Depends(get_db),
    viewer: User | None = Depends(get_optional_user),
) -> PublicProfileResponse:
    target = db.scalar(
        select(User)
        .options(joinedload(User.profile))
        .where(User.username == username.strip().lower())
    )
    if not target or target.status == AccountStatus.DEACTIVATED.value:
        raise AppError("User not found.", status_code=404, code="user_not_found")

    is_owner = viewer is not None and viewer.id == target.id
    is_admin = viewer is not None and viewer.role == UserRole.ADMIN.value

    if viewer is not None and not is_owner and not is_admin:
        from app.modules.discovery.router import _is_blocked_either_way

        if _is_blocked_either_way(db, viewer.id, target.id):
            raise AppError("User not found.", status_code=404, code="user_not_found")

    visibility = target.profile.privacy_profile_visibility

    if visibility == ProfileVisibility.PRIVATE.value and not (is_owner or is_admin):
        raise AppError("This profile is private.", status_code=403, code="profile_private")
    if visibility == ProfileVisibility.MEMBERS.value and viewer is None:
        raise AppError(
            "Sign in to view this member's profile.",
            status_code=401,
            code="auth_required",
        )

    show_email = target.profile.privacy_show_email or is_owner or is_admin
    return PublicProfileResponse(
        username=target.username,
        display_name=target.profile.display_name,
        role=target.role,
        bio=target.profile.bio,
        branch=target.profile.branch,
        institution=target.profile.institution,
        learning_goals=target.profile.learning_goals,
        avatar_url=build_avatar_url(target.profile.avatar_key),
        email=target.email if show_email else None,
        joined_at=target.created_at,
    )


@router.patch("/{user_id}/status", response_model=UserSummaryResponse)
def admin_update_account_status(
    user_id: UUID,
    payload: UpdateAccountStatusRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
) -> UserSummaryResponse:
    target = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == user_id)
    )
    if not target:
        raise AppError("User not found.", status_code=404, code="user_not_found")

    target.status = payload.status
    if payload.status in (AccountStatus.SUSPENDED.value, AccountStatus.DEACTIVATED.value):
        revoke_all_user_sessions(db, user_id=target.id, ip_address=_client_ip(request))

    record_audit_event(
        db,
        event="account.status_changed",
        user_id=target.id,
        ip_address=_client_ip(request),
        metadata={"by_admin_id": str(admin.id), "new_status": payload.status},
    )
    db.commit()
    db.refresh(target)
    return serialize_user(target)
