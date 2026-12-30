import math
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.analytics.models import LearningPath, StudyActivity
from app.modules.communities.models import CommunityPost
from app.modules.discovery.models import GoalStatus, LearningGoal
from app.modules.gamification.models import (
    Achievement,
    ChallengeParticipant,
    LearningChallenge,
    SkillBadge,
    UserAchievement,
    XPTransaction,
)
from app.modules.gamification.seed import seed_gamification_catalog
from app.modules.rooms.models import RoomParticipant

SKILL_BADGE_TIERS: list[tuple[str, int]] = [
    ("bronze", 60),
    ("silver", 300),
    ("gold", 600),
]


def _utc_date(dt: datetime) -> date:
    if dt.tzinfo is None:
        return dt.date()
    return dt.astimezone(timezone.utc).date()


def calculate_level(total_xp: int) -> dict[str, int]:
    """Deterministic level progression: level = 1 + floor(sqrt(xp / 100))."""
    xp = max(0, total_xp)
    level = 1 + math.isqrt(xp // 100)
    current_floor = ((level - 1) ** 2) * 100
    next_floor = (level ** 2) * 100
    return {
        "total_xp": xp,
        "level": level,
        "xp_for_current_level": current_floor,
        "xp_for_next_level": next_floor,
        "xp_into_level": xp - current_floor,
        "xp_needed_for_next": max(1, next_floor - current_floor),
    }


def compute_streaks(db: Session, user_id: UUID, *, today: date | None = None) -> dict[str, int]:
    """Compute current and longest daily study streaks strictly from study_activities."""
    ref_day = today or datetime.now(timezone.utc).date()
    dates = sorted(
        {_utc_date(dt) for dt in db.scalars(select(StudyActivity.occurred_at).where(StudyActivity.user_id == user_id)).all()}
    )
    if not dates:
        return {"current_streak": 0, "longest_streak": 0, "active_days_total": 0}

    longest = 1
    run = 1
    for i in range(1, len(dates)):
        if (dates[i] - dates[i - 1]).days == 1:
            run += 1
            longest = max(longest, run)
        else:
            run = 1

    date_set = set(dates)
    if ref_day in date_set:
        cursor = ref_day
    elif (ref_day - timedelta(days=1)) in date_set:
        cursor = ref_day - timedelta(days=1)
    else:
        return {"current_streak": 0, "longest_streak": longest, "active_days_total": len(dates)}

    current = 0
    while cursor in date_set:
        current += 1
        cursor -= timedelta(days=1)
    return {"current_streak": current, "longest_streak": longest, "active_days_total": len(dates)}


def award_xp(
    db: Session,
    *,
    user_id: UUID,
    amount: int,
    reason: str,
    source_type: str,
    source_id: str | None = None,
    idempotent: bool = True,
) -> XPTransaction | None:
    if amount <= 0:
        return None
    if idempotent and source_id is not None:
        existing = db.scalar(
            select(XPTransaction).where(
                XPTransaction.user_id == user_id,
                XPTransaction.source_type == source_type,
                XPTransaction.source_id == source_id,
            )
        )
        if existing:
            return None
    tx = XPTransaction(
        user_id=user_id,
        amount=amount,
        reason=reason,
        source_type=source_type,
        source_id=source_id,
    )
    db.add(tx)
    return tx


def compute_user_metrics(db: Session, user_id: UUID) -> dict[str, int]:
    activities = db.scalars(select(StudyActivity).where(StudyActivity.user_id == user_id)).all()
    total_sessions = len(activities)
    total_minutes = sum(a.duration_minutes for a in activities)
    streaks = compute_streaks(db, user_id)

    goals_completed = len(
        db.scalars(
            select(LearningGoal.id).where(
                LearningGoal.user_id == user_id,
                LearningGoal.status == GoalStatus.COMPLETED.value,
            )
        ).all()
    )
    paths_completed = len(
        db.scalars(
            select(LearningPath.id).where(
                LearningPath.user_id == user_id,
                LearningPath.status == "completed",
            )
        ).all()
    )
    posts_created = len(
        db.scalars(select(CommunityPost.id).where(CommunityPost.author_id == user_id)).all()
    )
    rooms_joined = len(
        db.scalars(select(RoomParticipant.id).where(RoomParticipant.user_id == user_id)).all()
    )

    return {
        "sessions": total_sessions,
        "minutes": total_minutes,
        "streak": streaks["longest_streak"],
        "current_streak": streaks["current_streak"],
        "goals_completed": goals_completed,
        "paths_completed": paths_completed,
        "posts_created": posts_created,
        "rooms_joined": rooms_joined,
    }


def evaluate_gamification(db: Session, user_id: UUID) -> list[str]:
    """Re-evaluate achievements, skill badges, and active challenges from real persisted data."""
    seed_gamification_catalog(db)
    metrics = compute_user_metrics(db, user_id)
    newly_unlocked: list[str] = []

    # 1. Achievements
    achievements = db.scalars(select(Achievement)).all()
    owned_ids = set(
        db.scalars(select(UserAchievement.achievement_id).where(UserAchievement.user_id == user_id)).all()
    )
    for ach in achievements:
        if ach.id in owned_ids:
            continue
        val = metrics.get(ach.rule_metric, 0)
        if val >= ach.rule_threshold:
            db.add(UserAchievement(user_id=user_id, achievement_id=ach.id))
            award_xp(
                db,
                user_id=user_id,
                amount=ach.xp_reward,
                reason=f"Unlocked achievement: {ach.title}",
                source_type="achievement",
                source_id=ach.code,
                idempotent=True,
            )
            newly_unlocked.append(ach.code)

    # 2. Skill badges (strictly from persisted study_activities minutes per skill)
    skill_minutes: dict[UUID, int] = defaultdict(int)
    for act in db.scalars(
        select(StudyActivity).where(StudyActivity.user_id == user_id, StudyActivity.skill_id.is_not(None))
    ).all():
        if act.skill_id:
            skill_minutes[act.skill_id] += act.duration_minutes

    existing_badges = {
        (b.skill_id, b.tier): b
        for b in db.scalars(select(SkillBadge).where(SkillBadge.user_id == user_id)).all()
    }
    for skill_id, mins in skill_minutes.items():
        for tier, threshold in SKILL_BADGE_TIERS:
            if mins >= threshold:
                key = (skill_id, tier)
                if key not in existing_badges:
                    db.add(
                        SkillBadge(
                            user_id=user_id,
                            skill_id=skill_id,
                            tier=tier,
                            minutes_earned=mins,
                        )
                    )
                    award_xp(
                        db,
                        user_id=user_id,
                        amount=40 if tier == "bronze" else 80 if tier == "silver" else 150,
                        reason=f"Earned {tier} skill badge",
                        source_type="skill_badge",
                        source_id=f"{skill_id}:{tier}",
                        idempotent=True,
                    )
                else:
                    existing_badges[key].minutes_earned = mins

    # 3. Joined learning challenges progress (computed from activities/goals since join date)
    participants = db.scalars(
        select(ChallengeParticipant).where(ChallengeParticipant.user_id == user_id)
    ).all()
    if participants:
        ch_map = {
            c.id: c
            for c in db.scalars(
                select(LearningChallenge).where(LearningChallenge.id.in_([p.challenge_id for p in participants]))
            ).all()
        }
        activities = db.scalars(select(StudyActivity).where(StudyActivity.user_id == user_id)).all()
        for cp in participants:
            ch = ch_map.get(cp.challenge_id)
            if not ch:
                continue
            start_ref = ch.starts_at if ch.starts_at.tzinfo else ch.starts_at.replace(tzinfo=timezone.utc)
            end_ref = ch.ends_at if ch.ends_at.tzinfo else ch.ends_at.replace(tzinfo=timezone.utc)
            window_acts = [
                a
                for a in activities
                if start_ref
                <= (a.occurred_at if a.occurred_at.tzinfo else a.occurred_at.replace(tzinfo=timezone.utc))
                <= end_ref
            ]
            if ch.metric == "minutes":
                prog = sum(a.duration_minutes for a in window_acts)
            elif ch.metric == "sessions":
                prog = len(window_acts)
            else:
                prog = metrics["goals_completed"]
            cp.progress_value = prog
            if cp.completed_at is None and prog >= ch.target_value:
                cp.completed_at = datetime.now(timezone.utc)
                award_xp(
                    db,
                    user_id=user_id,
                    amount=ch.xp_reward,
                    reason=f"Completed challenge: {ch.title}",
                    source_type="challenge",
                    source_id=ch.code,
                    idempotent=True,
                )

    db.commit()
    return newly_unlocked
