import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.storage import build_avatar_url
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.rooms.livekit import mint_livekit_token, verify_livekit_webhook
from app.modules.rooms.models import (
    ParticipantRole,
    ParticipantStatus,
    RoomInvitation,
    RoomMessage,
    RoomParticipant,
    RoomSession,
    RoomStatus,
    RoomVisibility,
    StudyRoom,
)
from app.modules.rooms.schemas import (
    CreateInvitationRequest,
    CreateRoomRequest,
    InvitationResponse,
    LiveKitTokenResponse,
    ParticipantActionRequest,
    PomodoroActionRequest,
    RespondInvitationRequest,
    RoomHistoryResponse,
    RoomMessageCreateRequest,
    RoomMessageResponse,
    RoomParticipantResponse,
    RoomResponse,
    RoomSessionHistoryResponse,
    UpdateRoomRequest,
)

router = APIRouter(prefix="/rooms", tags=["Virtual Study Rooms"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _slugify(title: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48] or "study-room"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def _active_participants(db: Session, room_id: UUID) -> list[RoomParticipant]:
    return list(
        db.scalars(
            select(RoomParticipant).where(
                RoomParticipant.room_id == room_id,
                RoomParticipant.status.in_([ParticipantStatus.JOINED.value, ParticipantStatus.MUTED.value]),
            )
        ).all()
    )


def _serialize_room(
    db: Session,
    room: StudyRoom,
    viewer: User,
    *,
    include_participants: bool = False,
) -> RoomResponse:
    host = db.scalar(select(User).options(joinedload(User.profile)).where(User.id == room.host_id))
    parts = list(db.scalars(select(RoomParticipant).where(RoomParticipant.room_id == room.id)).all())
    active_parts = [
        p for p in parts if p.status in (ParticipantStatus.JOINED.value, ParticipantStatus.MUTED.value)
    ]
    mine = next((p for p in parts if p.user_id == viewer.id), None)

    part_responses: list[RoomParticipantResponse] = []
    if include_participants and parts:
        uids = [p.user_id for p in parts]
        users = {
            u.id: u
            for u in db.scalars(select(User).options(joinedload(User.profile)).where(User.id.in_(uids))).all()
        }
        part_responses = [
            RoomParticipantResponse(
                user_id=p.user_id,
                username=users[p.user_id].username,
                display_name=users[p.user_id].profile.display_name,
                avatar_url=build_avatar_url(users[p.user_id].profile.avatar_key),
                role=p.role,
                status=p.status,
                joined_at=p.joined_at,
                left_at=p.left_at,
                total_seconds=p.total_seconds,
            )
            for p in parts
            if p.user_id in users
        ]

    return RoomResponse(
        id=room.id,
        slug=room.slug,
        livekit_room_name=room.livekit_room_name,
        title=room.title,
        description=room.description,
        topic=room.topic,
        visibility=room.visibility,
        status=room.status,
        host_id=room.host_id,
        host_display_name=host.profile.display_name if host and host.profile else "Host",
        capacity=room.capacity,
        active_count=len(active_parts),
        pomodoro_phase=room.pomodoro_phase,
        pomodoro_duration_seconds=room.pomodoro_duration_seconds,
        pomodoro_ends_at=room.pomodoro_ends_at,
        started_at=room.started_at,
        ended_at=room.ended_at,
        is_joined=bool(mine and mine.status in (ParticipantStatus.JOINED.value, ParticipantStatus.MUTED.value)),
        my_role=mine.role if mine else None,
        participants=part_responses,
    )


def _has_private_access(db: Session, room: StudyRoom, user_id: UUID) -> bool:
    if room.visibility == RoomVisibility.PUBLIC.value or room.host_id == user_id:
        return True
    part = db.scalar(
        select(RoomParticipant).where(
            RoomParticipant.room_id == room.id,
            RoomParticipant.user_id == user_id,
            RoomParticipant.status != ParticipantStatus.KICKED.value,
        )
    )
    if part:
        return True
    invite = db.scalar(
        select(RoomInvitation).where(
            RoomInvitation.room_id == room.id,
            RoomInvitation.invitee_id == user_id,
            RoomInvitation.status == "accepted",
        )
    )
    return invite is not None


def _require_host_or_cohost(db: Session, room: StudyRoom, user_id: UUID) -> None:
    if room.host_id == user_id:
        return
    part = db.scalar(
        select(RoomParticipant).where(
            RoomParticipant.room_id == room.id,
            RoomParticipant.user_id == user_id,
            RoomParticipant.role.in_([ParticipantRole.HOST.value, ParticipantRole.CO_HOST.value]),
            RoomParticipant.status == ParticipantStatus.JOINED.value,
        )
    )
    if not part:
        raise AppError("Host or co-host permission required.", status_code=403, code="forbidden")


def _update_peak_participants(db: Session, room_id: UUID) -> None:
    open_sess = db.scalar(
        select(RoomSession)
        .where(RoomSession.room_id == room_id, RoomSession.ended_at.is_(None))
        .order_by(RoomSession.started_at.desc())
        .limit(1)
    )
    if open_sess:
        count = len(_active_participants(db, room_id))
        if count > open_sess.peak_participants:
            open_sess.peak_participants = count


# ---------- Room CRUD & Discovery ----------

@router.get("", response_model=list[RoomResponse])
def list_rooms(
    q: str | None = Query(default=None, max_length=80),
    topic: str | None = Query(default=None, max_length=80),
    status_filter: str | None = Query(default=None, alias="status", pattern="^(active|ended)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[RoomResponse]:
    joined_ids = list(
        db.scalars(
            select(RoomParticipant.room_id).where(RoomParticipant.user_id == current_user.id)
        ).all()
    )
    invited_ids = list(
        db.scalars(
            select(RoomInvitation.room_id).where(RoomInvitation.invitee_id == current_user.id)
        ).all()
    )
    visible_ids = set(joined_ids) | set(invited_ids)
    stmt = select(StudyRoom).where(
        or_(
            StudyRoom.visibility == RoomVisibility.PUBLIC.value,
            StudyRoom.host_id == current_user.id,
            StudyRoom.id.in_(visible_ids) if visible_ids else False,
        )
    )
    if status_filter:
        stmt = stmt.where(StudyRoom.status == status_filter)
    if topic:
        stmt = stmt.where(StudyRoom.topic.ilike(f"%{topic.strip()}%"))
    if q:
        pat = f"%{q.strip()}%"
        stmt = stmt.where(or_(StudyRoom.title.ilike(pat), StudyRoom.description.ilike(pat), StudyRoom.topic.ilike(pat)))

    rooms = db.scalars(stmt.order_by(StudyRoom.created_at.desc()).limit(50)).all()
    return [_serialize_room(db, r, current_user) for r in rooms]


@router.post("", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: CreateRoomRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    slug = _slugify(payload.title)
    now = _utcnow()
    room = StudyRoom(
        slug=slug,
        livekit_room_name=f"zenex-{slug}",
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        topic=payload.topic.strip() if payload.topic else None,
        visibility=payload.visibility,
        status=RoomStatus.ACTIVE.value,
        host_id=current_user.id,
        capacity=payload.capacity,
        started_at=now,
    )
    db.add(room)
    db.flush()
    db.add(
        RoomParticipant(
            room_id=room.id,
            user_id=current_user.id,
            role=ParticipantRole.HOST.value,
            status=ParticipantStatus.JOINED.value,
            joined_at=now,
        )
    )
    db.add(RoomSession(room_id=room.id, started_at=now, peak_participants=1))
    db.commit()
    db.refresh(room)
    return _serialize_room(db, room, current_user, include_participants=True)


@router.get("/{room_id}", response_model=RoomResponse)
def get_room(
    room_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    if not _has_private_access(db, room, current_user.id):
        raise AppError("This study room is private.", status_code=403, code="room_private")
    return _serialize_room(db, room, current_user, include_participants=True)


@router.patch("/{room_id}", response_model=RoomResponse)
def update_room(
    room_id: UUID,
    payload: UpdateRoomRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    if room.host_id != current_user.id:
        raise AppError("Only the host can update this room.", status_code=403, code="forbidden")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(room, k, v.strip() if isinstance(v, str) else v)
    db.commit()
    db.refresh(room)
    return _serialize_room(db, room, current_user, include_participants=True)


@router.delete("/{room_id}", response_model=RoomResponse)
def terminate_room(
    room_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    if room.host_id != current_user.id:
        raise AppError("Only the host can end this room.", status_code=403, code="forbidden")
    now = _utcnow()
    room.status = RoomStatus.ENDED.value
    room.ended_at = now
    room.pomodoro_phase = "idle"
    room.pomodoro_ends_at = None

    for p in _active_participants(db, room.id):
        p.total_seconds += max(0, int((now - _aware(p.joined_at)).total_seconds()))
        p.status = ParticipantStatus.LEFT.value
        p.left_at = now

    open_sess = db.scalar(
        select(RoomSession)
        .where(RoomSession.room_id == room.id, RoomSession.ended_at.is_(None))
        .order_by(RoomSession.started_at.desc())
        .limit(1)
    )
    if open_sess:
        open_sess.ended_at = now

    db.commit()
    db.refresh(room)
    return _serialize_room(db, room, current_user, include_participants=True)


@router.post("/{room_id}/reopen", response_model=RoomResponse)
def reopen_room(
    room_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    if room.host_id != current_user.id:
        raise AppError("Only the host can reopen this room.", status_code=403, code="forbidden")
    now = _utcnow()
    room.status = RoomStatus.ACTIVE.value
    room.ended_at = None
    db.add(RoomSession(room_id=room.id, started_at=now, peak_participants=1))
    host_part = db.scalar(
        select(RoomParticipant).where(
            RoomParticipant.room_id == room.id, RoomParticipant.user_id == current_user.id
        )
    )
    if host_part:
        host_part.status = ParticipantStatus.JOINED.value
        host_part.joined_at = now
        host_part.left_at = None
    db.commit()
    db.refresh(room)
    return _serialize_room(db, room, current_user, include_participants=True)


# ---------- Join, Leave & LiveKit Token ----------

@router.post("/{room_id}/join", response_model=RoomResponse)
def join_room(
    room_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    if room.status != RoomStatus.ACTIVE.value:
        raise AppError("This study room has ended.", status_code=409, code="room_ended")
    if not _has_private_access(db, room, current_user.id):
        raise AppError("You need an invitation to join this private room.", status_code=403, code="room_private")

    existing = db.scalar(
        select(RoomParticipant).where(
            RoomParticipant.room_id == room.id, RoomParticipant.user_id == current_user.id
        )
    )
    if existing and existing.status == ParticipantStatus.KICKED.value:
        raise AppError("You were removed from this room by the host.", status_code=403, code="kicked")

    active_count = len(_active_participants(db, room.id))
    already_active = bool(
        existing and existing.status in (ParticipantStatus.JOINED.value, ParticipantStatus.MUTED.value)
    )
    if not already_active and active_count >= room.capacity:
        raise AppError("This room has reached capacity.", status_code=409, code="room_full")

    now = _utcnow()
    if existing:
        if not already_active:
            existing.status = ParticipantStatus.JOINED.value
            existing.joined_at = now
            existing.left_at = None
    else:
        role = ParticipantRole.HOST.value if room.host_id == current_user.id else ParticipantRole.PARTICIPANT.value
        db.add(
            RoomParticipant(
                room_id=room.id,
                user_id=current_user.id,
                role=role,
                status=ParticipantStatus.JOINED.value,
                joined_at=now,
            )
        )
    db.flush()
    _update_peak_participants(db, room.id)
    db.commit()
    return _serialize_room(db, room, current_user, include_participants=True)


@router.post("/{room_id}/leave", response_model=RoomResponse)
def leave_room(
    room_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    part = db.scalar(
        select(RoomParticipant).where(
            RoomParticipant.room_id == room.id, RoomParticipant.user_id == current_user.id
        )
    )
    if part and part.status in (ParticipantStatus.JOINED.value, ParticipantStatus.MUTED.value):
        now = _utcnow()
        part.total_seconds += max(0, int((now - _aware(part.joined_at)).total_seconds()))
        part.status = ParticipantStatus.LEFT.value
        part.left_at = now
        db.commit()
    return _serialize_room(db, room, current_user, include_participants=True)


@router.post("/{room_id}/token", response_model=LiveKitTokenResponse)
def get_livekit_token(
    room_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LiveKitTokenResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    if room.status != RoomStatus.ACTIVE.value:
        raise AppError("Room is not active.", status_code=409, code="room_ended")

    part = db.scalar(
        select(RoomParticipant).where(
            RoomParticipant.room_id == room.id,
            RoomParticipant.user_id == current_user.id,
            RoomParticipant.status.in_([ParticipantStatus.JOINED.value, ParticipantStatus.MUTED.value]),
        )
    )
    if not part:
        raise AppError("Join the room before requesting a LiveKit token.", status_code=403, code="not_joined")

    is_host = part.role in (ParticipantRole.HOST.value, ParticipantRole.CO_HOST.value)
    can_publish = part.status != ParticipantStatus.MUTED.value
    token = mint_livekit_token(
        room_name=room.livekit_room_name,
        identity=str(current_user.id),
        display_name=current_user.profile.display_name,
        is_host=is_host,
        can_publish=can_publish,
    )
    return LiveKitTokenResponse(
        token=token,
        url=settings.livekit_url,
        room_name=room.livekit_room_name,
        identity=str(current_user.id),
        role=part.role,
    )


# ---------- Invitations & Join Requests ----------

@router.post("/{room_id}/invitations", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
def create_invitation(
    room_id: UUID,
    payload: CreateInvitationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InvitationResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")

    if payload.kind == "invite":
        _require_host_or_cohost(db, room, current_user.id)
        if not payload.invitee_id:
            raise AppError("invitee_id is required for invitations.", status_code=400, code="missing_invitee")
        invitee_id = payload.invitee_id
    else:
        invitee_id = current_user.id

    inv = RoomInvitation(
        room_id=room.id,
        inviter_id=current_user.id,
        invitee_id=invitee_id,
        kind=payload.kind,
        status="pending",
        message=payload.message.strip() if payload.message else None,
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return InvitationResponse.model_validate(inv, from_attributes=True)


@router.get("/{room_id}/invitations", response_model=list[InvitationResponse])
def list_invitations(
    room_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[InvitationResponse]:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    _require_host_or_cohost(db, room, current_user.id)
    rows = db.scalars(
        select(RoomInvitation)
        .where(RoomInvitation.room_id == room.id)
        .order_by(RoomInvitation.created_at.desc())
    ).all()
    return [InvitationResponse.model_validate(r, from_attributes=True) for r in rows]


@router.post("/{room_id}/invitations/{invite_id}/respond", response_model=InvitationResponse)
def respond_invitation(
    room_id: UUID,
    invite_id: UUID,
    payload: RespondInvitationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InvitationResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    inv = db.scalar(
        select(RoomInvitation).where(RoomInvitation.id == invite_id, RoomInvitation.room_id == room.id)
    )
    if not inv:
        raise AppError("Invitation not found.", status_code=404, code="invitation_not_found")
    if inv.kind == "invite" and inv.invitee_id != current_user.id:
        raise AppError("Only the invitee can respond.", status_code=403, code="forbidden")
    if inv.kind == "join_request":
        _require_host_or_cohost(db, room, current_user.id)

    inv.status = "accepted" if payload.decision == "accept" else "rejected"
    inv.responded_at = _utcnow()
    db.commit()
    db.refresh(inv)
    return InvitationResponse.model_validate(inv, from_attributes=True)


# ---------- Participant Management & Pomodoro ----------

@router.post("/{room_id}/participants/{target_user_id}/action", response_model=RoomResponse)
def participant_action(
    room_id: UUID,
    target_user_id: UUID,
    payload: ParticipantActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    _require_host_or_cohost(db, room, current_user.id)
    if target_user_id == room.host_id:
        raise AppError("Cannot perform moderation actions on the room host.", status_code=400, code="cannot_target_host")

    part = db.scalar(
        select(RoomParticipant).where(
            RoomParticipant.room_id == room.id, RoomParticipant.user_id == target_user_id
        )
    )
    if not part:
        raise AppError("Participant not found.", status_code=404, code="participant_not_found")

    now = _utcnow()
    if payload.action == "promote":
        part.role = ParticipantRole.CO_HOST.value
    elif payload.action == "demote":
        part.role = ParticipantRole.PARTICIPANT.value
    elif payload.action == "mute":
        part.status = ParticipantStatus.MUTED.value
    elif payload.action == "kick":
        if part.status in (ParticipantStatus.JOINED.value, ParticipantStatus.MUTED.value):
            part.total_seconds += max(0, int((now - _aware(part.joined_at)).total_seconds()))
        part.status = ParticipantStatus.KICKED.value
        part.left_at = now

    db.commit()
    return _serialize_room(db, room, current_user, include_participants=True)


@router.post("/{room_id}/pomodoro", response_model=RoomResponse)
def control_pomodoro(
    room_id: UUID,
    payload: PomodoroActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    _require_host_or_cohost(db, room, current_user.id)

    now = _utcnow()
    if payload.action == "start_focus":
        dur = (payload.duration_minutes or 25) * 60
        room.pomodoro_phase = "focus"
        room.pomodoro_duration_seconds = dur
        room.pomodoro_ends_at = now + timedelta(seconds=dur)
    elif payload.action == "start_break":
        dur = (payload.duration_minutes or 5) * 60
        room.pomodoro_phase = "break"
        room.pomodoro_duration_seconds = dur
        room.pomodoro_ends_at = now + timedelta(seconds=dur)
    else:
        room.pomodoro_phase = "idle"
        room.pomodoro_ends_at = None

    db.commit()
    db.refresh(room)
    return _serialize_room(db, room, current_user, include_participants=True)


# ---------- Room Chat & History ----------

@router.get("/{room_id}/messages", response_model=list[RoomMessageResponse])
def list_room_messages(
    room_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[RoomMessageResponse]:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    if not _has_private_access(db, room, current_user.id):
        raise AppError("Access denied.", status_code=403, code="room_private")

    rows = db.scalars(
        select(RoomMessage).where(RoomMessage.room_id == room.id).order_by(RoomMessage.created_at.asc()).limit(100)
    ).all()
    if not rows:
        return []
    sender_ids = {m.sender_id for m in rows}
    users = {
        u.id: u
        for u in db.scalars(select(User).options(joinedload(User.profile)).where(User.id.in_(sender_ids))).all()
    }
    return [
        RoomMessageResponse(
            id=m.id,
            room_id=m.room_id,
            sender_id=m.sender_id,
            sender_username=users[m.sender_id].username,
            sender_display_name=users[m.sender_id].profile.display_name,
            content=m.content,
            created_at=m.created_at,
        )
        for m in rows
        if m.sender_id in users
    ]


@router.post("/{room_id}/messages", response_model=RoomMessageResponse, status_code=status.HTTP_201_CREATED)
def post_room_message(
    room_id: UUID,
    payload: RoomMessageCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomMessageResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    if not _has_private_access(db, room, current_user.id):
        raise AppError("Access denied.", status_code=403, code="room_private")
    msg = RoomMessage(room_id=room.id, sender_id=current_user.id, content=payload.content.strip())
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return RoomMessageResponse(
        id=msg.id,
        room_id=msg.room_id,
        sender_id=msg.sender_id,
        sender_username=current_user.username,
        sender_display_name=current_user.profile.display_name,
        content=msg.content,
        created_at=msg.created_at,
    )


@router.get("/{room_id}/history", response_model=RoomHistoryResponse)
def get_room_history(
    room_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomHistoryResponse:
    room = db.get(StudyRoom, room_id)
    if not room:
        raise AppError("Study room not found.", status_code=404, code="room_not_found")
    if not _has_private_access(db, room, current_user.id):
        raise AppError("Access denied.", status_code=403, code="room_private")
    sessions = db.scalars(
        select(RoomSession).where(RoomSession.room_id == room.id).order_by(RoomSession.started_at.desc())
    ).all()
    detail = _serialize_room(db, room, current_user, include_participants=True)
    return RoomHistoryResponse(
        sessions=[
            RoomSessionHistoryResponse(
                id=s.id,
                started_at=s.started_at,
                ended_at=s.ended_at,
                peak_participants=s.peak_participants,
                webhook_event_count=s.webhook_event_count,
            )
            for s in sessions
        ],
        attendance=detail.participants,
    )


# ---------- LiveKit Webhook Receiver ----------

@router.post("/webhooks/livekit", status_code=status.HTTP_200_OK)
async def livekit_webhook(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    raw_body = await request.body()
    verify_livekit_webhook(raw_body, request.headers.get("Authorization"))

    try:
        event = json.loads(raw_body.decode("utf-8"))
    except json.JSONDecodeError:
        raise AppError("Invalid JSON webhook body.", status_code=400, code="invalid_json")

    event_type = event.get("event")
    lk_room_name = (event.get("room") or {}).get("name")
    identity = (event.get("participant") or {}).get("identity")
    if not lk_room_name:
        return {"status": "ignored"}

    room = db.scalar(select(StudyRoom).where(StudyRoom.livekit_room_name == lk_room_name))
    if not room:
        return {"status": "ignored"}

    now = _utcnow()
    open_sess = db.scalar(
        select(RoomSession)
        .where(RoomSession.room_id == room.id, RoomSession.ended_at.is_(None))
        .order_by(RoomSession.started_at.desc())
        .limit(1)
    )
    if open_sess:
        open_sess.webhook_event_count += 1

    if event_type == "participant_left" and identity:
        try:
            uid = UUID(str(identity))
            part = db.scalar(
                select(RoomParticipant).where(RoomParticipant.room_id == room.id, RoomParticipant.user_id == uid)
            )
            if part and part.status in (ParticipantStatus.JOINED.value, ParticipantStatus.MUTED.value):
                part.total_seconds += max(0, int((now - _aware(part.joined_at)).total_seconds()))
                part.status = ParticipantStatus.LEFT.value
                part.left_at = now
        except ValueError:
            pass
    elif event_type == "room_finished":
        room.status = RoomStatus.ENDED.value
        room.ended_at = now
        if open_sess:
            open_sess.ended_at = now

    db.commit()
    return {"status": "processed", "event": str(event_type)}
