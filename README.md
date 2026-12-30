# Zenex 2.0

**Learn Together. Grow Together.**

Zenex 2.0 is a full-stack peer-to-peer learning ecosystem built as a **modular monolith** inside a single monorepo.

> Original Zenex 1.0 static HTML/CSS/JS prototype files remain preserved in the repository root. See [docs/phases/PHASE_00_AUDIT.md](docs/phases/PHASE_00_AUDIT.md) for the complete audit.

## Architecture & Modules
- **`backend/`** — Python FastAPI, SQLAlchemy 2.x, Alembic (`0001`–`0007`), PostgreSQL, Redis, WebSockets, LiveKit token/webhook integration, Argon2id auth, modular AI provider, Admin console.
- **`frontend/`** — React 18, TypeScript (strict), Vite, Tailwind CSS (hybrid light/dark theme), Framer Motion, `livekit-client`, `yjs`.
- **`infra/`** — Caddy HTTPS reverse proxy, Nginx SPA config, LiveKit production config, PostgreSQL backup/restore scripts.
- **`.github/workflows/ci.yml`** — Automated CI pipeline for backend and frontend.

## Implemented Feature Routes
- `/` — Foundation overview & live API connectivity badge
- `/system` — Live FastAPI, PostgreSQL & Redis diagnostics
- `/design-system` — Hybrid light/dark tokens & UI primitives
- `/register`, `/login`, `/verify-email`, `/forgot-password`, `/reset-password`
- `/profile`, `/settings` (sessions, password change, GDPR export & permanent delete), `/u/:username`
- `/discover`, `/connections`, `/preferences`
- `/messages` (direct & group real-time WebSocket chat, attachments, typing, read receipts, presence)
- `/rooms`, `/rooms/:roomId` (LiveKit audio/video conferencing, screen share, Pomodoro, chat)
- `/communities` (discussions, Q&A, threaded comments, voting, accepted answers, moderation)
- `/workspaces` (Yjs CRDT shared notes, tasks, resources, collaborative whiteboard)
- `/analytics`, `/gamification`, `/assistant`
- `/admin` (role-gated platform stats, user suspension, report moderation, audit logs)

## Quick Start (Local Development)

### Docker Compose
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend OpenAPI: `http://localhost:8000/api/v1/docs`
- Health Ready Probe: `http://localhost:8000/api/v1/health/ready`

### Manual Local Development
**Backend**
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
pytest -v
```

**Frontend**
```bash
cd frontend
npm install
npm run dev
npm test
npm run build
```

## Production Deployment
See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/phases/PHASE_08_PRODUCTION_READINESS.md](docs/phases/PHASE_08_PRODUCTION_READINESS.md).

## Documentation Index
- [docs/PROJECT_VISION.md](docs/PROJECT_VISION.md)
- [docs/MASTER_ARCHITECTURE.md](docs/MASTER_ARCHITECTURE.md)
- [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md)
- [docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md)
- [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md)
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- [docs/decisions/ARCHITECTURE_DECISIONS.md](docs/decisions/ARCHITECTURE_DECISIONS.md)
