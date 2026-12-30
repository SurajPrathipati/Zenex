import re
import uuid
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field, field_validator


def _validate_http_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
        raise ValueError("URL must start with http:// or https://.")
    return cleaned
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.errors import AppError
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.communities.models import (
    Community,
    CommunityComment,
    CommunityMember,
    CommunityPost,
    CommunityReport,
    CommunityVote,
)

router = APIRouter(prefix="/communities", tags=["Communities"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:48] or "community"
    return f"{base}-{uuid.uuid4().hex[:6]}"


class CreateCommunityBody(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=600)
    topic: str | None = Field(default=None, max_length=60)
    visibility: Literal["public", "private"] = "public"


class CreatePostBody(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    body: str = Field(min_length=1, max_length=8000)
    post_type: Literal["discussion", "question", "resource"] = "discussion"
    resource_url: str | None = Field(default=None, max_length=500)

    @field_validator("resource_url")
    @classmethod
    def check_url(cls, v: str | None) -> str | None:
        return _validate_http_url(v)


class CreateCommentBody(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    parent_comment_id: UUID | None = None


class VoteBody(BaseModel):
    value: Literal[-1, 1]


class CreateReportBody(BaseModel):
    target_type: Literal["post", "comment", "member"]
    target_id: UUID
    reason: str = Field(min_length=3, max_length=200)


class ResolveReportBody(BaseModel):
    status: Literal["resolved", "dismissed"]


def _get_member(db: Session, community_id: UUID, user_id: UUID) -> CommunityMember | None:
    return db.scalar(
        select(CommunityMember).where(
            CommunityMember.community_id == community_id,
            CommunityMember.user_id == user_id,
        )
    )


def _require_access(db: Session, community: Community, user_id: UUID) -> CommunityMember | None:
    member = _get_member(db, community.id, user_id)
    if member and member.status == "banned":
        raise AppError("You are banned from this community.", status_code=403, code="banned")
    if community.visibility == "private" and not member:
        raise AppError("This community is private.", status_code=403, code="community_private")
    return member


def _require_mod(db: Session, community_id: UUID, user_id: UUID) -> CommunityMember:
    member = _get_member(db, community_id, user_id)
    if not member or member.status != "active" or member.role not in ("owner", "moderator"):
        raise AppError("Moderator permission required.", status_code=403, code="forbidden")
    return member


@router.get("")
def list_communities(
    q: str | None = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    my_cids = list(
        db.scalars(
            select(CommunityMember.community_id).where(
                CommunityMember.user_id == current_user.id,
                CommunityMember.status == "active",
            )
        ).all()
    )
    stmt = select(Community).where(
        or_(
            Community.visibility == "public",
            Community.id.in_(my_cids) if my_cids else False,
        )
    )
    if q:
        pat = f"%{q.strip()}%"
        stmt = stmt.where(or_(Community.name.ilike(pat), Community.topic.ilike(pat), Community.description.ilike(pat)))
    rows = db.scalars(stmt.order_by(Community.created_at.desc())).all()
    result = []
    for c in rows:
        members = db.scalars(select(CommunityMember).where(CommunityMember.community_id == c.id, CommunityMember.status == "active")).all()
        mine = next((m for m in members if m.user_id == current_user.id), None)
        result.append({
            "id": str(c.id),
            "slug": c.slug,
            "name": c.name,
            "description": c.description,
            "topic": c.topic,
            "visibility": c.visibility,
            "member_count": len(members),
            "is_member": mine is not None,
            "my_role": mine.role if mine else None,
            "created_at": c.created_at.isoformat(),
        })
    return result


@router.post("", status_code=status.HTTP_201_CREATED)
def create_community(
    payload: CreateCommunityBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    comm = Community(
        slug=_slugify(payload.name),
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        topic=payload.topic.strip() if payload.topic else None,
        visibility=payload.visibility,
        created_by_id=current_user.id,
    )
    db.add(comm)
    db.flush()
    db.add(CommunityMember(community_id=comm.id, user_id=current_user.id, role="owner", status="active"))
    db.commit()
    return {
        "id": str(comm.id),
        "slug": comm.slug,
        "name": comm.name,
        "description": comm.description,
        "topic": comm.topic,
        "visibility": comm.visibility,
        "member_count": 1,
        "is_member": True,
        "my_role": "owner",
        "created_at": comm.created_at.isoformat(),
    }


@router.post("/{community_id}/join")
def join_community(
    community_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    comm = db.get(Community, community_id)
    if not comm:
        raise AppError("Community not found.", status_code=404, code="community_not_found")
    if comm.visibility == "private":
        raise AppError("Cannot self-join a private community.", status_code=403, code="community_private")
    existing = _get_member(db, comm.id, current_user.id)
    if existing:
        if existing.status == "banned":
            raise AppError("You are banned from this community.", status_code=403, code="banned")
        return {"status": "already_member", "role": existing.role}
    db.add(CommunityMember(community_id=comm.id, user_id=current_user.id, role="member", status="active"))
    db.commit()
    return {"status": "joined", "role": "member"}


@router.post("/{community_id}/leave")
def leave_community(
    community_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    member = _get_member(db, community_id, current_user.id)
    if not member:
        raise AppError("Not a member.", status_code=404, code="not_a_member")
    if member.role == "owner":
        raise AppError("Owners cannot leave their community.", status_code=400, code="owner_cannot_leave")
    db.delete(member)
    db.commit()
    return {"status": "left"}


@router.get("/{community_id}/posts")
def list_posts(
    community_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    comm = db.get(Community, community_id)
    if not comm:
        raise AppError("Community not found.", status_code=404, code="community_not_found")
    _require_access(db, comm, current_user.id)
    posts = db.scalars(
        select(CommunityPost)
        .where(CommunityPost.community_id == comm.id)
        .order_by(CommunityPost.vote_score.desc(), CommunityPost.created_at.desc())
    ).all()
    if not posts:
        return []
    author_ids = {p.author_id for p in posts}
    users = {u.id: u for u in db.scalars(select(User).options(joinedload(User.profile)).where(User.id.in_(author_ids))).all()}
    return [
        {
            "id": str(p.id),
            "community_id": str(p.community_id),
            "author_id": str(p.author_id),
            "author_name": users[p.author_id].profile.display_name if p.author_id in users else "User",
            "title": p.title,
            "body": p.body,
            "post_type": p.post_type,
            "resource_url": p.resource_url,
            "accepted_comment_id": str(p.accepted_comment_id) if p.accepted_comment_id else None,
            "vote_score": p.vote_score,
            "created_at": p.created_at.isoformat(),
        }
        for p in posts
    ]


@router.post("/{community_id}/posts", status_code=status.HTTP_201_CREATED)
def create_post(
    community_id: UUID,
    payload: CreatePostBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    comm = db.get(Community, community_id)
    if not comm:
        raise AppError("Community not found.", status_code=404, code="community_not_found")
    member = _get_member(db, comm.id, current_user.id)
    if not member or member.status != "active":
        raise AppError("Join the community to post.", status_code=403, code="not_a_member")
    post = CommunityPost(
        community_id=comm.id,
        author_id=current_user.id,
        title=payload.title.strip(),
        body=payload.body.strip(),
        post_type=payload.post_type,
        resource_url=payload.resource_url.strip() if payload.resource_url else None,
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    return {
        "id": str(post.id),
        "community_id": str(post.community_id),
        "author_id": str(post.author_id),
        "author_name": current_user.profile.display_name,
        "title": post.title,
        "body": post.body,
        "post_type": post.post_type,
        "resource_url": post.resource_url,
        "accepted_comment_id": None,
        "vote_score": 0,
        "created_at": post.created_at.isoformat(),
    }


@router.get("/posts/{post_id}/comments")
def list_comments(
    post_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    post = db.get(CommunityPost, post_id)
    if not post:
        raise AppError("Post not found.", status_code=404, code="post_not_found")
    comm = db.get(Community, post.community_id)
    assert comm is not None
    _require_access(db, comm, current_user.id)
    comments = db.scalars(
        select(CommunityComment).where(CommunityComment.post_id == post.id).order_by(CommunityComment.created_at.asc())
    ).all()
    if not comments:
        return []
    author_ids = {c.author_id for c in comments}
    users = {u.id: u for u in db.scalars(select(User).options(joinedload(User.profile)).where(User.id.in_(author_ids))).all()}
    return [
        {
            "id": str(c.id),
            "post_id": str(c.post_id),
            "parent_comment_id": str(c.parent_comment_id) if c.parent_comment_id else None,
            "author_id": str(c.author_id),
            "author_name": users[c.author_id].profile.display_name if c.author_id in users else "User",
            "body": c.body,
            "vote_score": c.vote_score,
            "is_accepted": post.accepted_comment_id == c.id,
            "created_at": c.created_at.isoformat(),
        }
        for c in comments
    ]


@router.post("/posts/{post_id}/comments", status_code=status.HTTP_201_CREATED)
def create_comment(
    post_id: UUID,
    payload: CreateCommentBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    post = db.get(CommunityPost, post_id)
    if not post:
        raise AppError("Post not found.", status_code=404, code="post_not_found")
    member = _get_member(db, post.community_id, current_user.id)
    if not member or member.status != "active":
        raise AppError("Join the community to comment.", status_code=403, code="not_a_member")
    comment = CommunityComment(
        post_id=post.id,
        author_id=current_user.id,
        parent_comment_id=payload.parent_comment_id,
        body=payload.body.strip(),
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return {
        "id": str(comment.id),
        "post_id": str(comment.post_id),
        "parent_comment_id": str(comment.parent_comment_id) if comment.parent_comment_id else None,
        "author_id": str(comment.author_id),
        "author_name": current_user.profile.display_name,
        "body": comment.body,
        "vote_score": 0,
        "is_accepted": False,
        "created_at": comment.created_at.isoformat(),
    }


@router.post("/posts/{post_id}/vote")
def vote_post(
    post_id: UUID,
    payload: VoteBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    post = db.get(CommunityPost, post_id)
    if not post:
        raise AppError("Post not found.", status_code=404, code="post_not_found")
    comm = db.get(Community, post.community_id)
    assert comm is not None
    _require_access(db, comm, current_user.id)
    existing = db.scalar(
        select(CommunityVote).where(
            CommunityVote.user_id == current_user.id,
            CommunityVote.target_type == "post",
            CommunityVote.target_id == post.id,
        )
    )
    if existing:
        delta = payload.value - existing.value
        existing.value = payload.value
        post.vote_score += delta
    else:
        db.add(CommunityVote(user_id=current_user.id, target_type="post", target_id=post.id, value=payload.value))
        post.vote_score += payload.value
    db.commit()
    return {"post_id": str(post.id), "vote_score": post.vote_score}


@router.post("/posts/{post_id}/accept/{comment_id}")
def accept_answer(
    post_id: UUID,
    comment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    post = db.get(CommunityPost, post_id)
    if not post:
        raise AppError("Post not found.", status_code=404, code="post_not_found")
    member = _get_member(db, post.community_id, current_user.id)
    if post.author_id != current_user.id and not (member and member.role in ("owner", "moderator")):
        raise AppError("Only the post author or a moderator can accept an answer.", status_code=403, code="forbidden")
    comment = db.scalar(
        select(CommunityComment).where(CommunityComment.id == comment_id, CommunityComment.post_id == post.id)
    )
    if not comment:
        raise AppError("Comment not found.", status_code=404, code="comment_not_found")
    post.accepted_comment_id = comment.id
    db.commit()
    return {"post_id": str(post.id), "accepted_comment_id": str(comment.id)}


@router.post("/{community_id}/reports", status_code=status.HTTP_201_CREATED)
def report_content(
    community_id: UUID,
    payload: CreateReportBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    comm = db.get(Community, community_id)
    if not comm:
        raise AppError("Community not found.", status_code=404, code="community_not_found")
    _require_access(db, comm, current_user.id)
    report = CommunityReport(
        community_id=comm.id,
        reporter_id=current_user.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason.strip(),
        status="open",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"id": str(report.id), "status": report.status, "reason": report.reason}


@router.get("/{community_id}/reports")
def list_reports(
    community_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    _require_mod(db, community_id, current_user.id)
    rows = db.scalars(
        select(CommunityReport).where(CommunityReport.community_id == community_id).order_by(CommunityReport.created_at.desc())
    ).all()
    return [
        {
            "id": str(r.id),
            "target_type": r.target_type,
            "target_id": str(r.target_id),
            "reason": r.reason,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/{community_id}/reports/{report_id}/resolve")
def resolve_report(
    community_id: UUID,
    report_id: UUID,
    payload: ResolveReportBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    _require_mod(db, community_id, current_user.id)
    report = db.scalar(
        select(CommunityReport).where(CommunityReport.id == report_id, CommunityReport.community_id == community_id)
    )
    if not report:
        raise AppError("Report not found.", status_code=404, code="report_not_found")
    report.status = payload.status
    report.resolved_by_id = current_user.id
    db.commit()
    return {"id": str(report.id), "status": report.status}
