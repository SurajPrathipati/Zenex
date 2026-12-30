from datetime import datetime, timezone
from math import ceil
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import and_, delete, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.errors import AppError
from app.core.storage import build_avatar_url
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import AccountStatus, ProfileVisibility, User
from app.modules.discovery.models import (
    Block,
    Connection,
    ConnectionRequest,
    ConnectionRequestStatus,
    LearningGoal,
    MatchInteraction,
    PeerPreference,
    Skill,
    UserReport,
    UserSkill,
)
from app.modules.discovery.recommender import PeerSnapshot, compute_compatibility
from app.modules.discovery.schemas import (
    BlockResponse,
    BlockUserRequest,
    ConnectionRequestResponse,
    ConnectionRequestsListResponse,
    ConnectionResponse,
    LearningGoalCreateRequest,
    LearningGoalResponse,
    LearningGoalUpdateRequest,
    MatchInteractionRequest,
    PaginatedPeersResponse,
    PeerCardResponse,
    PeerMiniSummary,
    PeerPreferenceResponse,
    PeerPreferenceUpdateRequest,
    ReplaceUserSkillsRequest,
    ReportResponse,
    ReportUserRequest,
    RespondConnectionRequestBody,
    SendConnectionRequestBody,
    SkillResponse,
    UserSkillResponse,
)
from app.modules.discovery.seed import seed_default_skills

skills_router = APIRouter(prefix="/skills", tags=["Skills"])
discovery_router = APIRouter(prefix="/discovery", tags=["Peer Discovery"])
connections_router = APIRouter(prefix="/connections", tags=["Connections"])
safety_router = APIRouter(prefix="/safety", tags=["Safety & Moderation"])


def _canonical_pair(a: UUID, b: UUID) -> tuple[UUID, UUID]:
    return (a, b) if str(a) < str(b) else (b, a)


def _blocked_user_ids(db: Session, user_id: UUID) -> set[UUID]:
    rows = db.scalars(
        select(Block).where(or_(Block.blocker_id == user_id, Block.blocked_id == user_id))
    ).all()
    blocked: set[UUID] = set()
    for row in rows:
        blocked.add(row.blocked_id if row.blocker_id == user_id else row.blocker_id)
    return blocked


def _is_blocked_either_way(db: Session, a: UUID, b: UUID) -> bool:
    row = db.scalar(
        select(Block.id).where(
            or_(
                and_(Block.blocker_id == a, Block.blocked_id == b),
                and_(Block.blocker_id == b, Block.blocked_id == a),
            )
        )
    )
    return row is not None


def _get_or_create_prefs(db: Session, user_id: UUID) -> PeerPreference:
    prefs = db.scalar(select(PeerPreference).where(PeerPreference.user_id == user_id))
    if not prefs:
        prefs = PeerPreference(
            user_id=user_id,
            mode="both",
            session_format="any",
            availability_days=[],
            availability_slots=[],
            timezone="UTC",
            open_to_connections=True,
        )
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


def _serialize_user_skill(us: UserSkill) -> UserSkillResponse:
    return UserSkillResponse(
        id=us.id,
        skill_id=us.skill_id,
        slug=us.skill.slug,
        name=us.skill.name,
        category=us.skill.category,
        kind=us.kind,
        proficiency=us.proficiency,
    )


def _serialize_goal(goal: LearningGoal) -> LearningGoalResponse:
    return LearningGoalResponse(
        id=goal.id,
        title=goal.title,
        description=goal.description,
        target_skill_id=goal.target_skill_id,
        target_skill_name=goal.target_skill.name if goal.target_skill else None,
        status=goal.status,
        created_at=goal.created_at,
        updated_at=goal.updated_at,
    )


def _mini_summary(user: User) -> PeerMiniSummary:
    return PeerMiniSummary(
        user_id=user.id,
        username=user.username,
        display_name=user.profile.display_name,
        branch=user.profile.branch,
        avatar_url=build_avatar_url(user.profile.avatar_key),
    )


