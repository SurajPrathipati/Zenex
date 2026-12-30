from math import ceil
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit_event
from app.core.database import get_db
from app.core.errors import AppError
from app.modules.ai.models import AIJob
from app.modules.analytics.models import StudyActivity
from app.modules.auth.dependencies import require_roles
from app.modules.auth.models import AccountStatus, AuditLog, User, UserRole
from app.modules.auth.service import revoke_all_user_sessions
from app.modules.communities.models import Community, CommunityMember, CommunityPost, CommunityReport
from app.modules.discovery.models import Connection, UserReport
from app.modules.messaging.models import Conversation, Message
from app.modules.rooms.models import StudyRoom
from app.modules.workspaces.models import Workspace

router = APIRouter(
    prefix="/admin",
    tags=["Administration"],
    dependencies=[Depends(require_roles(UserRole.ADMIN.value))],
)


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


class AdminUpdateUserBody(BaseModel):
    status: Literal["active", "suspended", "deactivated"] | None = None
    role: Literal["learner", "mentor", "admin"] | None = None


class AdminUpdateUserReportBody(BaseModel):
    status: Literal["open", "reviewed", "resolved"]


class AdminUpdateCommunityReportBody(BaseModel):
    status: Literal["open", "resolved", "dismissed"]


class AdminBanMemberBody(BaseModel):
    banned: bool = True


@router.get("/stats")
def platform_stats(db: Session = Depends(get_db)) -> dict:
    """Real aggregate platform metrics computed strictly from persisted rows."""
    return {
        "users": {
            "total": int(db.scalar(select(func.count(User.id))) or 0),
            "active": int(db.scalar(select(func.count(User.id)).where(User.status == AccountStatus.ACTIVE.value)) or 0),
            "pending_verification": int(
                db.scalar(select(func.count(User.id)).where(User.status == AccountStatus.PENDING_VERIFICATION.value)) or 0
            ),
            "suspended": int(db.scalar(select(func.count(User.id)).where(User.status == AccountStatus.SUSPENDED.value)) or 0),
            "deactivated": int(
                db.scalar(select(func.count(User.id)).where(User.status == AccountStatus.DEACTIVATED.value)) or 0
            ),
            "verified": int(db.scalar(select(func.count(User.id)).where(User.is_email_verified.is_(True))) or 0),
        },
        "collaboration": {
            "connections": int(db.scalar(select(func.count(Connection.id))) or 0),
            "conversations": int(db.scalar(select(func.count(Conversation.id))) or 0),
            "messages": int(db.scalar(select(func.count(Message.id))) or 0),
            "study_rooms": int(db.scalar(select(func.count(StudyRoom.id))) or 0),
            "communities": int(db.scalar(select(func.count(Community.id))) or 0),
            "community_posts": int(db.scalar(select(func.count(CommunityPost.id))) or 0),
            "workspaces": int(db.scalar(select(func.count(Workspace.id))) or 0),
        },
        "learning": {
            "study_activities": int(db.scalar(select(func.count(StudyActivity.id))) or 0),
            "total_study_minutes": int(db.scalar(select(func.coalesce(func.sum(StudyActivity.duration_minutes), 0))) or 0),
            "ai_jobs_total": int(db.scalar(select(func.count(AIJob.id))) or 0),
            "ai_jobs_failed": int(db.scalar(select(func.count(AIJob.id)).where(AIJob.status == "failed")) or 0),
        },
        "moderation": {
            "open_user_reports": int(db.scalar(select(func.count(UserReport.id)).where(UserReport.status == "open")) or 0),
            "open_community_reports": int(
                db.scalar(select(func.count(CommunityReport.id)).where(CommunityReport.status == "open")) or 0
            ),
        },
    }


@router.get("/users")
def list_users(
    q: str | None = Query(default=None, max_length=80),
    status_filter: str | None = Query(default=None, alias="status"),
    role: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(User).options(joinedload(User.profile))
    count_stmt = select(func.count(User.id))
    if q:
        pat = f"%{q.strip().lower()}%"
        cond = or_(User.email.ilike(pat), User.username.ilike(pat))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if status_filter:
        stmt = stmt.where(User.status == status_filter)
        count_stmt = count_stmt.where(User.status == status_filter)
    if role:
        stmt = stmt.where(User.role == role)
        count_stmt = count_stmt.where(User.role == role)

    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": str(u.id),
                "email": u.email,
                "username": u.username,
                "display_name": u.profile.display_name if u.profile else u.username,
                "role": u.role,
                "status": u.status,
                "is_email_verified": u.is_email_verified,
                "created_at": u.created_at.isoformat(),
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            }
            for u in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, ceil(total / page_size)),
    }


@router.patch("/users/{user_id}")
def admin_update_user(
    user_id: UUID,
    payload: AdminUpdateUserBody,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
) -> dict:
    target = db.scalar(select(User).options(joinedload(User.profile)).where(User.id == user_id))
    if not target:
        raise AppError("User not found.", status_code=404, code="user_not_found")
    if target.id == admin.id and payload.status in ("suspended", "deactivated"):
        raise AppError("Admins cannot suspend or deactivate their own account.", status_code=400, code="self_lockout")
    if target.id == admin.id and payload.role and payload.role != UserRole.ADMIN.value:
        raise AppError("Admins cannot remove their own admin role.", status_code=400, code="self_demotion")

    changes: dict[str, str] = {}
    if payload.status is not None:
        target.status = payload.status
        changes["status"] = payload.status
        if payload.status in (AccountStatus.SUSPENDED.value, AccountStatus.DEACTIVATED.value):
            revoke_all_user_sessions(db, user_id=target.id, ip_address=_client_ip(request))
    if payload.role is not None:
        target.role = payload.role
        changes["role"] = payload.role

    record_audit_event(
        db,
        event="admin.user_updated",
        user_id=target.id,
        ip_address=_client_ip(request),
        metadata={"by_admin_id": str(admin.id), "changes": changes},
    )
    db.commit()
    return {"id": str(target.id), "role": target.role, "status": target.status}


