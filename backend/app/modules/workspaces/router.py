import asyncio
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import SessionLocal, get_db
from app.core.errors import AppError
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.messaging.router import _authenticate_websocket
from app.modules.workspaces.models import (
    Workspace,
    WorkspaceInvitation,
    WorkspaceMember,
    WorkspaceNote,
    WorkspaceResource,
    WorkspaceTask,
    WorkspaceWhiteboard,
)

router = APIRouter(prefix="/workspaces", tags=["Collaborative Workspaces"])


class WorkspaceSyncHub:
    def __init__(self) -> None:
        self._rooms: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def join(self, ws_id: UUID, ws: WebSocket) -> None:
        async with self._lock:
            self._rooms[ws_id].add(ws)

    async def leave(self, ws_id: UUID, ws: WebSocket) -> None:
        async with self._lock:
            self._rooms[ws_id].discard(ws)

    async def broadcast(self, ws_id: UUID, payload: dict, exclude: WebSocket | None = None) -> None:
        sockets = list(self._rooms.get(ws_id, ()))
        raw = json.dumps(payload, default=str)
        for s in sockets:
            if s is exclude:
                continue
            try:
                await s.send_text(raw)
            except Exception:
                pass


ws_hub = WorkspaceSyncHub()


def _require_member(db: Session, workspace_id: UUID, user_id: UUID) -> WorkspaceMember:
    m = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
    if not m:
        raise AppError("Workspace membership required.", status_code=403, code="not_a_member")
    return m


def _require_editor(db: Session, workspace_id: UUID, user_id: UUID) -> WorkspaceMember:
    m = _require_member(db, workspace_id, user_id)
    if m.role not in ("owner", "editor"):
        raise AppError("Editor or owner permission required.", status_code=403, code="forbidden")
    return m


class CreateWorkspaceBody(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)


class InviteBody(BaseModel):
    invitee_id: UUID
    role: Literal["editor", "viewer"] = "editor"