def _build_snapshot(
    branch: str | None,
    skills: list[UserSkill],
    goals: list[LearningGoal],
    prefs: PeerPreference | None,
) -> PeerSnapshot:
    learn: dict[str, str] = {}
    teach: dict[str, str] = {}
    interest: dict[str, str] = {}
    for us in skills:
        if us.kind == "learn":
            learn[us.skill.slug] = us.skill.name
        elif us.kind == "teach":
            teach[us.skill.slug] = us.skill.name
        else:
            interest[us.skill.slug] = us.skill.name

    goal_slugs = {g.target_skill.slug for g in goals if g.status == "active" and g.target_skill}
    goal_texts = [f"{g.title} {g.description or ''}" for g in goals if g.status == "active"]

    return PeerSnapshot(
        branch=branch,
        learn_skills=learn,
        teach_skills=teach,
        interest_skills=interest,
        goal_skill_slugs=goal_slugs,
        goal_texts=goal_texts,
        availability_days=set(prefs.availability_days if prefs else []),
        availability_slots=set(prefs.availability_slots if prefs else []),
    )


def _connection_status_map(db: Session, user_id: UUID) -> dict[UUID, str]:
    status_map: dict[UUID, str] = {}
    conns = db.scalars(
        select(Connection).where(
            or_(Connection.user_low_id == user_id, Connection.user_high_id == user_id)
        )
    ).all()
    for c in conns:
        peer_id = c.user_high_id if c.user_low_id == user_id else c.user_low_id
        status_map[peer_id] = "connected"

    reqs = db.scalars(
        select(ConnectionRequest).where(
            ConnectionRequest.status == ConnectionRequestStatus.PENDING.value,
            or_(ConnectionRequest.sender_id == user_id, ConnectionRequest.receiver_id == user_id),
        )
    ).all()
    for r in reqs:
        if r.sender_id == user_id:
            status_map.setdefault(r.receiver_id, "outgoing_pending")
        else:
            status_map.setdefault(r.sender_id, "incoming_pending")
    return status_map


def _load_peer_cards(
    db: Session,
    current_user: User,
    candidates: list[User],
    *,
    include_compatibility: bool = True,
) -> list[PeerCardResponse]:
    if not candidates:
        return []
    candidate_ids = [u.id for u in candidates]
    all_ids = candidate_ids + [current_user.id]

    skills_rows = db.scalars(
        select(UserSkill).options(joinedload(UserSkill.skill)).where(UserSkill.user_id.in_(all_ids))
    ).all()
    goals_rows = db.scalars(
        select(LearningGoal)
        .options(joinedload(LearningGoal.target_skill))
        .where(LearningGoal.user_id.in_(all_ids))
    ).all()
    prefs_rows = db.scalars(
        select(PeerPreference).where(PeerPreference.user_id.in_(all_ids))
    ).all()

    skills_by_user: dict[UUID, list[UserSkill]] = {uid: [] for uid in all_ids}
    for us in skills_rows:
        skills_by_user[us.user_id].append(us)

    goals_by_user: dict[UUID, list[LearningGoal]] = {uid: [] for uid in all_ids}
    for g in goals_rows:
        goals_by_user[g.user_id].append(g)

    prefs_by_user: dict[UUID, PeerPreference] = {p.user_id: p for p in prefs_rows}
    status_map = _connection_status_map(db, current_user.id)

    me_snapshot = _build_snapshot(
        current_user.profile.branch,
        skills_by_user[current_user.id],
        goals_by_user[current_user.id],
        prefs_by_user.get(current_user.id),
    )

    cards: list[PeerCardResponse] = []
    for u in candidates:
        u_skills = skills_by_user[u.id]
        u_goals = [g for g in goals_by_user[u.id] if g.status == "active"]
        u_prefs = prefs_by_user.get(u.id)
        compat = None
        if include_compatibility:
            cand_snap = _build_snapshot(u.profile.branch, u_skills, u_goals, u_prefs)
            compat = compute_compatibility(me_snapshot, cand_snap)

        cards.append(
            PeerCardResponse(
                user_id=u.id,
                username=u.username,
                display_name=u.profile.display_name,
                role=u.role,
                bio=u.profile.bio,
                branch=u.profile.branch,
                institution=u.profile.institution,
                avatar_url=build_avatar_url(u.profile.avatar_key),
                mode=u_prefs.mode if u_prefs else "both",
                session_format=u_prefs.session_format if u_prefs else "any",
                availability_days=list(u_prefs.availability_days) if u_prefs else [],
                availability_slots=list(u_prefs.availability_slots) if u_prefs else [],
                open_to_connections=u_prefs.open_to_connections if u_prefs else True,
                skills=[_serialize_user_skill(s) for s in u_skills],
                goals=[_serialize_goal(g) for g in u_goals],
                connection_status=status_map.get(u.id, "none"),  # type: ignore[arg-type]
                compatibility=compat,
            )
        )
    return cards