@router.get("/reports/users")
def list_user_reports(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(UserReport).order_by(UserReport.created_at.desc()).limit(100)
    if status_filter:
        stmt = stmt.where(UserReport.status == status_filter)
    rows = db.scalars(stmt).all()
    uids = {r.reporter_id for r in rows} | {r.reported_id for r in rows}
    users = {u.id: u.username for u in db.scalars(select(User).where(User.id.in_(uids))).all()} if uids else {}
    return [
        {
            "id": str(r.id),
            "reporter_username": users.get(r.reporter_id, "unknown"),
            "reported_username": users.get(r.reported_id, "unknown"),
            "reported_user_id": str(r.reported_id),
            "reason": r.reason,
            "details": r.details,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.patch("/reports/users/{report_id}")
def resolve_user_report(
    report_id: UUID,
    payload: AdminUpdateUserReportBody,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
) -> dict:
    report = db.get(UserReport, report_id)
    if not report:
        raise AppError("Report not found.", status_code=404, code="report_not_found")
    report.status = payload.status
    record_audit_event(
        db,
        event="admin.user_report_updated",
        user_id=report.reported_id,
        ip_address=_client_ip(request),
        metadata={"by_admin_id": str(admin.id), "report_id": str(report.id), "status": payload.status},
    )
    db.commit()
    return {"id": str(report.id), "status": report.status}


@router.get("/reports/communities")
def list_community_reports(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(CommunityReport).order_by(CommunityReport.created_at.desc()).limit(100)
    if status_filter:
        stmt = stmt.where(CommunityReport.status == status_filter)
    rows = db.scalars(stmt).all()
    cids = {r.community_id for r in rows}
    comms = {c.id: c.name for c in db.scalars(select(Community).where(Community.id.in_(cids))).all()} if cids else {}
    return [
        {
            "id": str(r.id),
            "community_id": str(r.community_id),
            "community_name": comms.get(r.community_id, "Community"),
            "target_type": r.target_type,
            "target_id": str(r.target_id),
            "reason": r.reason,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.patch("/reports/communities/{report_id}")
def resolve_community_report(
    report_id: UUID,
    payload: AdminUpdateCommunityReportBody,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
) -> dict:
    report = db.get(CommunityReport, report_id)
    if not report:
        raise AppError("Report not found.", status_code=404, code="report_not_found")
    report.status = payload.status
    report.resolved_by_id = admin.id
    record_audit_event(
        db,
        event="admin.community_report_updated",
        user_id=admin.id,
        ip_address=_client_ip(request),
        metadata={"report_id": str(report.id), "status": payload.status},
    )
    db.commit()
    return {"id": str(report.id), "status": report.status}


@router.delete("/communities/{community_id}/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_community_post(
    community_id: UUID,
    post_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
) -> None:
    post = db.scalar(
        select(CommunityPost).where(CommunityPost.id == post_id, CommunityPost.community_id == community_id)
    )
    if not post:
        raise AppError("Post not found.", status_code=404, code="post_not_found")
    record_audit_event(
        db,
        event="admin.community_post_deleted",
        user_id=post.author_id,
        ip_address=_client_ip(request),
        metadata={"by_admin_id": str(admin.id), "community_id": str(community_id), "post_id": str(post_id)},
    )
    db.delete(post)
    db.commit()


@router.post("/communities/{community_id}/members/{user_id}/ban")
def ban_community_member(
    community_id: UUID,
    user_id: UUID,
    payload: AdminBanMemberBody,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN.value)),
) -> dict:
    member = db.scalar(
        select(CommunityMember).where(
            CommunityMember.community_id == community_id,
            CommunityMember.user_id == user_id,
        )
    )
    if not member:
        raise AppError("Community member not found.", status_code=404, code="member_not_found")
    member.status = "banned" if payload.banned else "active"
    record_audit_event(
        db,
        event="admin.community_member_moderation",
        user_id=user_id,
        ip_address=_client_ip(request),
        metadata={"by_admin_id": str(admin.id), "community_id": str(community_id), "status": member.status},
    )
    db.commit()
    return {"community_id": str(community_id), "user_id": str(user_id), "status": member.status}


@router.get("/audit-logs")
def list_audit_logs(
    event: str | None = Query(default=None, max_length=64),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))
    if event:
        pat = f"%{event.strip()}%"
        stmt = stmt.where(AuditLog.event.ilike(pat))
        count_stmt = count_stmt.where(AuditLog.event.ilike(pat))
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": str(log.id),
                "event": log.event,
                "user_id": str(log.user_id) if log.user_id else None,
                "ip_address": log.ip_address,
                "metadata": log.metadata_json,
                "created_at": log.created_at.isoformat(),
            }
            for log in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, ceil(total / page_size)),
    }
