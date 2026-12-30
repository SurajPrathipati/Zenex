from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.gamification.models import Achievement, LearningChallenge

DEFAULT_ACHIEVEMENTS: list[dict] = [
    {
        "code": "first_session",
        "title": "First Step",
        "description": "Log your first real study session.",
        "category": "study",
        "xp_reward": 50,
        "rule_metric": "sessions",
        "rule_threshold": 1,
        "icon": "sparkles",
    },
    {
        "code": "five_sessions",
        "title": "Momentum Builder",
        "description": "Complete 5 study sessions.",
        "category": "study",
        "xp_reward": 100,
        "rule_metric": "sessions",
        "rule_threshold": 5,
        "icon": "flame",
    },
    {
        "code": "focus_100m",
        "title": "Century Focus",
        "description": "Accumulate 100 minutes of tracked study time.",
        "category": "study",
        "xp_reward": 100,
        "rule_metric": "minutes",
        "rule_threshold": 100,
        "icon": "clock",
    },
    {
        "code": "focus_500m",
        "title": "Deep Worker",
        "description": "Accumulate 500 minutes of tracked study time.",
        "category": "study",
        "xp_reward": 250,
        "rule_metric": "minutes",
        "rule_threshold": 500,
        "icon": "trophy",
    },
    {
        "code": "streak_3",
        "title": "3-Day Streak",
        "description": "Study on 3 consecutive days.",
        "category": "consistency",
        "xp_reward": 75,
        "rule_metric": "streak",
        "rule_threshold": 3,
        "icon": "zap",
    },
    {
        "code": "streak_7",
        "title": "Week Warrior",
        "description": "Maintain a 7-day learning streak.",
        "category": "consistency",
        "xp_reward": 200,
        "rule_metric": "streak",
        "rule_threshold": 7,
        "icon": "flame",
    },
    {
        "code": "first_goal_done",
        "title": "Goal Getter",
        "description": "Complete your first learning goal.",
        "category": "goals",
        "xp_reward": 100,
        "rule_metric": "goals_completed",
        "rule_threshold": 1,
        "icon": "target",
    },
    {
        "code": "first_path_done",
        "title": "Pathfinder",
        "description": "Complete all items in a learning path.",
        "category": "paths",
        "xp_reward": 150,
        "rule_metric": "paths_completed",
        "rule_threshold": 1,
        "icon": "compass",
    },
    {
        "code": "community_helper",
        "title": "Community Voice",
        "description": "Publish your first post in a Zenex community.",
        "category": "community",
        "xp_reward": 60,
        "rule_metric": "posts_created",
        "rule_threshold": 1,
        "icon": "users",
    },
    {
        "code": "room_collaborator",
        "title": "Study Room Regular",
        "description": "Join a virtual study room.",
        "category": "collaboration",
        "xp_reward": 50,
        "rule_metric": "rooms_joined",
        "rule_threshold": 1,
        "icon": "video",
    },
]


def seed_gamification_catalog(db: Session) -> None:
    """Idempotently seed achievement rules and active challenges."""
    existing_codes = set(db.scalars(select(Achievement.code)).all())
    added = False
    for row in DEFAULT_ACHIEVEMENTS:
        if row["code"] not in existing_codes:
            db.add(Achievement(**row))
            added = True

    existing_challenges = set(db.scalars(select(LearningChallenge.code)).all())
    now = datetime.now(timezone.utc)
    default_challenges = [
        {
            "code": "weekly_focus_120",
            "title": "120-Minute Focus Sprint",
            "description": "Log 120 minutes of real study time this sprint.",
            "metric": "minutes",
            "target_value": 120,
            "xp_reward": 150,
            "starts_at": now - timedelta(days=1),
            "ends_at": now + timedelta(days=30),
        },
        {
            "code": "five_session_challenge",
            "title": "Consistency Five",
            "description": "Complete 5 focused study sessions.",
            "metric": "sessions",
            "target_value": 5,
            "xp_reward": 120,
            "starts_at": now - timedelta(days=1),
            "ends_at": now + timedelta(days=30),
        },
        {
            "code": "goal_finisher_1",
            "title": "Close One Goal",
            "description": "Mark at least 1 active learning goal as completed.",
            "metric": "goals",
            "target_value": 1,
            "xp_reward": 100,
            "starts_at": now - timedelta(days=1),
            "ends_at": now + timedelta(days=30),
        },
    ]
    for ch in default_challenges:
        if ch["code"] not in existing_challenges:
            db.add(LearningChallenge(**ch))
            added = True

    if added:
        db.commit()
