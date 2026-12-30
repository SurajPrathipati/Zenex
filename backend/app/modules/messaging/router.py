import json
from datetime import datetime, timezone
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, File, Query, UploadFile, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.core.storage import (
    build_avatar_url,
    resolve_local_attachment_path,
    save_attachment,
)
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import AccountStatus, User, UserSession
from app.modules.discovery.router import _is_blocked_either_way
from app.modules.messaging.hub import hub
from app.modules.messaging.models import (
    Conversation,
    ConversationKind,
    ConversationMember,
    MemberRole,
    Message,
    MessageAttachment,
    Notification,
)
from app.modules.messaging.schemas import (
    AttachmentResponse,
    ConversationResponse,
    DirectConversationCreateRequest,
    EditMessageRequest,
    GroupConversationCreateRequest,
    MemberSummaryResponse,
    MessageResponse,
    NotificationResponse,
    PaginatedMessagesResponse,
    ReadReceiptRequest,
    SendMessageRequest,
)

router = APIRouter(prefix="/messaging", tags=["Messaging"])


def _direct_pair_key(a: UUID, b: UUID) -> str:
    lo, hi = sorted((str(a), str(b)))
    return f"{lo}:{hi}"


def _require_member(db: Session, conversation_id: UUID, user_id: UUID) -> ConversationMember:
    member = db.scalar(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == user_id,
        )
    )
    if not member:
        raise AppError("You are not a member of this conversation.", status_code=403, code="not_a_member")
    return member


def _member_user_ids(db: Session, conversation_id: UUID) -> list[UUID]:
    return list(
        db.scalars(
            select(ConversationMember.user_id).where(ConversationMember.conversation_id == conversation_id)
        ).all()
    )


def _serialize_attachment(att: MessageAttachment) -> AttachmentResponse:
    return AttachmentResponse(
        id=att.id,
        filename=att.filename,
        content_type=att.content_type,
        size_bytes=att.size_bytes,
        url=f"{settings.api_v1_prefix}/messaging/attachments/{att.id}",
    )


def _serialize_message(msg: Message, sender: User) -> MessageResponse:
    is_deleted = msg.deleted_at is not None
    return MessageResponse(
        id=msg.id,
        conversation_id=msg.conversation_id,
        sender_id=msg.sender_id,
        sender_username=sender.username,
        sender_display_name=sender.profile.display_name if sender.profile else sender.username,
        client_message_id=msg.client_message_id,
        content="" if is_deleted else msg.content,
        is_deleted=is_deleted,
        edited_at=msg.edited_at,
        deleted_at=msg.deleted_at,
        created_at=msg.created_at,
        attachments=[] if is_deleted else [_serialize_attachment(a) for a in msg.attachments],
    )


def _serialize_conversation(db: Session, conv: Conversation, viewer_id: UUID) -> ConversationResponse:
    members_rows = db.scalars(
        select(ConversationMember).where(ConversationMember.conversation_id == conv.id)
    ).all()
    member_ids = [m.user_id for m in members_rows]
    users = {
        u.id: u
        for u in db.scalars(
            select(User).options(joinedload(User.profile)).where(User.id.in_(member_ids))
        ).all()
    }
    viewer_member = next((m for m in members_rows if m.user_id == viewer_id), None)

    last_msg = db.scalar(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at.desc())
        .limit(1)
    )
    preview = None
    if last_msg:
        preview = "Message deleted" if last_msg.deleted_at else (last_msg.content[:80] or "Attachment")

    unread = 0
    if viewer_member:
        unread_q = select(Message.id).where(
            Message.conversation_id == conv.id,
            Message.sender_id != viewer_id,
            Message.deleted_at.is_(None),
        )
        if viewer_member.last_read_at is not None:
            unread_q = unread_q.where(Message.created_at > viewer_member.last_read_at)
        unread = len(db.scalars(unread_q).all())

    return ConversationResponse(
        id=conv.id,
        kind=conv.kind,
        title=conv.title,
        last_message_at=conv.last_message_at,
        last_message_preview=preview,
        unread_count=unread,
        created_at=conv.created_at,
        members=[
            MemberSummaryResponse(
                user_id=m.user_id,
                username=users[m.user_id].username,
                display_name=users[m.user_id].profile.display_name,
                avatar_url=build_avatar_url(users[m.user_id].profile.avatar_key),
                role=m.role,
                is_online=hub.is_online(m.user_id),
                last_read_message_id=m.last_read_message_id,
                last_read_at=m.last_read_at,
            )
            for m in members_rows
            if m.user_id in users
        ],
    )


