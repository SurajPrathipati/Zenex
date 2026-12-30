from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.errors import AppError
from app.modules.analytics.models import LearningPath, LearningPathItem, StudyActivity
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.discovery.models import GoalStatus, LearningGoal, Skill
from app.modules.gamification.service import award_xp, compute_streaks, evaluate_gamification
from app.modules.rooms.models import RoomParticipant, StudyRoom

router = APIRouter(prefix="/analytics", tags=["Learning Analytics"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class CreateGoalBody(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    target_skill_id: UUID | None = None
    target_minutes: int = Field(default=300, ge=15, le=10000)
    due_date: datetime | None = None


class UpdateGoalBody(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    target_minutes: int | None = Field(default=None, ge=15, le=10000)
    progress_pct: int | None = Field(default=None, ge=0, le=100)
    status: Literal["active", "completed", "paused"] | None = None
    due_date: datetime | None = None


class CreateActivityBody(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    duration_minutes: int = Field(ge=1, le=720)
    skill_id: UUID | None = None
    goal_id: UUID | None = None
    path_item_id: UUID | None = None
    source: Literal["manual", "room", "path", "challenge", "ai_quiz"] = "manual"
    notes: str | None = Field(default=None, max_length=1000)
    occurred_at: datetime | None = None


class PathItemInput(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    item_type: Literal["concept", "practice", "resource", "quiz", "project"] = "concept"
    resource_url: str | None = Field(default=None, max_length=500)
    estimated_minutes: int = Field(default=30, ge=5, le=600)


class CreatePathBody(BaseModel):
    title: str = Field(min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=600)
    target_skill_id: UUID | None = None
    items: list[PathItemInput] = Field(default_factory=list, max_length=40)


def _sync_goal_progress(db: Session, goal: LearningGoal) -> None:
    linked_minutes = sum(
        db.scalars(
            select(StudyActivity.duration_minutes).where(
                StudyActivity.user_id == goal.user_id,
                StudyActivity.goal_id == goal.id,
            )
        ).all()
    )
    if goal.target_minutes > 0:
        computed = min(100, round((linked_minutes / goal.target_minutes) * 100))
        if computed > goal.progress_pct:
            goal.progress_pct = computed
    if goal.progress_pct >= 100 and goal.status == GoalStatus.ACTIVE.value:
        goal.status = GoalStatus.COMPLETED.value
        award_xp(
            db,
            user_id=goal.user_id,
            amount=50,
            reason=f"Completed goal: {goal.title}",
            source_type="goal_completed",
            source_id=str(goal.id),
            idempotent=True,
        )


def _serialize_goal(db: Session, goal: LearningGoal) -> dict:
    linked_minutes = sum(
        db.scalars(
            select(StudyActivity.duration_minutes).where(
                StudyActivity.user_id == goal.user_id,
                StudyActivity.goal_id == goal.id,
            )
        ).all()
    )
    return {
        "id": str(goal.id),
        "title": goal.title,
        "description": goal.description,
        "target_skill_id": str(goal.target_skill_id) if goal.target_skill_id else None,
        "target_skill_name": goal.target_skill.name if goal.target_skill else None,
        "status": goal.status,
        "progress_pct": goal.progress_pct,
        "target_minutes": goal.target_minutes,
        "logged_minutes": linked_minutes,
        "due_date": goal.due_date.isoformat() if goal.due_date else None,
        "created_at": goal.created_at.isoformat(),
    }


def _serialize_path(path: LearningPath) -> dict:
    total = len(path.items)
    done = sum(1 for i in path.items if i.is_completed)
    return {
        "id": str(path.id),
        "title": path.title,
        "description": path.description,
        "target_skill_id": str(path.target_skill_id) if path.target_skill_id else None,
        "status": path.status,
        "progress_pct": round((done / total) * 100) if total else 0,
        "completed_items": done,
        "total_items": total,
        "items": [
            {
                "id": str(i.id),
                "title": i.title,
                "item_type": i.item_type,
                "resource_url": i.resource_url,
                "estimated_minutes": i.estimated_minutes,
                "is_completed": i.is_completed,
                "completed_at": i.completed_at.isoformat() if i.completed_at else None,
                "order_index": i.order_index,
            }
            for i in path.items
        ],
        "created_at": path.created_at.isoformat(),
    }


# ---------- Dashboard Summary (Strictly Computed From Persisted Records) ----------

@router.get("/summary")
def analytics_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    now = _utcnow()
    today = now.date()
    week_start = today - timedelta(days=6)
    month_start = today - timedelta(days=29)

    activities = db.scalars(
        select(StudyActivity).where(StudyActivity.user_id == current_user.id)
    ).all()
    room_parts = db.scalars(
        select(RoomParticipant).where(RoomParticipant.user_id == current_user.id)
    ).all()
    room_minutes_total = round(sum(p.total_seconds for p in room_parts) / 60)

    daily_weekly: dict[str, int] = {(week_start + timedelta(days=i)).isoformat(): 0 for i in range(7)}
    daily_monthly: dict[str, int] = {(month_start + timedelta(days=i)).isoformat(): 0 for i in range(30)}
    weekly_minutes = 0
    monthly_minutes = 0
    skill_totals: dict[UUID, dict[str, int]] = defaultdict(lambda: {"minutes": 0, "sessions": 0})

    for a in activities:
        d = _aware(a.occurred_at).date()
        iso = d.isoformat()
        if d >= week_start:
            weekly_minutes += a.duration_minutes
            if iso in daily_weekly:
                daily_weekly[iso] += a.duration_minutes
        if d >= month_start:
            monthly_minutes += a.duration_minutes
            if iso in daily_monthly:
                daily_monthly[iso] += a.duration_minutes
        if a.skill_id:
            skill_totals[a.skill_id]["minutes"] += a.duration_minutes
            skill_totals[a.skill_id]["sessions"] += 1

    skills_map = (
        {s.id: s for s in db.scalars(select(Skill).where(Skill.id.in_(list(skill_totals.keys())))).all()}
        if skill_totals
        else {}
    )
    goals = db.scalars(
        select(LearningGoal)
        .options(joinedload(LearningGoal.target_skill))
        .where(LearningGoal.user_id == current_user.id)
    ).all()
    paths = db.scalars(
        select(LearningPath)
        .options(joinedload(LearningPath.items))
        .where(LearningPath.user_id == current_user.id)
    ).unique().all()

    streaks = compute_streaks(db, current_user.id, today=today)
    total_activity_minutes = sum(a.duration_minutes for a in activities)

    return {
        "totals": {
            "study_minutes_logged": total_activity_minutes,
            "room_attendance_minutes": room_minutes_total,
            "sessions_count": len(activities),
            "weekly_minutes": weekly_minutes,
            "monthly_minutes": monthly_minutes,
            "active_goals": sum(1 for g in goals if g.status == GoalStatus.ACTIVE.value),
            "completed_goals": sum(1 for g in goals if g.status == GoalStatus.COMPLETED.value),
            "active_paths": sum(1 for p in paths if p.status == "active"),
            "completed_paths": sum(1 for p in paths if p.status == "completed"),
        },
        "streaks": streaks,
        "weekly_series": [{"date": k, "minutes": v} for k, v in daily_weekly.items()],
        "monthly_series": [{"date": k, "minutes": v} for k, v in daily_monthly.items()],
        "skill_breakdown": sorted(
            [
                {
                    "skill_id": str(sid),
                    "skill_name": skills_map[sid].name if sid in skills_map else "Unknown",
                    "minutes": data["minutes"],
                    "sessions": data["sessions"],
                }
                for sid, data in skill_totals.items()
            ],
            key=lambda x: x["minutes"],
            reverse=True,
        ),
    }


# ---------- Study Activities / Time Tracking & History ----------

@router.get("/activities")
def list_activities(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    rows = db.scalars(
        select(StudyActivity)
        .where(StudyActivity.user_id == current_user.id)
        .order_by(StudyActivity.occurred_at.desc())
        .limit(limit)
    ).all()
    skill_ids = {a.skill_id for a in rows if a.skill_id}
    skills = (
        {s.id: s.name for s in db.scalars(select(Skill).where(Skill.id.in_(skill_ids))).all()}
        if skill_ids
        else {}
    )
    return [
        {
            "id": str(a.id),
            "title": a.title,
            "duration_minutes": a.duration_minutes,
            "source": a.source,
            "skill_id": str(a.skill_id) if a.skill_id else None,
            "skill_name": skills.get(a.skill_id) if a.skill_id else None,
            "goal_id": str(a.goal_id) if a.goal_id else None,
            "notes": a.notes,
            "occurred_at": a.occurred_at.isoformat(),
        }
        for a in rows
    ]


@router.get("/session-history")
def room_session_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    rows = db.execute(
        select(RoomParticipant, StudyRoom)
        .join(StudyRoom, StudyRoom.id == RoomParticipant.room_id)
        .where(RoomParticipant.user_id == current_user.id)
        .order_by(RoomParticipant.joined_at.desc())
        .limit(50)
    ).all()
    return [
        {
            "room_id": str(room.id),
            "title": room.title,
            "topic": room.topic,
            "role": part.role,
            "status": part.status,
            "joined_at": part.joined_at.isoformat(),
            "left_at": part.left_at.isoformat() if part.left_at else None,
            "duration_minutes": round(part.total_seconds / 60, 1),
        }
        for part, room in rows
    ]


@router.post("/activities", status_code=status.HTTP_201_CREATED)
def log_activity(
    payload: CreateActivityBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    if payload.skill_id and not db.get(Skill, payload.skill_id):
        raise AppError("Skill not found.", status_code=400, code="invalid_skill_id")

    goal = None
    if payload.goal_id:
        goal = db.scalar(
            select(LearningGoal).where(
                LearningGoal.id == payload.goal_id,
                LearningGoal.user_id == current_user.id,
            )
        )
        if not goal:
            raise AppError("Goal not found.", status_code=404, code="goal_not_found")

    act = StudyActivity(
        user_id=current_user.id,
        title=payload.title.strip(),
        duration_minutes=payload.duration_minutes,
        skill_id=payload.skill_id,
        goal_id=payload.goal_id,
        path_item_id=payload.path_item_id,
        source=payload.source,
        notes=payload.notes.strip() if payload.notes else None,
        occurred_at=_aware(payload.occurred_at) if payload.occurred_at else _utcnow(),
    )
    db.add(act)
    db.flush()

    # Real XP reward: 10 XP base + 1 XP per 3 minutes studied (capped at 120 XP/session)
    xp_amount = min(120, 10 + payload.duration_minutes // 3)
    award_xp(
        db,
        user_id=current_user.id,
        amount=xp_amount,
        reason=f"Studied: {act.title} ({act.duration_minutes}m)",
        source_type="study_activity",
        source_id=str(act.id),
        idempotent=True,
    )
    if goal:
        _sync_goal_progress(db, goal)
    db.commit()
    db.refresh(act)
    newly_unlocked = evaluate_gamification(db, current_user.id)

    return {
        "id": str(act.id),
        "title": act.title,
        "duration_minutes": act.duration_minutes,
        "xp_awarded": xp_amount,
        "newly_unlocked_achievements": newly_unlocked,
        "occurred_at": act.occurred_at.isoformat(),
    }


@router.delete("/activities/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_activity(
    activity_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    act = db.scalar(
        select(StudyActivity).where(
            StudyActivity.id == activity_id,
            StudyActivity.user_id == current_user.id,
        )
    )
    if not act:
        raise AppError("Activity record not found.", status_code=404, code="activity_not_found")
    db.delete(act)
    db.commit()


# ---------- Goals With Progress ----------

@router.get("/goals")
def list_goals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    goals = db.scalars(
        select(LearningGoal)
        .options(joinedload(LearningGoal.target_skill))
        .where(LearningGoal.user_id == current_user.id)
        .order_by(LearningGoal.created_at.desc())
    ).all()
    return [_serialize_goal(db, g) for g in goals]


@router.post("/goals", status_code=status.HTTP_201_CREATED)
def create_goal(
    payload: CreateGoalBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    if payload.target_skill_id and not db.get(Skill, payload.target_skill_id):
        raise AppError("Target skill not found.", status_code=400, code="invalid_skill_id")
    goal = LearningGoal(
        user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        target_skill_id=payload.target_skill_id,
        target_minutes=payload.target_minutes,
        due_date=payload.due_date,
        status=GoalStatus.ACTIVE.value,
        progress_pct=0,
    )
    db.add(goal)
    db.commit()
    goal = db.scalar(
        select(LearningGoal).options(joinedload(LearningGoal.target_skill)).where(LearningGoal.id == goal.id)
    )
    assert goal is not None
    return _serialize_goal(db, goal)


@router.patch("/goals/{goal_id}")
def update_goal(
    goal_id: UUID,
    payload: UpdateGoalBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    goal = db.scalar(
        select(LearningGoal)
        .options(joinedload(LearningGoal.target_skill))
        .where(LearningGoal.id == goal_id, LearningGoal.user_id == current_user.id)
    )
    if not goal:
        raise AppError("Goal not found.", status_code=404, code="goal_not_found")
    was_completed = goal.status == GoalStatus.COMPLETED.value
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(goal, k, v.strip() if isinstance(v, str) else v)
    if goal.progress_pct >= 100 and goal.status == GoalStatus.ACTIVE.value:
        goal.status = GoalStatus.COMPLETED.value
    if goal.status == GoalStatus.COMPLETED.value:
        goal.progress_pct = 100
        if not was_completed:
            award_xp(
                db,
                user_id=current_user.id,
                amount=50,
                reason=f"Completed goal: {goal.title}",
                source_type="goal_completed",
                source_id=str(goal.id),
                idempotent=True,
            )
    db.commit()
    evaluate_gamification(db, current_user.id)
    db.refresh(goal)
    return _serialize_goal(db, goal)


@router.delete("/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(
    goal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    goal = db.scalar(
        select(LearningGoal).where(LearningGoal.id == goal_id, LearningGoal.user_id == current_user.id)
    )
    if not goal:
        raise AppError("Goal not found.", status_code=404, code="goal_not_found")
    db.delete(goal)
    db.commit()


# ---------- Learning Paths ----------

@router.get("/paths")
def list_paths(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    paths = db.scalars(
        select(LearningPath)
        .options(joinedload(LearningPath.items))
        .where(LearningPath.user_id == current_user.id)
        .order_by(LearningPath.created_at.desc())
    ).unique().all()
    return [_serialize_path(p) for p in paths]


@router.post("/paths", status_code=status.HTTP_201_CREATED)
def create_path(
    payload: CreatePathBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    if payload.target_skill_id and not db.get(Skill, payload.target_skill_id):
        raise AppError("Target skill not found.", status_code=400, code="invalid_skill_id")
    path = LearningPath(
        user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        target_skill_id=payload.target_skill_id,
    )
    db.add(path)
    db.flush()
    for idx, item in enumerate(payload.items):
        db.add(
            LearningPathItem(
                path_id=path.id,
                title=item.title.strip(),
                item_type=item.item_type,
                resource_url=item.resource_url.strip() if item.resource_url else None,
                estimated_minutes=item.estimated_minutes,
                order_index=idx,
            )
        )
    db.commit()
    loaded = db.scalar(
        select(LearningPath).options(joinedload(LearningPath.items)).where(LearningPath.id == path.id)
    )
    assert loaded is not None
    return _serialize_path(loaded)


@router.post("/paths/{path_id}/items/{item_id}/toggle")
def toggle_path_item(
    path_id: UUID,
    item_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    path = db.scalar(
        select(LearningPath)
        .options(joinedload(LearningPath.items))
        .where(LearningPath.id == path_id, LearningPath.user_id == current_user.id)
    )
    if not path:
        raise AppError("Learning path not found.", status_code=404, code="path_not_found")
    item = next((i for i in path.items if i.id == item_id), None)
    if not item:
        raise AppError("Path item not found.", status_code=404, code="item_not_found")

    item.is_completed = not item.is_completed
    item.completed_at = _utcnow() if item.is_completed else None
    if item.is_completed:
        award_xp(
            db,
            user_id=current_user.id,
            amount=20,
            reason=f"Completed path step: {item.title}",
            source_type="path_item",
            source_id=str(item.id),
            idempotent=True,
        )
    if path.items and all(i.is_completed for i in path.items):
        path.status = "completed"
    elif path.status == "completed":
        path.status = "active"
    db.commit()
    evaluate_gamification(db, current_user.id)
    return _serialize_path(path)


@router.delete("/paths/{path_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_path(
    path_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    path = db.scalar(
        select(LearningPath).where(LearningPath.id == path_id, LearningPath.user_id == current_user.id)
    )
    if not path:
        raise AppError("Learning path not found.", status_code=404, code="path_not_found")
    db.delete(path)
    db.commit()
