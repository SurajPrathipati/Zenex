# Phase 04 — Real-Time Communication

## Summary
Implemented the Zenex 2.0 real-time messaging ecosystem using FastAPI, WebSockets, SQLAlchemy/PostgreSQL, Redis pub/sub fan-out (with in-process fallback), and a responsive React chat interface.

## Database Migration
- **`backend/alembic/versions/0003_phase_04_messaging.py`** (`0003_phase_04_messaging`, revises `0002_phase_03_discovery`)
  - `conversations` — `direct` (idempotent `direct_pair_key`) and `group` conversations.
  - `conversation_members` — membership, roles (`owner` | `member`), and read receipt pointers (`last_read_message_id`, `last_read_at`).
  - `messages` — persisted messages with `(conversation_id, sender_id, client_message_id)` unique constraint for duplicate prevention, plus `edited_at` and soft-delete `deleted_at`.
  - `message_attachments` — validated file metadata linked to messages and storage keys.
  - `notifications` — persisted user notifications for new messages.

## Real-Time & Safety Guarantees
- **Authenticated WebSockets (`WS /api/v1/messaging/ws`):** Authenticates via HttpOnly access cookie (or `?token=`), verifies active non-revoked session in DB, closes unauthorized sockets with `4401`.
- **Persist-before-ack:** Messages are committed to PostgreSQL before sending `message.ack` and broadcasting `message.created`.
- **Idempotency:** Supplying `client_message_id` prevents duplicate rows on retries or reconnects (`duplicate: true` returned in ack).
- **Presence & Typing:** Tracks multi-tab online/offline state per user and broadcasts `presence.update`, `typing.start`, `typing.stop`, and `read.receipt`.
- **Redis Pub/Sub:** Publishes fan-out events on `zenex:ws:events` with graceful in-process fallback when Redis is unavailable locally.
- **Attachments:** Strict MIME whitelist (`PNG`, `JPEG`, `WebP`, `PDF`, `TXT`), magic-byte checks, 5 MiB limit, sanitized filenames, and membership-checked downloads (`GET /api/v1/messaging/attachments/{id}`).

## REST APIs (`/api/v1/messaging`)
- `GET /conversations`, `POST /conversations/direct`, `POST /conversations/group`
- `GET /conversations/{id}/messages` (`limit`, `before`, `after` pagination & recovery)
- `POST /conversations/{id}/messages`, `PATCH /conversations/{id}/messages/{mid}`, `DELETE /conversations/{id}/messages/{mid}`
- `POST /conversations/{id}/read`
- `POST /conversations/{id}/attachments`, `GET /attachments/{id}`
- `GET /notifications`, `POST /notifications/read-all`
- `GET /presence`

## Frontend (`/messages`)
- Split-pane responsive chat UI ([MessagesPage.tsx](file:///c:/Users/pratt/Documents/Zenex/frontend/src/pages/MessagesPage.tsx)) with live connection badge, exponential-backoff auto-reconnect + history recovery, direct & group chat creation, typing indicator, read receipts, presence dots, inline edit/delete, attachment uploads, and clean empty states.
