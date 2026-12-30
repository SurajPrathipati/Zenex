from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class CreateRoomRequest(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=600)
    topic: str | None = Field(default=None, max_length=80)
    visibility: Literal["public", "private"] = "public"
    capacity: int = Field(default=12, ge=2, le=50)


class UpdateRoomRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=600)
    topic: str | None = Field(default=None, max_length=80)
    visibility: Literal["public", "private"] | None = None
    capacity: int | None = Field(default=None, ge=2, le=50)


class RoomParticipantResponse(BaseModel):
    user_id: UUID
    username: str
    display_name: str
    avatar_url: str | None
    role: str
    status: str
    joined_at: datetime
    left_at: datetime | None
    total_seconds: int


class RoomResponse(BaseModel):
    id: UUID
    slug: str
    livekit_room_name: str
    title: str
    description: str | None
    topic: str | None
    visibility: str
    status: str
    host_id: UUID
    host_display_name: str
    capacity: int
    active_count: int
    pomodoro_phase: str
    pomodoro_duration_seconds: int
    pomodoro_ends_at: datetime | None
    started_at: datetime
    ended_at: datetime | None
    is_joined: bool
    my_role: str | None
    participants: list[RoomParticipantResponse] = Field(default_factory=list)


class LiveKitTokenResponse(BaseModel):
    token: str
    url: str
    room_name: str
    identity: str
    role: str


class CreateInvitationRequest(BaseModel):
    invitee_id: UUID | None = None
    kind: Literal["invite", "join_request"] = "invite"
    message: str | None = Field(default=None, max_length=240)


class RespondInvitationRequest(BaseModel):
    decision: Literal["accept", "reject"]


class InvitationResponse(BaseModel):
    id: UUID
    room_id: UUID
    inviter_id: UUID
    invitee_id: UUID
    kind: str
    status: str
    message: str | None
    created_at: datetime
    responded_at: datetime | None


class ParticipantActionRequest(BaseModel):
    action: Literal["promote", "demote", "kick", "mute"]


class PomodoroActionRequest(BaseModel):
    action: Literal["start_focus", "start_break", "reset"]
    duration_minutes: int | None = Field(default=None, ge=1, le=90)


class RoomMessageCreateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class RoomMessageResponse(BaseModel):
    id: UUID
    room_id: UUID
    sender_id: UUID
    sender_username: str
    sender_display_name: str
    content: str
    created_at: datetime


class RoomSessionHistoryResponse(BaseModel):
    id: UUID
    started_at: datetime
    ended_at: datetime | None
    peak_participants: int
    webhook_event_count: int


class RoomHistoryResponse(BaseModel):
    sessions: list[RoomSessionHistoryResponse]
    attendance: list[RoomParticipantResponse]
