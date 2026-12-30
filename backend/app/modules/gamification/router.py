from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.errors import AppError
from app.core.storage import build_avatar_url
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import AccountStatus, Profile, User
from app.modules.discovery.models import Skill
from app.modules.gamification.models import (
    Achievement,
    ChallengeParticipant,
    LearningChallenge,
    SkillBadge,
    UserAchievement,
    XPTransaction,
)
from app.modules.gamification.seed import seed_gamification_catalog
from app.modules.gamification.service import (
    calculate_level,
    compute_streaks,
    evaluate_gamification,
)

router = APIRouter(prefix="/gamification", tags=["Gamification"])


@router.get("/overview")
def gamification_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    evaluate_gamification(db, current_user.id)

    total_xp = int(
        db.scalar(
            select(func.coalesce(func.sum(XPTransaction.amount), 0)).where(
                XPTransaction.user_id == current_user.id
            )
        )
        or 0
    )
    level_info = calculate_level(total_xp)
    streaks = compute_streaks(db, current_user.id)

    recent_xp = db.scalars(
        select(XPTransaction)
        .where(XPTransaction.user_id == current_user.id)
        .order_by(XPTransaction.created_at.desc())
        .limit(15)
    ).all()

    all_achs = db.scalars(select(Achievement).order_by(Achievement.category, Achievement.rule_threshold)).all()
    unlocked_map = {
        ua.achievement_id: ua.unlocked_at
        for ua in db.scalars(
            select(UserAchievement).where(UserAchievement.user_id == current_user.id)
        ).all()
    }

    badges_rows = db.scalars(
        select(SkillBadge).where(SkillBadge.user_id == current_user.id).order_by(SkillBadge.minutes_earned.desc())
    ).all()
    skill_ids = [b.skill_id for b in badges_rows]
    skills = (
        {s.id: s for s in db.scalars(select(Skill).where(Skill.id.in_(skill_ids))).all()}
        if skill_ids
        else {}
    )

    return {
        "level": level_info,
        "streaks": streaks,
        "achievements": [
            {
                "id": str(a.id),
                "code": a.code,
                "title": a.title,
                "description": a.description,
                "category": a.category,
                "xp_reward": a.xp_reward,
                "rule_metric": a.rule_metric,
                "rule_threshold": a.rule_threshold,
                "icon": a.icon,
                "unlocked": a.id in unlocked_map,
                "unlocked_at": unlocked_map[a.id].isoformat() if a.id in unlocked_map else None,
            }
            for a in all_achs
        ],
        "skill_badges": [
            {
                "id": str(b.id),
                "skill_id": str(b.skill_id),
                "skill_name": skills[b.skill_id].name if b.skill_id in skills else "Skill",
                "tier": b.tier,
                "minutes_earned": b.minutes_earned,
                "awarded_at": b.awarded_at.isoformat(),
            }
            for b in badges_rows
        ],
        "recent_xp": [
            {
                "id": str(tx.id),
                "amount": tx.amount,
                "reason": tx.reason,
                "source_type": tx.source_type,
                "created_at": tx.created_at.isoformat(),
            }
            for tx in recent_xp
        ],
    }


@router.get("/leaderboard")
def weekly_leaderboard(
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Weekly XP leaderboard strictly computed from persisted xp_transactions.

    Respects `profiles.privacy_show_activity`: users who opt out are excluded.
    """
    since = datetime.now(timezone.utc) - timedelta(days=7)
    rows = db.execute(
        select(
            XPTransaction.user_id,
            func.sum(XPTransaction.amount).label("weekly_xp"),
        )
        .join(User, User.id == XPTransaction.user_id)
        .join(Profile, Profile.user_id == User.id)
        .where(
            XPTransaction.created_at >= since,
            Profile.privacy_show_activity.is_(True),
            User.status.in_([AccountStatus.ACTIVE.value, AccountStatus.PENDING_VERIFICATION.value]),
        )
        .group_by(XPTransaction.user_id)
        .order_by(func.sum(XPTransaction.amount).desc())
        .limit(limit)
    ).all()

    user_ids = [r[0] for r in rows]
    users = (
        {
            u.id: u
            for u in db.scalars(
                select(User).options(joinedload(User.profile)).where(User.id.in_(user_ids))
            ).all()
        }
        if user_ids
        else {}
    )

    entries = []
    for idx, (uid, weekly_xp) in enumerate(rows, start=1):
        u = users.get(uid)
        if not u:
            continue
        entries.append(
            {
                "rank": idx,
                "user_id": str(u.id),
                "username": u.username,
                "display_name": u.profile.display_name,
                "branch": u.profile.branch,
                "avatar_url": build_avatar_url(u.profile.avatar_key),
                "weekly_xp": int(weekly_xp),
                "is_me": u.id == current_user.id,
            }
        )

    return {"window_days": 7, "entries": entries}


@router.get("/challenges")
def list_challenges(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    seed_gamification_catalog(db)
    evaluate_gamification(db, current_user.id)

    challenges = db.scalars(
        select(LearningChallenge).order_by(LearningChallenge.ends_at.asc())
    ).all()
    joined = {
        cp.challenge_id: cp
        for cp in db.scalars(
            select(ChallengeParticipant).where(ChallengeParticipant.user_id == current_user.id)
        ).all()
    }
    return [
        {
            "id": str(ch.id),
            "code": ch.code,
            "title": ch.title,
            "description": ch.description,
            "metric": ch.metric,
            "target_value": ch.target_value,
            "xp_reward": ch.xp_reward,
            "starts_at": ch.starts_at.isoformat(),
            "ends_at": ch.ends_at.isoformat(),
            "joined": ch.id in joined,
            "progress_value": joined[ch.id].progress_value if ch.id in joined else 0,
            "completed_at": (
                joined[ch.id].completed_at.isoformat()
                if ch.id in joined and joined[ch.id].completed_at
                else None
            ),
        }
        for ch in challenges
    ]


@router.post("/challenges/{challenge_id}/join")
def join_challenge(
    challenge_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    seed_gamification_catalog(db)
    ch = db.get(LearningChallenge, challenge_id)
    if not ch:
        raise AppError("Challenge not found.", status_code=404, code="challenge_not_found")
    existing = db.scalar(
        select(ChallengeParticipant).where(
            ChallengeParticipant.challenge_id == ch.id,
            ChallengeParticipant.user_id == current_user.id,
        )
    )
    if not existing:
        db.add(ChallengeParticipant(challenge_id=ch.id, user_id=current_user.id, progress_value=0))
        db.commit()
    evaluate_gamification(db, current_user.id)
    cp = db.scalar(
        select(ChallengeParticipant).where(
            ChallengeParticipant.challenge_id == ch.id,
            ChallengeParticipant.user_id == current_user.id,
        )
    )
    assert cp is not None
    return {
        "challenge_id": str(ch.id),
        "joined": True,
        "progress_value": cp.progress_value,
        "completed_at": cp.completed_at.isoformat() if cp.completed_at else None,
    }
