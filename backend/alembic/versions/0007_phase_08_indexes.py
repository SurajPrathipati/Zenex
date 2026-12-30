"""Phase 08 query optimization indexes for communities and workspaces.

Revision ID: 0007_phase_08_indexes
Revises: 0006_phase_07_learning_ai
Create Date: 2026-12-28
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0007_phase_08_indexes"
down_revision: Union[str, None] = "0006_phase_07_learning_ai"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_community_members_community_id", "community_members", ["community_id"])
    op.create_index("ix_community_members_user_id", "community_members", ["user_id"])
    op.create_index("ix_community_posts_community_id", "community_posts", ["community_id"])
    op.create_index("ix_community_posts_author_id", "community_posts", ["author_id"])
    op.create_index("ix_community_posts_created_at", "community_posts", ["created_at"])
    op.create_index("ix_community_comments_post_id", "community_comments", ["post_id"])
    op.create_index("ix_community_reports_community_id", "community_reports", ["community_id"])
    op.create_index("ix_workspace_members_workspace_id", "workspace_members", ["workspace_id"])
    op.create_index("ix_workspace_members_user_id", "workspace_members", ["user_id"])
    op.create_index("ix_workspace_tasks_workspace_id", "workspace_tasks", ["workspace_id"])
    op.create_index("ix_workspace_notes_workspace_id", "workspace_notes", ["workspace_id"])
    op.create_index("ix_workspace_invitations_invitee_id", "workspace_invitations", ["invitee_id"])


def downgrade() -> None:
    op.drop_index("ix_workspace_invitations_invitee_id", table_name="workspace_invitations")
    op.drop_index("ix_workspace_notes_workspace_id", table_name="workspace_notes")
    op.drop_index("ix_workspace_tasks_workspace_id", table_name="workspace_tasks")
    op.drop_index("ix_workspace_members_user_id", table_name="workspace_members")
    op.drop_index("ix_workspace_members_workspace_id", table_name="workspace_members")
    op.drop_index("ix_community_reports_community_id", table_name="community_reports")
    op.drop_index("ix_community_comments_post_id", table_name="community_comments")
    op.drop_index("ix_community_posts_created_at", table_name="community_posts")
    op.drop_index("ix_community_posts_author_id", table_name="community_posts")
    op.drop_index("ix_community_posts_community_id", table_name="community_posts")
    op.drop_index("ix_community_members_user_id", table_name="community_members")
    op.drop_index("ix_community_members_community_id", table_name="community_members")
