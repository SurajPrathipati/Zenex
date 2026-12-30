# Zenex 2.0 — Development Roadmap

> Reflects actual implemented phases (00–08). Phases are executed strictly upon explicit request and tracked in `docs/PROJECT_STATUS.md`.

| Phase | Title | Status | Migration |
| --- | --- | --- | --- |
| **00** | Repository Audit & Preservation | **Completed** | — |
| **01** | Engineering Foundation & Design System | **Implemented** | Alembic initialized |
| **02** | Authentication & User Identity | **Implemented & Tested** | `0001_phase_02_identity` |
| **03** | Peer Discovery & Connections | **Implemented & Tested** | `0002_phase_03_discovery` |
| **04** | Real-Time Communication (WebSockets) | **Implemented & Tested** | `0003_phase_04_messaging` |
| **05** | Virtual Study Rooms & LiveKit | **Implemented & Tested** | `0004_phase_05_study_rooms` |
| **06** | Communities & Collaborative Workspace (Yjs) | **Implemented & Tested** | `0005_phase_06_collab` |
| **07** | Learning Analytics, Gamification & AI | **Implemented & Tested** | `0006_phase_07_learning_ai` |
| **08** | Administration & Production Readiness | **Implemented & Tested** | `0007_phase_08_indexes` |

## Optional Post-Launch / Follow-Up Scope
- Migrate legacy Zenex 1.0 curated study links (10), flashcards (36), video embeds (6), and sanitized CYOT MCQs (60) into dedicated catalog/quiz tables and archive root static files under `legacy/`.
- Add `boto3` S3/MinIO object storage adapter for multi-node deployments.
- Add Playwright browser E2E suite against the Dockerized staging stack.
