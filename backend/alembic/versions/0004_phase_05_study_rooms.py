"""Phase 05 virtual study rooms, participants, invitations, chat, and sessions.

Revision ID: 0004_phase_05_study_rooms
Revises: 0003_phase_04_messaging
Create Date: 2026-12-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_phase_05_study_rooms"
down_revision: Union[str, None] = "0003_phase_04_messaging"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "study_rooms",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("livekit_room_name", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("topic", sa.String(length=80), nullable=True),
        sa.Column("visibility", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("host_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="12"),
        sa.Column("pomodoro_phase", sa.String(length=16), nullable=False, server_default="idle"),
        sa.Column("pomodoro_duration_seconds", sa.Integer(), nullable=False, server_default="1500"),
        sa.Column("pomodoro_ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("slug", name="uq_study_rooms_slug"),
        sa.UniqueConstraint("livekit_room_name", name="uq_study_rooms_livekit_room_name"),
    )
    op.create_index("ix_study_rooms_slug", "study_rooms", ["slug"], unique=True)
    op.create_index("ix_study_rooms_topic", "study_rooms", ["topic"])
    op.create_index("ix_study_rooms_status", "study_rooms", ["status"])
    op.create_index("ix_study_rooms_host_id", "study_rooms", ["host_id"])

    op.create_table(
        "room_participants",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("room_id", sa.Uuid(), sa.ForeignKey("study_rooms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("room_id", "user_id", name="uq_room_participant"),
    )
    op.create_index("ix_room_participants_room_id", "room_participants", ["room_id"])
    op.create_index("ix_room_participants_user_id", "room_participants", ["user_id"])

    op.create_table(
        "room_invitations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("room_id", sa.Uuid(), sa.ForeignKey("study_rooms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("inviter_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invitee_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("message", sa.String(length=240), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_room_invitations_room_id", "room_invitations", ["room_id"])
    op.create_index("ix_room_invitations_invitee_id", "room_invitations", ["invitee_id"])
    op.create_index("ix_room_invitations_status", "room_invitations", ["status"])

    op.create_table(
        "room_messages",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("room_id", sa.Uuid(), sa.ForeignKey("study_rooms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sender_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_room_messages_room_id", "room_messages", ["room_id"])
    op.create_index("ix_room_messages_created_at", "room_messages", ["created_at"])

    op.create_table(
        "room_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("room_id", sa.Uuid(), sa.ForeignKey("study_rooms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("peak_participants", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("webhook_event_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_room_sessions_room_id", "room_sessions", ["room_id"])


def downgrade() -> None:
    op.drop_table("room_sessions")
    op.drop_table("room_messages")
    op.drop_table("room_invitations")
    op.drop_table("room_participants")
    op.drop_table("study_rooms")