def _persist_message(
    db: Session,
    *,
    conversation_id: UUID,
    sender: User,
    content: str,
    client_message_id: str | None = None,
    attachment_ids: list[UUID] | None = None,
) -> tuple[MessageResponse, list[UUID], bool]:
    """Persist message BEFORE returning/broadcasting. Deduplicates via client_message_id."""
    _require_member(db, conversation_id, sender.id)
    cleaned = content.strip()
    att_ids = attachment_ids or []
    if not cleaned and not att_ids:
        raise AppError("Message must contain text or an attachment.", status_code=400, code="empty_message")

    # Idempotency check
    if client_message_id:
        existing = db.scalar(
            select(Message)
            .options(joinedload(Message.attachments))
            .where(
                Message.conversation_id == conversation_id,
                Message.sender_id == sender.id,
                Message.client_message_id == client_message_id,
            )
        )
        if existing:
            return _serialize_message(existing, sender), _member_user_ids(db, conversation_id), True

    # For direct messages, enforce mutual block check
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise AppError("Conversation not found.", status_code=404, code="conversation_not_found")
    recipient_ids = _member_user_ids(db, conversation_id)
    if conv.kind == ConversationKind.DIRECT.value:
        for uid in recipient_ids:
            if uid != sender.id and _is_blocked_either_way(db, sender.id, uid):
                raise AppError("You cannot message this user.", status_code=403, code="user_blocked")

    now = datetime.now(timezone.utc)
    msg = Message(
        conversation_id=conversation_id,
        sender_id=sender.id,
        client_message_id=client_message_id,
        content=cleaned,
        created_at=now,
    )
    db.add(msg)
    db.flush()

    if att_ids:
        atts = db.scalars(
            select(MessageAttachment).where(
                MessageAttachment.id.in_(att_ids),
                MessageAttachment.conversation_id == conversation_id,
                MessageAttachment.uploader_id == sender.id,
                MessageAttachment.message_id.is_(None),
            )
        ).all()
        for att in atts:
            att.message_id = msg.id

    conv.last_message_at = now
    for uid in recipient_ids:
        if uid != sender.id:
            db.add(
                Notification(
                    user_id=uid,
                    kind="new_message",
                    title=f"New message from {sender.profile.display_name}",
                    body=(cleaned[:120] or "Sent an attachment"),
                    payload_json={"conversation_id": str(conversation_id), "message_id": str(msg.id)},
                )
            )
    db.commit()

    persisted = db.scalar(
        select(Message).options(joinedload(Message.attachments)).where(Message.id == msg.id)
    )
    assert persisted is not None
    return _serialize_message(persisted, sender), recipient_ids, False


# ---------- REST Conversations ----------

@router.get("/conversations", response_model=list[ConversationResponse])
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ConversationResponse]:
    conv_ids = list(
        db.scalars(
            select(ConversationMember.conversation_id).where(ConversationMember.user_id == current_user.id)
        ).all()
    )
    if not conv_ids:
        return []
    convs = db.scalars(
        select(Conversation)
        .where(Conversation.id.in_(conv_ids))
        .order_by(Conversation.last_message_at.desc().nullslast(), Conversation.created_at.desc())
    ).all()
    return [_serialize_conversation(db, c, current_user.id) for c in convs]