# ---------- Skills ----------

@skills_router.get("", response_model=list[SkillResponse])
def list_skills(
    q: str | None = Query(default=None, max_length=60),
    db: Session = Depends(get_db),
) -> list[SkillResponse]:
    seed_default_skills(db)
    stmt = select(Skill).order_by(Skill.category, Skill.name)
    if q:
        pattern = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(Skill.name.ilike(pattern), Skill.slug.ilike(pattern), Skill.category.ilike(pattern)))
    return [SkillResponse.model_validate(s) for s in db.scalars(stmt).all()]


# ---------- My Skills, Goals & Preferences ----------

@discovery_router.get("/me/skills", response_model=list[UserSkillResponse])
def get_my_skills(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[UserSkillResponse]:
    rows = db.scalars(
        select(UserSkill).options(joinedload(UserSkill.skill)).where(UserSkill.user_id == user.id)
    ).all()
    return [_serialize_user_skill(r) for r in rows]


@discovery_router.put("/me/skills", response_model=list[UserSkillResponse])
def replace_my_skills(
    payload: ReplaceUserSkillsRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[UserSkillResponse]:
    requested_ids = {item.skill_id for item in payload.skills}
    if requested_ids:
        found = set(db.scalars(select(Skill.id).where(Skill.id.in_(requested_ids))).all())
        if len(found) != len(requested_ids):
            raise AppError("One or more skill IDs do not exist.", status_code=400, code="invalid_skill_id")

    db.execute(delete(UserSkill).where(UserSkill.user_id == user.id))
    seen: set[tuple[UUID, str]] = set()
    for item in payload.skills:
        key = (item.skill_id, item.kind)
        if key in seen:
            continue
        seen.add(key)
        db.add(
            UserSkill(
                user_id=user.id,
                skill_id=item.skill_id,
                kind=item.kind,
                proficiency=item.proficiency,
            )
        )
    db.commit()
    rows = db.scalars(
        select(UserSkill).options(joinedload(UserSkill.skill)).where(UserSkill.user_id == user.id)
    ).all()
    return [_serialize_user_skill(r) for r in rows]


@discovery_router.get("/me/goals", response_model=list[LearningGoalResponse])
def list_my_goals(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[LearningGoalResponse]:
    rows = db.scalars(
        select(LearningGoal)
        .options(joinedload(LearningGoal.target_skill))
        .where(LearningGoal.user_id == user.id)
        .order_by(LearningGoal.created_at.desc())
    ).all()
    return [_serialize_goal(g) for g in rows]


@discovery_router.post("/me/goals", response_model=LearningGoalResponse, status_code=status.HTTP_201_CREATED)
def create_my_goal(
    payload: LearningGoalCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LearningGoalResponse:
    if payload.target_skill_id and not db.get(Skill, payload.target_skill_id):
        raise AppError("Target skill not found.", status_code=400, code="invalid_skill_id")
    goal = LearningGoal(
        user_id=user.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        target_skill_id=payload.target_skill_id,
        status=payload.status,
    )
    db.add(goal)
    db.commit()
    goal = db.scalar(
        select(LearningGoal)
        .options(joinedload(LearningGoal.target_skill))
        .where(LearningGoal.id == goal.id)
    )
    assert goal is not None
    return _serialize_goal(goal)


@discovery_router.patch("/me/goals/{goal_id}", response_model=LearningGoalResponse)
def update_my_goal(
    goal_id: UUID,
    payload: LearningGoalUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LearningGoalResponse:
    goal = db.scalar(
        select(LearningGoal).where(LearningGoal.id == goal_id, LearningGoal.user_id == user.id)
    )
    if not goal:
        raise AppError("Learning goal not found.", status_code=404, code="goal_not_found")
    updates = payload.model_dump(exclude_unset=True)
    if "target_skill_id" in updates and updates["target_skill_id"] is not None:
        if not db.get(Skill, updates["target_skill_id"]):
            raise AppError("Target skill not found.", status_code=400, code="invalid_skill_id")
    for k, v in updates.items():
        setattr(goal, k, v.strip() if isinstance(v, str) else v)
    db.commit()
    goal = db.scalar(
        select(LearningGoal)
        .options(joinedload(LearningGoal.target_skill))
        .where(LearningGoal.id == goal.id)
    )
    assert goal is not None
    return _serialize_goal(goal)


@discovery_router.delete("/me/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_goal(
    goal_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    goal = db.scalar(
        select(LearningGoal).where(LearningGoal.id == goal_id, LearningGoal.user_id == user.id)
    )
    if not goal:
        raise AppError("Learning goal not found.", status_code=404, code="goal_not_found")
    db.delete(goal)
    db.commit()


@discovery_router.get("/me/preferences", response_model=PeerPreferenceResponse)
def get_my_preferences(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> PeerPreferenceResponse:
    prefs = _get_or_create_prefs(db, user.id)
    return PeerPreferenceResponse(
        mode=prefs.mode,
        session_format=prefs.session_format,
        availability_days=list(prefs.availability_days),
        availability_slots=list(prefs.availability_slots),
        timezone=prefs.timezone,
        open_to_connections=prefs.open_to_connections,
    )


@discovery_router.put("/me/preferences", response_model=PeerPreferenceResponse)
def update_my_preferences(
    payload: PeerPreferenceUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> PeerPreferenceResponse:
    prefs = _get_or_create_prefs(db, user.id)
    prefs.mode = payload.mode
    prefs.session_format = payload.session_format
    prefs.availability_days = sorted(set(payload.availability_days))
    prefs.availability_slots = sorted(set(payload.availability_slots))
    prefs.timezone = payload.timezone
    prefs.open_to_connections = payload.open_to_connections
    db.commit()
    db.refresh(prefs)
    return PeerPreferenceResponse(
        mode=prefs.mode,
        session_format=prefs.session_format,
        availability_days=list(prefs.availability_days),
        availability_slots=list(prefs.availability_slots),
        timezone=prefs.timezone,
        open_to_connections=prefs.open_to_connections,
    )


# ---------- Discovery Search & Recommendations ----------

def _discoverable_users(db: Session, current_user: User) -> list[User]:
    blocked = _blocked_user_ids(db, current_user.id)
    stmt = (
        select(User)
        .options(joinedload(User.profile))
        .where(
            User.id != current_user.id,
            User.status.in_([AccountStatus.ACTIVE.value, AccountStatus.PENDING_VERIFICATION.value]),
        )
    )
    users = db.scalars(stmt).all()
    return [
        u
        for u in users
        if u.id not in blocked
        and u.profile is not None
        and u.profile.privacy_profile_visibility != ProfileVisibility.PRIVATE.value
    ]


@discovery_router.get("/peers", response_model=PaginatedPeersResponse)
def search_peers(
    q: str | None = Query(default=None, max_length=80),
    skill: str | None = Query(default=None, max_length=80),
    kind: str | None = Query(default=None, pattern="^(learn|teach|interest)$"),
    goal: str | None = Query(default=None, max_length=80),
    branch: str | None = Query(default=None, max_length=80),
    mode: str | None = Query(default=None, pattern="^(learn|teach|both)$"),
    availability_day: str | None = Query(default=None, max_length=12),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedPeersResponse:
    candidates = _discoverable_users(db, current_user)
    cards = _load_peer_cards(db, current_user, candidates, include_compatibility=True)

    filtered: list[PeerCardResponse] = []
    q_low = q.strip().lower() if q else None
    skill_low = skill.strip().lower() if skill else None
    goal_low = goal.strip().lower() if goal else None
    branch_low = branch.strip().lower() if branch else None
    day_low = availability_day.strip().lower() if availability_day else None

    for card in cards:
        if q_low:
            haystack = " ".join(
                [
                    card.username,
                    card.display_name,
                    card.bio or "",
                    card.branch or "",
                    card.institution or "",
                    " ".join(s.name for s in card.skills),
                    " ".join(g.title for g in card.goals),
                ]
            ).lower()
            if q_low not in haystack:
                continue
        if skill_low:
            if not any(
                (skill_low in s.slug.lower() or skill_low in s.name.lower())
                and (kind is None or s.kind == kind)
                for s in card.skills
            ):
                continue
        elif kind:
            if not any(s.kind == kind for s in card.skills):
                continue
        if goal_low:
            if not any(
                goal_low in g.title.lower() or goal_low in (g.description or "").lower()
                for g in card.goals
            ):
                continue
        if branch_low and (card.branch or "").lower().find(branch_low) == -1:
            continue
        if mode and card.mode != mode and card.mode != "both":
            continue
        if day_low and day_low not in [d.lower() for d in card.availability_days]:
            continue
        filtered.append(card)

    filtered.sort(
        key=lambda c: (c.compatibility.total_score if c.compatibility else 0.0, c.display_name),
        reverse=True,
    )
    total = len(filtered)
    start = (page - 1) * page_size
    page_items = filtered[start : start + page_size]
    return PaginatedPeersResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@discovery_router.get("/recommendations", response_model=PaginatedPeersResponse)
def get_recommendations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedPeersResponse:
    dismissed_ids = set(
        db.scalars(
            select(MatchInteraction.target_user_id).where(
                MatchInteraction.user_id == current_user.id,
                MatchInteraction.action == "dismiss",
            )
        ).all()
    )
    candidates = [u for u in _discoverable_users(db, current_user) if u.id not in dismissed_ids]
    cards = _load_peer_cards(db, current_user, candidates, include_compatibility=True)
    eligible = [
        c for c in cards if c.open_to_connections and c.connection_status == "none"
    ]
    eligible.sort(
        key=lambda c: c.compatibility.total_score if c.compatibility else 0.0,
        reverse=True,
    )
    total = len(eligible)
    start = (page - 1) * page_size
    return PaginatedPeersResponse(
        items=eligible[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@discovery_router.post("/interactions", status_code=status.HTTP_201_CREATED)
def record_interaction(
    payload: MatchInteractionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    if payload.target_user_id == current_user.id:
        raise AppError("Cannot record interaction with yourself.", status_code=400, code="invalid_target")
    if _is_blocked_either_way(db, current_user.id, payload.target_user_id):
        raise AppError("User is not accessible.", status_code=403, code="user_blocked")
    db.add(
        MatchInteraction(
            user_id=current_user.id,
            target_user_id=payload.target_user_id,
            action=payload.action,
            score_snapshot=payload.score_snapshot,
        )
    )
    db.commit()
    return {"status": "recorded"}


# ---------- Connections ----------

@connections_router.post(
    "/requests",
    response_model=ConnectionRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_connection_request(
    payload: SendConnectionRequestBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConnectionRequestResponse:
    if payload.receiver_id == current_user.id:
        raise AppError("You cannot send a connection request to yourself.", status_code=400, code="self_request")

    receiver = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == payload.receiver_id)
    )
    if not receiver or receiver.status in (AccountStatus.DEACTIVATED.value, AccountStatus.SUSPENDED.value):
        raise AppError("User not found.", status_code=404, code="user_not_found")
    if _is_blocked_either_way(db, current_user.id, receiver.id):
        raise AppError("You cannot connect with this user.", status_code=403, code="user_blocked")
    if receiver.profile.privacy_profile_visibility == ProfileVisibility.PRIVATE.value:
        raise AppError("This user's profile is private.", status_code=403, code="profile_private")

    prefs = db.scalar(select(PeerPreference).where(PeerPreference.user_id == receiver.id))
    if prefs and not prefs.open_to_connections:
        raise AppError("This user is not accepting connection requests.", status_code=403, code="not_accepting_connections")

    low, high = _canonical_pair(current_user.id, receiver.id)
    if db.scalar(select(Connection.id).where(Connection.user_low_id == low, Connection.user_high_id == high)):
        raise AppError("You are already connected with this user.", status_code=409, code="already_connected")

    existing_pending = db.scalar(
        select(ConnectionRequest.id).where(
            ConnectionRequest.status == ConnectionRequestStatus.PENDING.value,
            or_(
                and_(ConnectionRequest.sender_id == current_user.id, ConnectionRequest.receiver_id == receiver.id),
                and_(ConnectionRequest.sender_id == receiver.id, ConnectionRequest.receiver_id == current_user.id),
            ),
        )
    )
    if existing_pending:
        raise AppError("A pending connection request already exists.", status_code=409, code="request_already_exists")

    req = ConnectionRequest(
        sender_id=current_user.id,
        receiver_id=receiver.id,
        message=payload.message.strip() if payload.message else None,
        status=ConnectionRequestStatus.PENDING.value,
    )
    db.add(req)
    db.add(MatchInteraction(user_id=current_user.id, target_user_id=receiver.id, action="request_sent"))
    db.commit()
    db.refresh(req)

    return ConnectionRequestResponse(
        id=req.id,
        sender=_mini_summary(current_user),
        receiver=_mini_summary(receiver),
        status=req.status,
        message=req.message,
        created_at=req.created_at,
        responded_at=req.responded_at,
    )


@connections_router.get("/requests", response_model=ConnectionRequestsListResponse)
def list_connection_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConnectionRequestsListResponse:
    reqs = db.scalars(
        select(ConnectionRequest)
        .where(
            ConnectionRequest.status == ConnectionRequestStatus.PENDING.value,
            or_(ConnectionRequest.sender_id == current_user.id, ConnectionRequest.receiver_id == current_user.id),
        )
        .order_by(ConnectionRequest.created_at.desc())
    ).all()
    if not reqs:
        return ConnectionRequestsListResponse(incoming=[], outgoing=[])

    user_ids = {r.sender_id for r in reqs} | {r.receiver_id for r in reqs}
    users = {
        u.id: u
        for u in db.scalars(select(User).options(joinedload(User.profile)).where(User.id.in_(user_ids))).all()
    }
    blocked = _blocked_user_ids(db, current_user.id)

    incoming: list[ConnectionRequestResponse] = []
    outgoing: list[ConnectionRequestResponse] = []
    for r in reqs:
        other_id = r.sender_id if r.receiver_id == current_user.id else r.receiver_id
        if other_id in blocked:
            continue
        item = ConnectionRequestResponse(
            id=r.id,
            sender=_mini_summary(users[r.sender_id]),
            receiver=_mini_summary(users[r.receiver_id]),
            status=r.status,
            message=r.message,
            created_at=r.created_at,
            responded_at=r.responded_at,
        )
        if r.receiver_id == current_user.id:
            incoming.append(item)
        else:
            outgoing.append(item)
    return ConnectionRequestsListResponse(incoming=incoming, outgoing=outgoing)


@connections_router.post("/requests/{request_id}/respond", response_model=ConnectionRequestResponse)
def respond_connection_request(
    request_id: UUID,
    payload: RespondConnectionRequestBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConnectionRequestResponse:
    req = db.scalar(
        select(ConnectionRequest).where(
            ConnectionRequest.id == request_id,
            ConnectionRequest.receiver_id == current_user.id,
        )
    )
    if not req:
        raise AppError("Connection request not found.", status_code=404, code="request_not_found")
    if req.status != ConnectionRequestStatus.PENDING.value:
        raise AppError("Connection request is no longer pending.", status_code=409, code="request_not_pending")
    if _is_blocked_either_way(db, current_user.id, req.sender_id):
        raise AppError("Cannot respond to a blocked user's request.", status_code=403, code="user_blocked")

    now = datetime.now(timezone.utc)
    req.responded_at = now
    if payload.decision == "accept":
        req.status = ConnectionRequestStatus.ACCEPTED.value
        low, high = _canonical_pair(req.sender_id, req.receiver_id)
        if not db.scalar(select(Connection.id).where(Connection.user_low_id == low, Connection.user_high_id == high)):
            db.add(Connection(user_low_id=low, user_high_id=high))
        db.add(MatchInteraction(user_id=current_user.id, target_user_id=req.sender_id, action="accepted"))
    else:
        req.status = ConnectionRequestStatus.REJECTED.value
        db.add(MatchInteraction(user_id=current_user.id, target_user_id=req.sender_id, action="rejected"))

    db.commit()
    sender = db.scalar(select(User).options(joinedload(User.profile)).where(User.id == req.sender_id))
    assert sender is not None
    return ConnectionRequestResponse(
        id=req.id,
        sender=_mini_summary(sender),
        receiver=_mini_summary(current_user),
        status=req.status,
        message=req.message,
        created_at=req.created_at,
        responded_at=req.responded_at,
    )


@connections_router.delete("/requests/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_connection_request(
    request_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    req = db.scalar(
        select(ConnectionRequest).where(
            ConnectionRequest.id == request_id,
            ConnectionRequest.sender_id == current_user.id,
            ConnectionRequest.status == ConnectionRequestStatus.PENDING.value,
        )
    )
    if not req:
        raise AppError("Pending request not found.", status_code=404, code="request_not_found")
    req.status = ConnectionRequestStatus.CANCELLED.value
    req.responded_at = datetime.now(timezone.utc)
    db.commit()


@connections_router.get("", response_model=list[ConnectionResponse])
def list_connections(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ConnectionResponse]:
    conns = db.scalars(
        select(Connection)
        .where(or_(Connection.user_low_id == current_user.id, Connection.user_high_id == current_user.id))
        .order_by(Connection.created_at.desc())
    ).all()
    if not conns:
        return []
    peer_ids = [c.user_high_id if c.user_low_id == current_user.id else c.user_low_id for c in conns]
    users = {
        u.id: u
        for u in db.scalars(select(User).options(joinedload(User.profile)).where(User.id.in_(peer_ids))).all()
    }
    return [
        ConnectionResponse(id=c.id, peer=_mini_summary(users[pid]), connected_at=c.created_at)
        for c, pid in zip(conns, peer_ids)
        if pid in users
    ]


@connections_router.delete("/{peer_user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_connection(
    peer_user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    low, high = _canonical_pair(current_user.id, peer_user_id)
    conn = db.scalar(select(Connection).where(Connection.user_low_id == low, Connection.user_high_id == high))
    if not conn:
        raise AppError("Connection not found.", status_code=404, code="connection_not_found")
    db.delete(conn)
    db.commit()


# ---------- Safety: Blocks & Reports ----------

@safety_router.get("/blocks", response_model=list[BlockResponse])
def list_blocks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[BlockResponse]:
    rows = db.scalars(
        select(Block).where(Block.blocker_id == current_user.id).order_by(Block.created_at.desc())
    ).all()
    if not rows:
        return []
    ids = [b.blocked_id for b in rows]
    users = {
        u.id: u
        for u in db.scalars(select(User).options(joinedload(User.profile)).where(User.id.in_(ids))).all()
    }
    return [
        BlockResponse(
            id=b.id,
            blocked_user=_mini_summary(users[b.blocked_id]),
            reason=b.reason,
            created_at=b.created_at,
        )
        for b in rows
        if b.blocked_id in users
    ]


@safety_router.post("/blocks", response_model=BlockResponse, status_code=status.HTTP_201_CREATED)
def block_user(
    payload: BlockUserRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BlockResponse:
    if payload.blocked_user_id == current_user.id:
        raise AppError("You cannot block yourself.", status_code=400, code="self_block")
    target = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == payload.blocked_user_id)
    )
    if not target:
        raise AppError("User not found.", status_code=404, code="user_not_found")

    existing = db.scalar(
        select(Block).where(Block.blocker_id == current_user.id, Block.blocked_id == target.id)
    )
    if not existing:
        existing = Block(
            blocker_id=current_user.id,
            blocked_id=target.id,
            reason=payload.reason.strip() if payload.reason else None,
        )
        db.add(existing)

    # Remove any existing connection and cancel pending requests between the pair
    low, high = _canonical_pair(current_user.id, target.id)
    db.execute(delete(Connection).where(Connection.user_low_id == low, Connection.user_high_id == high))
    pending = db.scalars(
        select(ConnectionRequest).where(
            ConnectionRequest.status == ConnectionRequestStatus.PENDING.value,
            or_(
                and_(ConnectionRequest.sender_id == current_user.id, ConnectionRequest.receiver_id == target.id),
                and_(ConnectionRequest.sender_id == target.id, ConnectionRequest.receiver_id == current_user.id),
            ),
        )
    ).all()
    now = datetime.now(timezone.utc)
    for r in pending:
        r.status = ConnectionRequestStatus.CANCELLED.value
        r.responded_at = now

    db.commit()
    db.refresh(existing)
    return BlockResponse(
        id=existing.id,
        blocked_user=_mini_summary(target),
        reason=existing.reason,
        created_at=existing.created_at,
    )


@safety_router.delete("/blocks/{blocked_user_id}", status_code=status.HTTP_204_NO_CONTENT)
def unblock_user(
    blocked_user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    block = db.scalar(
        select(Block).where(Block.blocker_id == current_user.id, Block.blocked_id == blocked_user_id)
    )
    if not block:
        raise AppError("Block record not found.", status_code=404, code="block_not_found")
    db.delete(block)
    db.commit()


@safety_router.post("/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
def report_user(
    payload: ReportUserRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportResponse:
    if payload.reported_user_id == current_user.id:
        raise AppError("You cannot report yourself.", status_code=400, code="self_report")
    target = db.get(User, payload.reported_user_id)
    if not target:
        raise AppError("User not found.", status_code=404, code="user_not_found")
    report = UserReport(
        reporter_id=current_user.id,
        reported_id=target.id,
        reason=payload.reason.strip(),
        details=payload.details.strip() if payload.details else None,
        status="open",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return ReportResponse(
        id=report.id,
        reported_user_id=report.reported_id,
        reason=report.reason,
        status=report.status,
        created_at=report.created_at,
    )
