import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.database import Base, get_db
from app.core.rate_limit import reset_memory_rate_limits
from app.main import app
from app.modules.auth.models import User, UserRole


@pytest.fixture
def db_session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)
    yield factory
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def make_client(db_session_factory, monkeypatch):
    reset_memory_rate_limits()
    monkeypatch.setattr("app.core.rate_limit._check_redis", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.core.email.send_email", lambda **kwargs: None)

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    clients: list[TestClient] = []

    def _factory() -> TestClient:
        c = TestClient(app)
        c.__enter__()
        clients.append(c)
        return c

    yield _factory

    for c in clients:
        c.__exit__(None, None, None)
    app.dependency_overrides.pop(get_db, None)
    reset_memory_rate_limits()


def _signup_login(client: TestClient, email: str, username: str, name: str) -> dict:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "username": username, "password": "Password123", "display_name": name},
    )
    assert r.status_code == 201
    assert client.post("/api/v1/auth/login", json={"identifier": email, "password": "Password123"}).status_code == 200
    return r.json()


def test_admin_security_headers_privacy_and_regression_fixes(make_client, db_session_factory):
    admin_c = make_client()
    user_c = make_client()
    outsider_c = make_client()

    admin = _signup_login(admin_c, "admin@p8.dev", "admin", "Admin")
    learner = _signup_login(user_c, "learner@p8.dev", "learner", "Learner")
    _signup_login(outsider_c, "out@p8.dev", "outsider", "Outsider")

    # Promote admin directly in DB
    with db_session_factory() as db:
        row = db.scalar(select(User).where(User.id == admin["id"])) if False else db.scalar(select(User).where(User.username == "admin"))
        row.role = UserRole.ADMIN.value
        db.commit()

    # Security headers present on responses
    live = user_c.get("/api/v1/health/live")
    assert live.headers.get("X-Content-Type-Options") == "nosniff"
    assert live.headers.get("X-Frame-Options") == "DENY"
    assert live.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "Permissions-Policy" in live.headers

    # Production secret validator fails fast on default secrets
    insecure = Settings(app_env="production", cookie_secure=True)
    with pytest.raises(RuntimeError, match="Insecure production configuration"):
        insecure.validate_production_secrets()

    # Non-admin blocked from /admin/*
    assert user_c.get("/api/v1/admin/stats").status_code == 403
    assert user_c.get("/api/v1/admin/audit-logs").status_code == 403

    # Admin self-lockout prevented
    assert admin_c.patch(f"/api/v1/admin/users/{admin['id']}", json={"status": "suspended"}).status_code == 400

    # Private community security fix: outsider cannot vote on private community posts
    priv_comm = admin_c.post("/api/v1/communities", json={"name": "Secret Club", "visibility": "private"}).json()
    post = admin_c.post(
        f"/api/v1/communities/{priv_comm['id']}/posts",
        json={"title": "Private topic", "body": "members only"},
    ).json()
    assert outsider_c.post(f"/api/v1/communities/posts/{post['id']}/vote", json={"value": 1}).status_code == 403

    # Reject javascript: URLs on community posts & workspace resources
    assert admin_c.post(
        f"/api/v1/communities/{priv_comm['id']}/posts",
        json={"title": "Bad link", "body": "x", "post_type": "resource", "resource_url": "javascript:alert(1)"},
    ).status_code == 422
    ws = admin_c.post("/api/v1/workspaces", json={"name": "Sec WS"}).json()
    assert admin_c.post(
        f"/api/v1/workspaces/{ws['id']}/resources",
        json={"title": "Bad", "url": "javascript:alert(1)"},
    ).status_code == 422

    # User report -> Admin moderation queue -> Suspend learner -> learner session revoked
    rep = admin_c.post("/api/v1/safety/reports", json={"reported_user_id": learner["id"], "reason": "spam"}).json()
    assert len(admin_c.get("/api/v1/admin/reports/users").json()) == 1
    assert admin_c.patch(f"/api/v1/admin/reports/users/{rep['id']}", json={"status": "resolved"}).json()["status"] == "resolved"
    assert admin_c.patch(f"/api/v1/admin/users/{learner['id']}", json={"status": "suspended"}).status_code == 200
    assert user_c.get("/api/v1/auth/me").status_code == 401

    # Reinstate learner, test GDPR export & permanent deletion
    assert admin_c.patch(f"/api/v1/admin/users/{learner['id']}", json={"status": "active"}).status_code == 200
    assert user_c.post("/api/v1/auth/login", json={"identifier": "learner@p8.dev", "password": "Password123"}).status_code == 200
    export = user_c.get("/api/v1/users/me/export")
    assert export.status_code == 200
    assert export.json()["user"]["username"] == "learner"
    deleted = user_c.request("DELETE", "/api/v1/users/me", json={"password": "Password123"})
    assert deleted.status_code == 200
    assert user_c.get("/api/v1/auth/me").status_code == 401

    # Admin stats & audit logs return real persisted counts
    stats = admin_c.get("/api/v1/admin/stats").json()
    assert stats["users"]["total"] == 2
    assert len(admin_c.get("/api/v1/admin/audit-logs").json()["items"]) >= 3