@router.post("/conversations/direct", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_or_get_direct_conversation(
    payload: DirectConversationCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversationResponse:
    if payload.peer_user_id == current_user.id:
        raise AppError("Cannot start a direct message with yourself.", status_code=400, code="self_dm")
    peer = db.scalar(select(User).options(joinedload(User.profile)).where(User.id == payload.peer_user_id))
    if not peer or peer.status in (AccountStatus.SUSPENDED.value, AccountStatus.DEACTIVATED.value):
        raise AppError("User not found.", status_code=404, code="user_not_found")
    if _is_blocked_either_way(db, current_user.id, peer.id):
        raise AppError("You cannot message this user.", status_code=403, code="user_blocked")

    pair_key = _direct_pair_key(current_user.id, peer.id)
    conv = db.scalar(select(Conversation).where(Conversation.direct_pair_key == pair_key))
    if not conv:
        conv = Conversation(
            kind=ConversationKind.DIRECT.value,
            direct_pair_key=pair_key,
            created_by_id=current_user.id,
        )
        db.add(conv)
        db.flush()
        db.add(ConversationMember(conversation_id=conv.id, user_id=current_user.id, role=MemberRole.MEMBER.value))
        db.add(ConversationMember(conversation_id=conv.id, user_id=peer.id, role=MemberRole.MEMBER.value))
        db.commit()
        db.refresh(conv)
    return _serialize_conversation(db, conv, current_user.id)


@router.post("/conversations/group", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_group_conversation(
    payload: GroupConversationCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversationResponse:
    unique_ids = [uid for uid in set(payload.member_user_ids) if uid != current_user.id]
    if not unique_ids:
        raise AppError("Add at least one other member to create a group.", status_code=400, code="no_members")

    users = db.scalars(select(User).where(User.id.in_(unique_ids))).all()
    if len(users) != len(unique_ids):
        raise AppError("One or more selected users do not exist.", status_code=400, code="invalid_member")
    for uid in unique_ids:
        if _is_blocked_either_way(db, current_user.id, uid):
            raise AppError("Cannot add a blocked user to a group.", status_code=403, code="user_blocked")

    conv = Conversation(
        kind=ConversationKind.GROUP.value,
        title=payload.title.strip(),
        created_by_id=current_user.id,
    )
    db.add(conv)
    db.flush()
    db.add(ConversationMember(conversation_id=conv.id, user_id=current_user.id, role=MemberRole.OWNER.value))
    for uid in unique_ids:
        db.add(ConversationMember(conversation_id=conv.id, user_id=uid, role=MemberRole.MEMBER.value))
    db.commit()
    db.refresh(conv)
    return _serialize_conversation(db, conv, current_user.id)


# ---------- Messages & Pagination ----------

@router.get("/conversations/{conversation_id}/messages", response_model=PaginatedMessagesResponse)
def get_messages(
    conversation_id: UUID,
    limit: int = Query(default=30, ge=1, le=100),
    before: datetime | None = Query(default=None),
    after: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedMessagesResponse:
    _require_member(db, conversation_id, current_user.id)
    stmt = (
        select(Message)
        .options(joinedload(Message.attachments))
        .where(Message.conversation_id == conversation_id)
    )
    if before is not None:
        stmt = stmt.where(Message.created_at < before)
    if after is not None:
        stmt = stmt.where(Message.created_at > after)

    rows = list(db.scalars(stmt.order_by(Message.created_at.desc()).limit(limit + 1)).unique().all())
    has_more = len(rows) > limit
    rows = rows[:limit]
    rows.reverse()

    sender_ids = {m.sender_id for m in rows}
    senders = (
        {
            u.id: u
            for u in db.scalars(select(User).options(joinedload(User.profile)).where(User.id.in_(sender_ids))).all()
        }
        if sender_ids
        else {}
    )
    return PaginatedMessagesResponse(
        items=[_serialize_message(m, senders[m.sender_id]) for m in rows if m.sender_id in senders],
        has_more=has_more,
    )


@router.post("/conversations/{conversation_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def send_message(
    conversation_id: UUID,
    payload: SendMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MessageResponse:
    msg, recipients, duplicate = _persist_message(
        db,
        conversation_id=conversation_id,
        sender=current_user,
        content=payload.content,
        client_message_id=payload.client_message_id,
        attachment_ids=payload.attachment_ids,
    )
    if not duplicate:
        await hub.broadcast_to_users(
            recipients,
            {"event": "message.created", "message": msg.model_dump(mode="json")},
        )
    return msg


@router.patch("/conversations/{conversation_id}/messages/{message_id}", response_model=MessageResponse)
async def edit_message(
    conversation_id: UUID,
    message_id: UUID,
    payload: EditMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MessageResponse:
    _require_member(db, conversation_id, current_user.id)
    msg = db.scalar(
        select(Message)
        .options(joinedload(Message.attachments))
        .where(Message.id == message_id, Message.conversation_id == conversation_id)
    )
    if not msg:
        raise AppError("Message not found.", status_code=404, code="message_not_found")
    if msg.sender_id != current_user.id:
        raise AppError("You can only edit your own messages.", status_code=403, code="forbidden")
    if msg.deleted_at is not None:
        raise AppError("Deleted messages cannot be edited.", status_code=400, code="message_deleted")

    msg.content = payload.content.strip()
    msg.edited_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(msg)
    data = _serialize_message(msg, current_user)
    await hub.broadcast_to_users(
        _member_user_ids(db, conversation_id),
        {"event": "message.edited", "message": data.model_dump(mode="json")},
    )
    return data


@router.delete("/conversations/{conversation_id}/messages/{message_id}", response_model=MessageResponse)
async def delete_message(
    conversation_id: UUID,
    message_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MessageResponse:
    member = _require_member(db, conversation_id, current_user.id)
    msg = db.scalar(
        select(Message)
        .options(joinedload(Message.attachments))
        .where(Message.id == message_id, Message.conversation_id == conversation_id)
    )
    if not msg:
        raise AppError("Message not found.", status_code=404, code="message_not_found")
    if msg.sender_id != current_user.id and member.role != MemberRole.OWNER.value:
        raise AppError("You cannot delete this message.", status_code=403, code="forbidden")

    msg.deleted_at = datetime.now(timezone.utc)
    msg.content = ""
    db.commit()
    sender = db.scalar(select(User).options(joinedload(User.profile)).where(User.id == msg.sender_id))
    assert sender is not None
    data = _serialize_message(msg, sender)
    await hub.broadcast_to_users(
        _member_user_ids(db, conversation_id),
        {"event": "message.deleted", "message": data.model_dump(mode="json")},
    )
    return data


@router.post("/conversations/{conversation_id}/read", status_code=status.HTTP_200_OK)
async def mark_read(
    conversation_id: UUID,
    payload: ReadReceiptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    member = _require_member(db, conversation_id, current_user.id)
    msg = db.scalar(
        select(Message).where(Message.id == payload.message_id, Message.conversation_id == conversation_id)
    )
    if not msg:
        raise AppError("Message not found.", status_code=404, code="message_not_found")

    now = datetime.now(timezone.utc)
    member.last_read_message_id = msg.id
    member.last_read_at = now
    db.commit()
    await hub.broadcast_to_users(
        _member_user_ids(db, conversation_id),
        {
            "event": "read.receipt",
            "conversation_id": str(conversation_id),
            "user_id": str(current_user.id),
            "message_id": str(msg.id),
            "read_at": now.isoformat(),
        },
    )
    return {"status": "ok"}


# ---------- Attachments ----------

@router.post(
    "/conversations/{conversation_id}/attachments",
    response_model=AttachmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_attachment(
    conversation_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AttachmentResponse:
    _require_member(db, conversation_id, current_user.id)
    key, filename, content_type, size_bytes = await save_attachment(file)
    att = MessageAttachment(
        conversation_id=conversation_id,
        uploader_id=current_user.id,
        storage_key=key,
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
    )
    db.add(att)
    db.commit()
    db.refresh(att)
    return _serialize_attachment(att)


@router.get("/attachments/{attachment_id}")
def download_attachment(
    attachment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    att = db.get(MessageAttachment, attachment_id)
    if not att:
        raise AppError("Attachment not found.", status_code=404, code="attachment_not_found")
    _require_member(db, att.conversation_id, current_user.id)
    path = resolve_local_attachment_path(att.storage_key)
    return FileResponse(path, media_type=att.content_type, filename=att.filename)


# ---------- Notifications & Presence ----------

@router.get("/notifications", response_model=list[NotificationResponse])
def list_notifications(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[NotificationResponse]:
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    ).all()
    return [
        NotificationResponse(
            id=n.id,
            kind=n.kind,
            title=n.title,
            body=n.body,
            payload_json=n.payload_json,
            read_at=n.read_at,
            created_at=n.created_at,
        )
        for n in rows
    ]


@router.post("/notifications/read-all")
def mark_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(timezone.utc))
    )
    db.commit()
    return {"status": "ok"}


@router.get("/presence")
def get_presence(
    user_ids: str = Query(default=""),
    _: User = Depends(get_current_user),
) -> dict[str, bool]:
    ids: list[UUID] = []
    for raw in user_ids.split(","):
        raw = raw.strip()
        if not raw:
            continue
        try:
            ids.append(UUID(raw))
        except ValueError:
            continue
    return hub.online_map(ids)


# ---------- Authenticated WebSocket ----------

def _authenticate_websocket(websocket: WebSocket, db: Session) -> User | None:
    origin = websocket.headers.get("origin")
    if origin and settings.app_env in ("staging", "production"):
        if origin not in settings.cors_origins_list:
            return None
    token = websocket.cookies.get(settings.cookie_access_name) or websocket.query_params.get("token")
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
    now = datetime.now(timezone.utc)
    sess = db.get(UserSession, session_id)
    if not sess or sess.user_id != user_id or sess.revoked_at is not None:
        return None
    exp = sess.expires_at if sess.expires_at.tzinfo else sess.expires_at.replace(tzinfo=timezone.utc)
    if exp <= now:
        return None
    user = db.scalar(select(User).options(joinedload(User.profile)).where(User.id == user_id))
    if not user or user.status in (AccountStatus.SUSPENDED.value, AccountStatus.DEACTIVATED.value):
        return None
    return user


def _peer_ids_for_presence(db: Session, user_id: UUID) -> list[UUID]:
    conv_ids = list(
        db.scalars(
            select(ConversationMember.conversation_id).where(ConversationMember.user_id == user_id)
        ).all()
    )
    if not conv_ids:
        return []
    return list(
        set(
            db.scalars(
                select(ConversationMember.user_id).where(
                    ConversationMember.conversation_id.in_(conv_ids),
                    ConversationMember.user_id != user_id,
                )
            ).all()
        )
    )


def _ws_session_factory(websocket: WebSocket):
    override = websocket.app.dependency_overrides.get(get_db)
    if override:
        gen = override()
        return next(gen), gen
    db = SessionLocal()
    return db, None


@router.websocket("/ws")
async def messaging_websocket(websocket: WebSocket) -> None:
    db, gen = _ws_session_factory(websocket)
    try:
        user = _authenticate_websocket(websocket, db)
        if not user:
            await websocket.close(code=4401)
            return
        user_id = user.id
        await websocket.accept()
        became_online = await hub.connect(user_id, websocket)
        if became_online:
            peers = _peer_ids_for_presence(db, user_id)
            await hub.broadcast_to_users(
                peers, {"event": "presence.update", "user_id": str(user_id), "online": True}
            )

        while True:
            raw = await websocket.receive_text()
            try:
                frame = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({"event": "error", "message": "Invalid JSON."}))
                continue

            event_type = frame.get("event")
            if event_type == "ping":
                await websocket.send_text(json.dumps({"event": "pong"}))
                continue

            if event_type == "message.send":
                try:
                    cid = UUID(str(frame.get("conversation_id")))
                    content = str(frame.get("content") or "")
                    client_msg_id = frame.get("client_message_id")
                    att_ids = [UUID(str(a)) for a in (frame.get("attachment_ids") or [])]
                    fresh_user = db.scalar(
                        select(User).options(joinedload(User.profile)).where(User.id == user_id)
                    )
                    assert fresh_user is not None
                    msg, recipients, duplicate = _persist_message(
                        db,
                        conversation_id=cid,
                        sender=fresh_user,
                        content=content,
                        client_message_id=str(client_msg_id) if client_msg_id else None,
                        attachment_ids=att_ids,
                    )
                    await websocket.send_text(
                        json.dumps(
                            {
                                "event": "message.ack",
                                "client_message_id": client_msg_id,
                                "message_id": str(msg.id),
                                "duplicate": duplicate,
                            }
                        )
                    )
                    if not duplicate:
                        await hub.broadcast_to_users(
                            recipients,
                            {"event": "message.created", "message": msg.model_dump(mode="json")},
                        )
                except AppError as exc:
                    await websocket.send_text(
                        json.dumps({"event": "error", "code": exc.code, "message": exc.message})
                    )
                except Exception:
                    await websocket.send_text(
                        json.dumps({"event": "error", "code": "bad_request", "message": "Invalid message payload."})
                    )
                continue

            if event_type in ("typing.start", "typing.stop"):
                try:
                    cid = UUID(str(frame.get("conversation_id")))
                    _require_member(db, cid, user_id)
                    recipients = [uid for uid in _member_user_ids(db, cid) if uid != user_id]
                    await hub.broadcast_to_users(
                        recipients,
                        {
                            "event": event_type,
                            "conversation_id": str(cid),
                            "user_id": str(user_id),
                        },
                    )
                except Exception:
                    continue

    except WebSocketDisconnect:
        pass
    finally:
        if "user_id" in locals():
            went_offline = await hub.disconnect(user_id, websocket)
            if went_offline:
                try:
                    peers = _peer_ids_for_presence(db, user_id)
                    await hub.broadcast_to_users(
                        peers, {"event": "presence.update", "user_id": str(user_id), "online": False}
                    )
                except Exception:
                    pass
        if gen is not None:
            try:
                next(gen)
            except StopIteration:
                pass
        else:
            db.close()
