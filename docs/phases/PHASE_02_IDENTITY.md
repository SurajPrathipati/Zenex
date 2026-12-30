# Phase 02 — Authentication and User Identity

## Summary
Implemented a production-oriented authentication, identity, session, profile, and account management system end-to-end across database, FastAPI backend, and React frontend.

## Database Migration
- **`backend/alembic/versions/0001_phase_02_identity.py`** (`0001_phase_02_identity`)
  - `users` — UUID PK, lowercase unique `email` & `username`, Argon2id `password_hash`, `role` (`learner`, `mentor`, `admin`), `status` (`pending_verification`, `active`, `suspended`, `deactivated`), verification flags, timestamps.
  - `profiles` — 1:1 with `users`, `display_name`, `bio`, `branch`, `institution`, `learning_goals`, `avatar_key`, privacy controls (`privacy_profile_visibility`, `privacy_show_email`, `privacy_show_activity`).
  - `sessions` — SHA-256 `refresh_token_hash`, `token_family` for reuse detection, `user_agent`, `ip_address`, `expires_at`, `revoked_at`, `replaced_by_session_id`.
  - `verification_tokens` — SHA-256 `token_hash`, `purpose` (`email_verification`, `password_reset`), `expires_at`, `used_at`.
  - `audit_logs` — append-only identity & security event log.

## Security & Architecture Highlights
- **Argon2id** password hashing (`argon2-cffi`, `time_cost=3`, `memory_cost=65536`, `parallelism=4`) with automatic `needs_rehash` upgrade on login.
- **Short-lived JWT access tokens** (`15 min`) + **rotating opaque refresh tokens** (`14 days`) delivered in **HttpOnly, SameSite=Lax** cookies (`Secure` enabled in `staging`/`production`).
- **Refresh token reuse detection:** Replaying an already-rotated/revoked refresh token automatically revokes the entire `token_family`.
- **Single-use expiring verification & password-reset tokens:** Stored only as SHA-256 digests; prior unused tokens for the same purpose are invalidated on reissue.
- **Rate limiting:** Redis-backed fixed window limiter (`app/core/rate_limit.py`) with in-memory fallback when Redis is unavailable.
- **Object storage abstraction (`app/core/storage.py`):** Avatar uploads validated by MIME whitelist (`PNG`, `JPEG`, `WebP`), magic bytes, and max size (`2 MiB`). Local filesystem backend active for dev; S3-compatible backend interface prepared for production.
- **Email abstraction (`app/core/email.py`):** `console` mode for dev/test and `smtp` mode for production.
- **Backend authorization:** `get_current_user`, `get_optional_user`, `require_verified_email`, `require_roles("admin")`, session ownership checks, and profile visibility enforcement.

## Backend API Endpoints (`/api/v1`)
| Method | Endpoint | Auth | Notes |
| --- | --- | --- | --- |
| `POST` | `/auth/register` | Public (RL) | Creates user + profile + verification token |
| `POST` | `/auth/login` | Public (RL) | Issues HttpOnly access & refresh cookies |
| `POST` | `/auth/refresh` | Refresh Cookie (RL) | Rotates refresh token with reuse detection |
| `POST` | `/auth/logout` | Session | Revokes current session & clears cookies |
| `POST` | `/auth/logout-all` | Auth | Revokes all sessions for user |
| `POST` | `/auth/verify-email` | Public (RL) | Consumes single-use verification token |
| `POST` | `/auth/verify-email/request` | Public (RL) | Generic resend response (no enumeration) |
| `POST` | `/auth/password-reset/request` | Public (RL) | Generic reset request (no enumeration) |
| `POST` | `/auth/password-reset/confirm` | Public (RL) | Resets password & revokes all sessions |
| `POST` | `/auth/change-password` | Auth (RL) | Verifies current password; revokes other sessions |
| `GET` | `/auth/me` | Auth | Current user + profile summary |
| `GET` | `/auth/sessions` | Auth | Lists active sessions (`is_current`) |
| `DELETE` | `/auth/sessions/{session_id}` | Auth | Revokes owned session |
| `GET` | `/users/me/profile` | Auth | Own profile |
| `PATCH` | `/users/me/profile` | Auth | Update profile & privacy settings |
| `POST` | `/users/me/avatar` | Auth | Upload validated avatar image |
| `DELETE` | `/users/me/avatar` | Auth | Remove avatar object |
| `POST` | `/users/me/deactivate` | Auth | Deactivate account (password required) |
| `GET` | `/users/{username}` | Optional Auth | Enforces `public`/`members`/`private` & `show_email` |
| `PATCH` | `/users/{user_id}/status` | Admin Role | Update account status; revokes sessions on suspend/deactivate |
| `GET` | `/media/avatars/{filename}` | Public | Safe path-checked local avatar delivery |

## Frontend Pages
- `/login` (`LoginPage`)
- `/register` (`RegisterPage`)
- `/verify-email` (`VerifyEmailPage`)
- `/forgot-password` (`ForgotPasswordPage`)
- `/reset-password` (`ResetPasswordPage`)
- `/profile` (`ProfilePage`, protected) — profile editing, avatar upload/removal, privacy controls
- `/settings` (`SettingsPage`, protected) — verification status, password change, active sessions + revoke, account deactivation
- `/u/:username` (`PublicProfilePage`) — privacy-enforced profile view

## Known Limitations / Production Hardening Notes
- **Docker / PostgreSQL / Redis runtime verification:** Still unverified locally because `docker` is not installed on this host. Backend tests execute against SQLite in-memory via SQLAlchemy 2.x; run `alembic upgrade head` against PostgreSQL in Docker/staging to verify live Postgres DDL.
- **Email delivery:** Uses `EMAIL_BACKEND=console` by default; configure SMTP credentials for production delivery.
- **Avatar storage:** Uses `STORAGE_BACKEND=local` (`backend/uploads/avatars/`) by default; wire `boto3`/S3 client when provisioning MinIO or AWS S3.
- **JWT secret:** Set a strong random `JWT_SECRET_KEY` in `.env` before deploying beyond local development.
