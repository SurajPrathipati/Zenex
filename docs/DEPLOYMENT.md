# Zenex 2.0 — Production Deployment Guide

## 1. Prerequisites
- Linux server (Ubuntu 22.04+ recommended) with Docker Engine & Docker Compose plugin.
- Public domain pointing to server IP (e.g., `zenex.example.com` and `livekit.example.com`).
- Open firewall ports: `80/tcp`, `443/tcp`, `7881/tcp`, `50000-50100/udp`.
- SMTP provider credentials & optional AI provider API key (`AI_API_KEY`).

## 2. Environment Separation
Create `.env.production` (never commit to Git!):
```env
APP_ENV=production
DEBUG=false
DOMAIN=zenex.example.com
LIVEKIT_DOMAIN=livekit.example.com
FRONTEND_URL=https://zenex.example.com
CORS_ORIGINS=https://zenex.example.com

POSTGRES_DB=zenex
POSTGRES_USER=zenex
POSTGRES_PASSWORD=<strong-random-password>

JWT_SECRET_KEY=<64-char-random-secret>
COOKIE_SECURE=true
COOKIE_SAMESITE=lax

LIVEKIT_URL=wss://livekit.example.com
LIVEKIT_API_KEY=<unique-livekit-key>
LIVEKIT_API_SECRET=<strong-random-secret-min-32-chars>

EMAIL_BACKEND=smtp
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=<smtp-user>
SMTP_PASSWORD=<smtp-pass>
EMAIL_FROM=no-reply@zenex.example.com

STORAGE_BACKEND=local
# For S3/MinIO object storage in multi-node deployments, configure S3 credentials & adapter.

AI_PROVIDER=openai_compatible
AI_API_KEY=<backend-only-key>
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
AI_DAILY_QUOTA_PER_USER=25
```

> **Fail-Fast Guarantee:** `app.core.config.Settings.validate_production_secrets()` refuses to start in `staging`/`production` if default dev secrets (`dev-only-*`, `devsecret_*`, `devkey`) or insecure cookies are left enabled.

## 3. Launch Stack
```bash
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```
The backend container (`backend/Dockerfile.prod`) automatically runs `alembic upgrade head` before launching Gunicorn + Uvicorn workers as a non-root user. Caddy handles automatic HTTPS TLS certificates and reverse proxying for `/api/*`, WebSockets, SPA assets, and LiveKit.

## 4. Health & Monitoring
- Liveness: `https://<DOMAIN>/api/v1/health/live`
- Readiness (PostgreSQL + Redis): `https://<DOMAIN>/api/v1/health/ready`
- Frontend health: `http://frontend/healthz`
- Structured logs include `X-Request-ID` correlation headers on every HTTP request and access log line.

## 5. Backups & Restore
```bash
# Backup PostgreSQL
POSTGRES_USER=zenex POSTGRES_DB=zenex sh infra/scripts/backup.sh

# Restore PostgreSQL
POSTGRES_USER=zenex POSTGRES_DB=zenex sh infra/scripts/restore.sh backups/zenex_<timestamp>.dump
```
Schedule `backup.sh` via cron (e.g., daily at 03:00 UTC) and also archive the `zenex_uploads` Docker volume to off-site encrypted storage.

## 6. CI/CD Pipeline
GitHub Actions workflow [.github/workflows/ci.yml](file:///c:/Users/pratt/Documents/Zenex/.github/workflows/ci.yml) runs on every push/PR to `main`:
- Backend: install dependencies, verify single Alembic head, run `pytest -v`.
- Frontend: `npm ci`, `npm run typecheck`, `npm test`, `npm run build`.
