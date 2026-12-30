# Zenex 2.0 — Architecture Decision Records (ADRs)

All significant architectural decisions are recorded here. Do not silently override an accepted ADR; add a new superseding entry when requirements change.

---

## ADR-001: Preserve Legacy Zenex 1.0 & Git History During Migration
- **Status:** Accepted
- **Date:** 2026-12-28
- **Context:** The repository (`https://github.com/SurajPrathipati/Zenex`) contains a working-concept static HTML/CSS/JS prototype (20 files) and an existing `.git` history (`47424dc`).
- **Decision:** Keep `.git` intact, do not re-initialize Git, and do not delete or overwrite the 20 legacy files during Phase 00. Future migration phases will extract reusable content into seed scripts and archive superseded files under `legacy/`.
- **Consequences:** Full traceability of original content and design history; clean side-by-side audit before replacing any page.

---

## ADR-002: Modular Monolith in a Monorepo
- **Status:** Accepted
- **Date:** 2026-12-28
- **Context:** Zenex 2.0 requires tightly integrated features across learning resources, quizzes, analytics, real-time chat, live sessions, and AI assistance, maintained in a single repository.
- **Decision:** Adopt a **modular monolith** architecture inside a single **monorepo** (`backend/`, `frontend/`, `infra/`, `docs/`). Keep clear domain module boundaries to preserve future flexibility without incurring premature microservices overhead.
- **Consequences:** Simpler local development, atomic database migrations, shared deployment lifecycle, lower operational complexity.

---

## ADR-003: Canonical Technology Stack
- **Status:** Accepted
- **Date:** 2026-12-28
- **Context:** Zenex 1.0 has no backend, build pipeline, database, or real-time infrastructure.
- **Decision:** Standardize on:
  - **Frontend:** React + TypeScript + Vite + Tailwind CSS + Framer Motion (hybrid light/dark theme with consistent design tokens)
  - **Backend:** FastAPI + SQLAlchemy + Alembic
  - **Data & Messaging:** PostgreSQL (source of truth), Redis (caching & pub-sub), WebSockets (real-time messaging), LiveKit (live audio/video)
  - **Packaging:** Docker / Docker Compose
- **Consequences:** Strong typing on frontend, async Python API on backend, reproducible containers, and real-time readiness.

---

## ADR-004: Real Backend Persistence & Server-Side Validation
- **Status:** Accepted
- **Date:** 2026-12-28
- **Context:** Zenex 1.0 uses `localStorage` plaintext auth, client-side quiz grading, and random mock progress charts.
- **Decision:** Never use mock data or `localStorage` auth as replacements for real functionality. All authentication, authorization, permissions, quiz grading, and progress metrics must be enforced and persisted on the backend in PostgreSQL using Alembic migrations.
- **Consequences:** Eliminates plaintext credential storage, prevents answer leakage prior to quiz submission, and ensures real cross-device progress tracking.

---

## ADR-005: Phase 01 Foundation Conventions & Legacy Coexistence
- **Status:** Accepted
- **Date:** 2026-12-28
- **Context:** Starting Phase 01 while preserving all 20 original Zenex 1.0 root files until later migration/archival phases.
- **Decision:**
  - Place the Zenex 2.0 monorepo applications under `backend/` and `frontend/`, with orchestration in root `docker-compose.yml`, keeping all 20 legacy root files untouched.
  - Standardize API error responses on `{ "error": { "code", "message", "details", "request_id" } }` with `X-Request-ID` header propagation.
  - Implement hybrid light/dark theming via space-separated RGB CSS variables mapped into Tailwind utilities and persisted in `localStorage`.
  - Wrap the app root in Framer Motion `<MotionConfig reducedMotion="user">`.
- **Consequences:** Clean separation of new engineering foundation from legacy artifacts, consistent frontend error handling, and accessible theming/motion across all upcoming feature modules.
