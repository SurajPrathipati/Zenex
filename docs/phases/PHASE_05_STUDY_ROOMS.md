# Phase 05 — Virtual Study Rooms and LiveKit

## Summary
Implemented the Zenex 2.0 virtual study rooms ecosystem with real `livekit-client` WebRTC conferencing, secure server-side LiveKit token minting, signed webhook handling, shared Pomodoro focus timer, room chat, invitations/join requests, attendance tracking, session history, and room recovery.

## Database Migration
- **`backend/alembic/versions/0004_phase_05_study_rooms.py`** (`0004_phase_05_study_rooms`, revises `0003_phase_04_messaging`)
  - `study_rooms` — public/private visibility, capacity, unique `livekit_room_name`, host FK, synchronized Pomodoro state (`phase`, `duration_seconds`, `ends_at`), lifecycle (`active`/`ended`).
  - `room_participants` — roles (`host`/`co_host`/`participant`), status (`joined`/`left`/`kicked`/`muted`), attendance (`total_seconds`).
  - `room_invitations` — `invite` and `join_request` workflows.
  - `room_messages` — persisted room chat.
  - `room_sessions` — historical session records (`peak_participants`, `webhook_event_count`, timestamps).

## LiveKit Security & Webhooks
- **Token Minting (`POST /api/v1/rooms/{id}/token`):** Validates room is `active` and caller is a joined participant before minting a short-lived HS256 LiveKit JWT (`video.roomJoin`, `roomAdmin` for host/co-host, `canPublish` disabled when muted). `LIVEKIT_API_SECRET` never leaves the backend.
- **Webhook Receiver (`POST /api/v1/rooms/webhooks/livekit`):** Verifies JWT signature, issuer, and SHA-256 body checksum using `LIVEKIT_API_SECRET`; processes `participant_left` (updates attendance duration) and `room_finished` (ends room & session).
- **Docker Compose:** Added `livekit/livekit-server:latest` service (`--dev`, ports `7880`, `7881`, `7882/udp`).

## Frontend Pages
- `/rooms` ([RoomsPage.tsx](file:///c:/Users/pratt/Documents/Zenex/frontend/src/pages/RoomsPage.tsx)) — Room discovery, search/topic filter, create public/private rooms with capacity limits.
- `/rooms/:roomId` ([StudyRoomPage.tsx](file:///c:/Users/pratt/Documents/Zenex/frontend/src/pages/StudyRoomPage.tsx)) — Real `livekit-client` audio/video conferencing, mic/camera/screen-share controls, connection state badges, synchronized Pomodoro timer, participant list with host moderation, room chat, end/reopen controls.

## Limitations
- **LiveKit server media connection & Docker Compose** are not runtime-verified on this host because `docker` is not installed locally. Run `docker compose up --build` (including `livekit`) to test live multi-browser WebRTC streams end-to-end.
