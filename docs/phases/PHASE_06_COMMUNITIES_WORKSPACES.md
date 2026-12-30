# Phase 06 — Communities and Collaborative Workspace

## Summary
Implemented Module A (**Communities**) and Module B (**Collaborative Workspaces**) vertically across PostgreSQL/Alembic, FastAPI REST + WebSockets, Yjs CRDT collaborative notes, and React frontend.

## Database Migration
- **`backend/alembic/versions/0005_phase_06_collab.py`** (`0005_phase_06_collab`, revises `0004_phase_05_study_rooms`)
  - **Communities:** `communities`, `community_members`, `community_posts`, `community_comments` (threaded via `parent_comment_id`), `community_votes` (unique per user/target), `community_reports`.
  - **Workspaces:** `workspaces`, `workspace_members` (`owner`/`editor`/`viewer`), `workspace_invitations`, `workspace_notes` (persists `yjs_state_b64` CRDT updates), `workspace_tasks`, `workspace_resources`, `workspace_whiteboards` (`strokes_json`).

## APIs & Real-Time Sync
- **Communities (`/api/v1/communities`):** list/create/join/leave, posts (`discussion`/`question`/`resource`), threaded comments, up/down voting, accepted answers, reporting & moderator resolution.
- **Workspaces (`/api/v1/workspaces`):** list/create, invitations & accept, shared Yjs notes, tasks (`todo`/`in_progress`/`done`, priorities, assignees), shared resources, whiteboard state.
- **WebSocket (`WS /api/v1/workspaces/{id}/ws`):** authenticated, member-checked, enforces `owner`/`editor` write permissions, relays & persists `yjs.update`, `whiteboard.stroke`, and `whiteboard.clear`.

## Frontend Pages
- `/communities` ([CommunitiesPage.tsx](file:///c:/Users/pratt/Documents/Zenex/frontend/src/pages/CommunitiesPage.tsx))
- `/workspaces` ([WorkspacesPage.tsx](file:///c:/Users/pratt/Documents/Zenex/frontend/src/pages/WorkspacesPage.tsx)) — real `Y.Doc` from `yjs` + interactive collaborative `<canvas>` whiteboard + tasks + resources.