class CreateNoteBody(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    content: str = Field(default="")


class UpdateNoteBody(BaseModel):
    title: str | None = None
    content: str | None = None
    yjs_state_b64: str | None = None


class CreateTaskBody(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = None
    priority: Literal["low", "medium", "high"] = "medium"
    assignee_id: UUID | None = None


class UpdateTaskBody(BaseModel):
    title: str | None = None
    description: str | None = None
    status: Literal["todo", "in_progress", "done"] | None = None
    priority: Literal["low", "medium", "high"] | None = None
    assignee_id: UUID | None = None


class CreateResourceBody(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    url: str = Field(min_length=4, max_length=500)
    category: str = Field(default="reference", max_length=40)
    notes: str | None = None

    @field_validator("url")
    @classmethod
    def check_url(cls, v: str) -> str:
        cleaned = v.strip()
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            raise ValueError("Resource URL must start with http:// or https://.")
        return cleaned


@router.get("")
def list_workspaces(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    memberships = db.scalars(select(WorkspaceMember).where(WorkspaceMember.user_id == current_user.id)).all()
    if not memberships:
        return []
    role_map = {m.workspace_id: m.role for m in memberships}
    ws_rows = db.scalars(select(Workspace).where(Workspace.id.in_(list(role_map.keys())))).all()
    return [
        {
            "id": str(w.id),
            "name": w.name,
            "description": w.description,
            "my_role": role_map[w.id],
            "created_at": w.created_at.isoformat(),
        }
        for w in ws_rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: CreateWorkspaceBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    w = Workspace(name=payload.name.strip(), description=payload.description, created_by_id=current_user.id)
    db.add(w)
    db.flush()
    db.add(WorkspaceMember(workspace_id=w.id, user_id=current_user.id, role="owner"))
    db.add(WorkspaceWhiteboard(workspace_id=w.id, title="Main Whiteboard", strokes_json=[]))
    db.commit()
    return {
        "id": str(w.id),
        "name": w.name,
        "description": w.description,
        "my_role": "owner",
        "created_at": w.created_at.isoformat(),
    }


@router.post("/{workspace_id}/invitations", status_code=status.HTTP_201_CREATED)
def invite_member(
    workspace_id: UUID,
    payload: InviteBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    m = _require_member(db, workspace_id, current_user.id)
    if m.role != "owner":
        raise AppError("Only workspace owners can invite members.", status_code=403, code="forbidden")
    inv = WorkspaceInvitation(
        workspace_id=workspace_id,
        inviter_id=current_user.id,
        invitee_id=payload.invitee_id,
        role=payload.role,
        status="pending",
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return {"id": str(inv.id), "status": inv.status, "role": inv.role}


@router.post("/{workspace_id}/invitations/{invite_id}/accept")
def accept_invite(
    workspace_id: UUID,
    invite_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    inv = db.scalar(
        select(WorkspaceInvitation).where(
            WorkspaceInvitation.id == invite_id,
            WorkspaceInvitation.workspace_id == workspace_id,
            WorkspaceInvitation.invitee_id == current_user.id,
        )
    )
    if not inv:
        raise AppError("Invitation not found.", status_code=404, code="invitation_not_found")
    inv.status = "accepted"
    inv.responded_at = datetime.now(timezone.utc)
    if not db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == current_user.id,
        )
    ):
        db.add(WorkspaceMember(workspace_id=workspace_id, user_id=current_user.id, role=inv.role))
    db.commit()
    return {"status": "accepted", "role": inv.role}


# ---------- Notes (Yjs-synced) ----------

@router.get("/{workspace_id}/notes")
def list_notes(
    workspace_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    _require_member(db, workspace_id, current_user.id)
    rows = db.scalars(select(WorkspaceNote).where(WorkspaceNote.workspace_id == workspace_id).order_by(WorkspaceNote.updated_at.desc())).all()
    return [
        {
            "id": str(n.id),
            "title": n.title,
            "content": n.content,
            "yjs_state_b64": n.yjs_state_b64,
            "updated_at": n.updated_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/{workspace_id}/notes", status_code=status.HTTP_201_CREATED)
def create_note(
    workspace_id: UUID,
    payload: CreateNoteBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    _require_editor(db, workspace_id, current_user.id)
    note = WorkspaceNote(
        workspace_id=workspace_id,
        title=payload.title.strip(),
        content=payload.content,
        updated_by_id=current_user.id,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return {"id": str(note.id), "title": note.title, "content": note.content, "yjs_state_b64": note.yjs_state_b64, "updated_at": note.updated_at.isoformat()}


@router.patch("/{workspace_id}/notes/{note_id}")
def update_note(
    workspace_id: UUID,
    note_id: UUID,
    payload: UpdateNoteBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    _require_editor(db, workspace_id, current_user.id)
    note = db.scalar(select(WorkspaceNote).where(WorkspaceNote.id == note_id, WorkspaceNote.workspace_id == workspace_id))
    if not note:
        raise AppError("Note not found.", status_code=404, code="note_not_found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(note, k, v)
    note.updated_by_id = current_user.id
    db.commit()
    db.refresh(note)
    return {"id": str(note.id), "title": note.title, "content": note.content, "yjs_state_b64": note.yjs_state_b64, "updated_at": note.updated_at.isoformat()}


# ---------- Tasks ----------

@router.get("/{workspace_id}/tasks")
def list_tasks(
    workspace_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    _require_member(db, workspace_id, current_user.id)
    rows = db.scalars(select(WorkspaceTask).where(WorkspaceTask.workspace_id == workspace_id).order_by(WorkspaceTask.created_at.desc())).all()
    return [
        {
            "id": str(t.id),
            "title": t.title,
            "description": t.description,
            "status": t.status,
            "priority": t.priority,
            "assignee_id": str(t.assignee_id) if t.assignee_id else None,
            "created_at": t.created_at.isoformat(),
        }
        for t in rows
    ]


@router.post("/{workspace_id}/tasks", status_code=status.HTTP_201_CREATED)
def create_task(
    workspace_id: UUID,
    payload: CreateTaskBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    _require_editor(db, workspace_id, current_user.id)
    t = WorkspaceTask(
        workspace_id=workspace_id,
        title=payload.title.strip(),
        description=payload.description,
        priority=payload.priority,
        assignee_id=payload.assignee_id,
        created_by_id=current_user.id,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return {"id": str(t.id), "title": t.title, "description": t.description, "status": t.status, "priority": t.priority, "assignee_id": str(t.assignee_id) if t.assignee_id else None, "created_at": t.created_at.isoformat()}


@router.patch("/{workspace_id}/tasks/{task_id}")
def update_task(
    workspace_id: UUID,
    task_id: UUID,
    payload: UpdateTaskBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    _require_editor(db, workspace_id, current_user.id)
    t = db.scalar(select(WorkspaceTask).where(WorkspaceTask.id == task_id, WorkspaceTask.workspace_id == workspace_id))
    if not t:
        raise AppError("Task not found.", status_code=404, code="task_not_found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    db.commit()
    db.refresh(t)
    return {"id": str(t.id), "title": t.title, "description": t.description, "status": t.status, "priority": t.priority, "assignee_id": str(t.assignee_id) if t.assignee_id else None, "created_at": t.created_at.isoformat()}


@router.delete("/{workspace_id}/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    workspace_id: UUID,
    task_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    _require_editor(db, workspace_id, current_user.id)
    t = db.scalar(select(WorkspaceTask).where(WorkspaceTask.id == task_id, WorkspaceTask.workspace_id == workspace_id))
    if not t:
        raise AppError("Task not found.", status_code=404, code="task_not_found")
    db.delete(t)
    db.commit()


# ---------- Shared Resources & Whiteboard ----------

@router.get("/{workspace_id}/resources")
def list_resources(
    workspace_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    _require_member(db, workspace_id, current_user.id)
    rows = db.scalars(select(WorkspaceResource).where(WorkspaceResource.workspace_id == workspace_id).order_by(WorkspaceResource.created_at.desc())).all()
    return [{"id": str(r.id), "title": r.title, "url": r.url, "category": r.category, "notes": r.notes} for r in rows]


@router.post("/{workspace_id}/resources", status_code=status.HTTP_201_CREATED)
def add_resource(
    workspace_id: UUID,
    payload: CreateResourceBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    _require_editor(db, workspace_id, current_user.id)
    r = WorkspaceResource(
        workspace_id=workspace_id,
        title=payload.title.strip(),
        url=payload.url.strip(),
        category=payload.category,
        notes=payload.notes,
        added_by_id=current_user.id,
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return {"id": str(r.id), "title": r.title, "url": r.url, "category": r.category, "notes": r.notes}


@router.get("/{workspace_id}/whiteboard")
def get_whiteboard(
    workspace_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    _require_member(db, workspace_id, current_user.id)
    wb = db.scalar(select(WorkspaceWhiteboard).where(WorkspaceWhiteboard.workspace_id == workspace_id))
    if not wb:
        wb = WorkspaceWhiteboard(workspace_id=workspace_id, title="Main Whiteboard", strokes_json=[])
        db.add(wb)
        db.commit()
        db.refresh(wb)
    return {"id": str(wb.id), "title": wb.title, "strokes": wb.strokes_json}


@router.websocket("/{workspace_id}/ws")
async def workspace_websocket(workspace_id: UUID, websocket: WebSocket) -> None:
    override = websocket.app.dependency_overrides.get(get_db)
    gen = override() if override else None
    db = next(gen) if gen else SessionLocal()
    try:
        user = _authenticate_websocket(websocket, db)
        if not user:
            await websocket.close(code=4401)
            return
        member = db.scalar(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == user.id,
            )
        )
        if not member:
            await websocket.close(code=4403)
            return

        await websocket.accept()
        await ws_hub.join(workspace_id, websocket)
        while True:
            raw = await websocket.receive_text()
            try:
                frame = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({"event": "error", "code": "invalid_json"}))
                continue
            ev = frame.get("event")
            if ev == "ping":
                await websocket.send_text(json.dumps({"event": "pong"}))
                continue
            if member.role not in ("owner", "editor"):
                await websocket.send_text(json.dumps({"event": "error", "code": "forbidden"}))
                continue
            if ev == "yjs.update":
                note_id = frame.get("note_id")
                update_b64 = frame.get("update_b64")
                if note_id and update_b64:
                    try:
                        parsed_note_id = UUID(str(note_id))
                    except ValueError:
                        await websocket.send_text(json.dumps({"event": "error", "code": "invalid_note_id"}))
                        continue
                    note = db.get(WorkspaceNote, parsed_note_id)
                    if note and note.workspace_id == workspace_id:
                        note.yjs_state_b64 = str(update_b64)
                        if "content" in frame:
                            note.content = str(frame["content"])
                        db.commit()
                await ws_hub.broadcast(workspace_id, frame, exclude=websocket)
            elif ev == "whiteboard.stroke":
                wb = db.scalar(select(WorkspaceWhiteboard).where(WorkspaceWhiteboard.workspace_id == workspace_id))
                if wb:
                    strokes = list(wb.strokes_json or [])
                    strokes.append(frame.get("stroke"))
                    wb.strokes_json = strokes[-500:]
                    db.commit()
                await ws_hub.broadcast(workspace_id, frame, exclude=websocket)
            elif ev == "whiteboard.clear":
                wb = db.scalar(select(WorkspaceWhiteboard).where(WorkspaceWhiteboard.workspace_id == workspace_id))
                if wb:
                    wb.strokes_json = []
                    db.commit()
                await ws_hub.broadcast(workspace_id, {"event": "whiteboard.clear"}, exclude=websocket)
    except WebSocketDisconnect:
        pass
    finally:
        await ws_hub.leave(workspace_id, websocket)
        if gen is not None:
            try:
                next(gen)
            except StopIteration:
                pass
        else:
            db.close()
