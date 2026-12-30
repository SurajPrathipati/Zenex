from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SkillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    name: str
    category: str


class UserSkillInput(BaseModel):
    skill_id: UUID
    kind: Literal["learn", "teach", "interest"]
    proficiency: Literal["beginner", "intermediate", "advanced"] = "intermediate"


class ReplaceUserSkillsRequest(BaseModel):
    skills: list[UserSkillInput] = Field(default_factory=list, max_length=60)


class UserSkillResponse(BaseModel):
    id: UUID
    skill_id: UUID
    slug: str
    name: str
    category: str
    kind: str
    proficiency: str


class LearningGoalCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    target_skill_id: UUID | None = None
    status: Literal["active", "completed", "paused"] = "active"


class LearningGoalUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    target_skill_id: UUID | None = None
    status: Literal["active", "completed", "paused"] | None = None


class LearningGoalResponse(BaseModel):
    id: UUID
    title: str
    description: str | None
    target_skill_id: UUID | None
    target_skill_name: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class PeerPreferenceUpdateRequest(BaseModel):
    mode: Literal["learn", "teach", "both"] = "both"
    session_format: Literal["chat", "voice", "video", "any"] = "any"
    availability_days: list[Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]] = Field(
        default_factory=list
    )
    availability_slots: list[Literal["morning", "afternoon", "evening", "night"]] = Field(
        default_factory=list
    )
    timezone: str = Field(default="UTC", max_length=64)
    open_to_connections: bool = True


class PeerPreferenceResponse(BaseModel):
    mode: str
    session_format: str
    availability_days: list[str]
    availability_slots: list[str]
    timezone: str
    open_to_connections: bool


class CompatibilityBreakdown(BaseModel):
    total_score: float
    teach_learn_score: float
    shared_skills_score: float
    goals_score: float
    availability_score: float
    branch_score: float
    reasons: list[str]
    matched_teach_for_you: list[str]
    matched_learn_from_you: list[str]
    shared_skills: list[str]
    overlapping_days: list[str]
    overlapping_slots: list[str]


class PeerCardResponse(BaseModel):
    user_id: UUID
    username: str
    display_name: str
    role: str
    bio: str | None
    branch: str | None
    institution: str | None
    avatar_url: str | None
    mode: str
    session_format: str
    availability_days: list[str]
    availability_slots: list[str]
    open_to_connections: bool
    skills: list[UserSkillResponse]
    goals: list[LearningGoalResponse]
    connection_status: Literal["none", "connected", "outgoing_pending", "incoming_pending"]
    compatibility: CompatibilityBreakdown | None = None


class PaginatedPeersResponse(BaseModel):
    items: list[PeerCardResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class MatchInteractionRequest(BaseModel):
    target_user_id: UUID
    action: Literal["view", "dismiss"]
    score_snapshot: float | None = Field(default=None, ge=0, le=100)


class SendConnectionRequestBody(BaseModel):
    receiver_id: UUID
    message: str | None = Field(default=None, max_length=300)


class RespondConnectionRequestBody(BaseModel):
    decision: Literal["accept", "reject"]


class PeerMiniSummary(BaseModel):
    user_id: UUID
    username: str
    display_name: str
    branch: str | None
    avatar_url: str | None


class ConnectionRequestResponse(BaseModel):
    id: UUID
    sender: PeerMiniSummary
    receiver: PeerMiniSummary
    status: str
    message: str | None
    created_at: datetime
    responded_at: datetime | None


class ConnectionRequestsListResponse(BaseModel):
    incoming: list[ConnectionRequestResponse]
    outgoing: list[ConnectionRequestResponse]


class ConnectionResponse(BaseModel):
    id: UUID
    peer: PeerMiniSummary
    connected_at: datetime


class BlockUserRequest(BaseModel):
    blocked_user_id: UUID
    reason: str | None = Field(default=None, max_length=200)


class BlockResponse(BaseModel):
    id: UUID
    blocked_user: PeerMiniSummary
    reason: str | None
    created_at: datetime


class ReportUserRequest(BaseModel):
    reported_user_id: UUID
    reason: str = Field(min_length=3, max_length=80)
    details: str | None = Field(default=None, max_length=1000)


class ReportResponse(BaseModel):
    id: UUID
    reported_user_id: UUID
    reason: str
    status: str
    created_at: datetime
