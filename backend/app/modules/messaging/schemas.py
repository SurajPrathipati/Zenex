from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class DirectConversationCreateRequest(BaseModel):
    peer_user_id: UUID


class GroupConversationCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    member_user_ids: list[UUID] = Field(min_length=1, max_length=50)


class MemberSummaryResponse(BaseModel):
    user_id: UUID
    username: str
    display_name: str
    avatar_url: str | None
    role: str
    is_online: bool
    last_read_message_id: UUID | None = None
    last_read_at: datetime | None = None


class AttachmentResponse(BaseModel):
    id: UUID
    filename: str
    content_type: str
    size_bytes: int
    url: str


class MessageResponse(BaseModel):
    id: UUID
    conversation_id: UUID
    sender_id: UUID
    sender_username: str
    sender_display_name: str
    client_message_id: str | None
    content: str
    is_deleted: bool
    edited_at: datetime | None
    deleted_at: datetime | None
    created_at: datetime
    attachments: list[AttachmentResponse]


class ConversationResponse(BaseModel):
    id: UUID
    kind: str
    title: str | None
    last_message_at: datetime | None
    last_message_preview: str | None
    unread_count: int
    members: list[MemberSummaryResponse]
    created_at: datetime


class SendMessageRequest(BaseModel):
    content: str = Field(default="", max_length=4000)
    client_message_id: str | None = Field(default=None, max_length=64)
    attachment_ids: list[UUID] = Field(default_factory=list, max_length=5)


class EditMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class ReadReceiptRequest(BaseModel):
    message_id: UUID


class PaginatedMessagesResponse(BaseModel):
    items: list[MessageResponse]
    has_more: bool


class NotificationResponse(BaseModel):
    id: UUID
    kind: str
    title: str
    body: str
    payload_json: dict | None
    read_at: datetime | None
    created_at: datetime
