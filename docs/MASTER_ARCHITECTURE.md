# Zenex 2.0 — Master Architecture

> **Status:** Target architecture specification established in Phase 00. None of the Zenex 2.0 backend, frontend build, or infrastructure components exist in the repository yet.

## Architectural Style
- **Modular Monolith** inside a single **Monorepo**.
- Clear domain module boundaries inside the backend and feature-based organization inside the frontend, enabling future extraction only if scale genuinely demands it.

## Technology Stack
| Layer | Planned Technology | Purpose |
| --- | --- | --- |
| Frontend | React + TypeScript + Vite | SPA client with strict typing and fast dev/build |
| Styling | Tailwind CSS + Design Tokens | Hybrid light/dark theme, responsive UI |
| Animation | Framer Motion | Smooth, purposeful transitions |
| Backend API | FastAPI (Python) | Async REST API & WebSocket endpoints |
| ORM / Migrations | SQLAlchemy + Alembic | Relational data modeling & versioned schema migrations |
| Database | PostgreSQL | Primary durable source of truth |
| Cache / Pub-Sub | Redis | Session/rate-limit support, WebSocket fan-out, caching |
| Real-Time Messaging | WebSockets | Peer chat, study rooms, live presence |
| Live Audio/Video | LiveKit | Peer-to-peer / group live study sessions |
| Containerization | Docker / Docker Compose | Reproducible local development and deployment |

## Planned Monorepo Layout (Target)
```text
Zenex/
├── .git/                     # Preserved original repository history
├── docs/                     # Project vision, architecture, roadmap, phase specs, ADRs
├── legacy/                   # Archived Zenex 1.0 static prototype (to be moved in a future phase)
├── backend/                  # FastAPI modular monolith + SQLAlchemy + Alembic + tests
│   └── app/
│       ├── core/             # Config, security, database, redis, permissions
│       └── modules/          # auth, users, catalog, resources, quizzes, progress, chat, rooms, live, ai
├── frontend/                 # React + TypeScript + Vite + Tailwind + Framer Motion
│   └── src/
│       ├── app/              # Router, providers, theme tokens
│       ├── components/       # Shared accessible UI primitives
│       └── features/         # Vertical feature slices matching backend modules
├── infra/                    # Dockerfiles, compose configs, LiveKit config
└── docker-compose.yml
```

*Note: Existing root-level HTML/CSS/JS files remain untouched during Phase 00. Moving them into `legacy/` or replacing them is deferred until explicitly approved in a subsequent phase.*

## Existing Zenex 1.0 Architecture (Verified Baseline)
- **Type:** Multi-page static HTML/CSS/JS site (20 root files, 0 subdirectories, 0 local binary assets).
- **State & Auth:** Browser `localStorage` only (`sign.html` stores plaintext passwords keyed by username; `script.js` passes quiz setup parameters).
- **Data:** Hardcoded JavaScript object literals (`test.js`, `resources.js`, `materials.html`, `materials.js`, `tut.js`) and random generated numbers (`progress.html`).
- **External Dependencies:** Chart.js via jsDelivr CDN (`progress.html`), YouTube iframe embeds (`resources.js`), Canva iframe embed (`canva_test.html`), external Instagram AI Studio link (`dash.html`, `chatbot.html`).
- **Build / Backend / Tests:** None present.

## Migration Strategy (Zenex 1.0 → Zenex 2.0)

### 1. Preservation First
- Keep `.git` and commit history (`47424dc`) intact.
- Preserve all 20 legacy files unchanged during Phase 00.
- In a future migration phase, archive superseded static prototypes under `legacy/` rather than deleting them silently, and track archival via Git.

### 2. Data Extraction & Seed Pipeline
Extract verified content from legacy JS files into versioned backend seed scripts (runnable after Alembic schema migrations):
- **Branches & Topics** from `materials.html`, `tut.js`, `progress.html`, and `index.html`.
- **Curated Study Material Links** (10 external URLs) from `materials.html`.
- **Flashcards** (36 Q/A pairs across 6 topics) and **YouTube Embed URLs** (6 videos) from `resources.js`.
- **Quiz Question Bank** (60 MCQs across `c` and `data-structures`) from `test.js`, **after fixing known defects** (malformed answers `"B)*"`, `"Quick Sort"` vs `"BQuick Sort"`, leading whitespace, duplicate questions, and missing `algorithms` / `operating-systems` banks).

### 3. Capability-by-Capability Replacement
| Legacy File(s) | Zenex 2.0 Replacement | Strategy |
| --- | --- | --- |
| `sign.html` | `auth` module (FastAPI JWT/session + password hashing + React UI) | Replace completely; never carry over plaintext `localStorage` auth |
| `dash.html`, `trail.html` | Unified authenticated Dashboard shell + responsive navigation | Replace; discard `trail.html` duplicate |
| `tut.html`, `tut.css`, `tut.js` | Branch/Topic catalog explorer backed by PostgreSQL API | Replace; fix broken branch/topic query flow structurally |
| `materials.html`, `materials.css`, `materials.js` | Searchable, filterable Study Materials module with peer contributions | Migrate 10 links into DB seed; remove duplicate orphan files |
| `resources.html`, `resources.css`, `resources.js` | Interactive Flashcards & Video Tutorials module with progress tracking | Migrate 36 flashcards + 6 video URLs into DB seed |
| `index.html`, `style.css`, `script.js`, `test.html`, `test.js` | CYOT Quiz Engine with server-side grading, anti-cheat timing, and attempt persistence | Migrate & sanitize 60 MCQs; add missing topic banks |
| `progress.html` | Real Performance Analytics dashboard computed from stored quiz attempts | Replace completely; remove random data generator and XSS sink |
| `chatbot.html` | Integrated AI Learning Assistant API & chat UI (or peer doubt assistant) | Replace placeholder external Instagram AI Studio redirect |
| `canva_test.html` | Embed/presentation support or archival | Archive as standalone experiment unless explicitly needed |

### 4. Key Architectural & Security Requirements
- Validate all authentication, authorization, and resource permissions strictly on the backend.
- Hash passwords with a strong adaptive algorithm (e.g., Argon2 or bcrypt).
- Never store secrets or credentials in Git; use environment variables and `.env.example`.
- Use parameterized SQLAlchemy queries and React auto-escaping to eliminate the DOM XSS pattern seen in `materials.html` and `progress.html`.
- Perform quiz grading server-side so correct answers are never exposed to the client before submission.
- Use Alembic migrations for every schema change.

## Integration Risks
1. **Unverified External Links:** Hardcoded YouTube, Coursera, NPTEL, MIT OCW, GeeksforGeeks, Tutorialspoint, OpenStax, Khan Academy, Canva, and Instagram AI Studio URLs may break or block embedding (`X-Frame-Options` / CSP). Verify link health before seeding into production.
2. **Inconsistent Taxonomy Across Legacy Files:** Branch names differ between `materials.html` ("Computer Science"), `tut.js` (`cse`), `progress.html` (`CSE`), and `index.html` (`c`, `data-structures`, `algorithms`, `operating-systems`). Normalize into a canonical slug-based taxonomy (`branches` → `subjects` → `topics`).
3. **Missing Content Coverage:** `index.html` promises `algorithms` and `operating-systems` quizzes, and `progress.html` references `CIVIL`, `EEE`, `Networks`, `DBMS`, etc., but `test.js` only contains `c` and `data-structures`.
4. **LiveKit / WebSocket Infrastructure:** Real-time rooms and video sessions require proper TURN/STUN/LiveKit server configuration and Redis pub-sub scaling.
