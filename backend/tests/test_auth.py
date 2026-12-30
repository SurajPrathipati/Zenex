import io
import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.rate_limit import reset_memory_rate_limits
from app.main import app
from app.modules.auth.models import AccountStatus, User, UserRole, UserSession, VerificationToken

# Valid 1x1 transparent PNG bytes
TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00"
    b"\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


@pytest.fixture
def db_session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    yield TestingSessionLocal
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def sent_emails(monkeypatch):
    inbox: list[dict[str, str]] = []

    def fake_send(*, to_email: str, subject: str, body: str) -> None:
        inbox.append({"to": to_email, "subject": subject, "body": body})

    monkeypatch.setattr("app.core.email.send_email", fake_send)
    return inbox


@pytest.fixture
def auth_client(db_session_factory, sent_emails, tmp_path, monkeypatch):
    reset_memory_rate_limits()
    monkeypatch.setattr("app.core.rate_limit._check_redis", lambda *args, **kwargs: None)
    monkeypatch.setattr(settings, "storage_local_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "rate_limit_enabled", True)

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.pop(get_db, None)
    reset_memory_rate_limits()


def _extract_token(email_body: str) -> str:
    match = re.search(r"token=([A-Za-z0-9_-]+)", email_body)
    assert match, f"No token found in email body: {email_body}"
    return match.group(1)


def _register_and_verify(client: TestClient, sent_emails: list[dict[str, str]], email="alice@zenex.dev", username="alice"):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "username": username,
            "password": "StrongPassword123",
            "display_name": "Alice Learner",
            "branch": "CSE",
        },
    )
    assert resp.status_code == 201, resp.text
    token = _extract_token(sent_emails[-1]["body"])
    verify_resp = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verify_resp.status_code == 200, verify_resp.text
    return resp.json(), token


def test_register_argon2id_and_email_verification(auth_client, db_session_factory, sent_emails):
    user_data, token = _register_and_verify(auth_client, sent_emails)
    assert user_data["status"] == "pending_verification"
    assert user_data["is_email_verified"] is False

    # Password stored as Argon2id hash, never plaintext
    with db_session_factory() as db:
        user = db.scalar(select(User).where(User.email == "alice@zenex.dev"))
        assert user is not None
        assert user.password_hash.startswith("$argon2id$")
        assert user.is_email_verified is True
        assert user.status == AccountStatus.ACTIVE.value

    # Reusing single-use token must fail
    reuse = auth_client.post("/api/v1/auth/verify-email", json={"token": token})
    assert reuse.status_code == 400
    assert reuse.json()["error"]["code"] == "invalid_verification_token"

    # Duplicate email returns 409
    dup = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@zenex.dev",
            "username": "alice2",
            "password": "StrongPassword123",
            "display_name": "Alice Two",
        },
    )
    assert dup.status_code == 409


def test_login_cookies_refresh_rotation_and_reuse_detection(auth_client, sent_emails):
    _register_and_verify(auth_client, sent_emails)

    login_resp = auth_client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice@zenex.dev", "password": "StrongPassword123"},
    )
    assert login_resp.status_code == 200
    assert settings.cookie_access_name in login_resp.cookies
    assert settings.cookie_refresh_name in login_resp.cookies
    old_refresh = login_resp.cookies[settings.cookie_refresh_name]

    # Authenticated /me via cookie
    me_resp = auth_client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["username"] == "alice"

    # Rotate refresh token
    refresh_resp = auth_client.post("/api/v1/auth/refresh")
    assert refresh_resp.status_code == 200
    new_refresh = refresh_resp.cookies[settings.cookie_refresh_name]
    assert new_refresh != old_refresh

    # Replaying revoked old refresh token triggers reuse detection & revokes family
    replay_resp = auth_client.post(
        "/api/v1/auth/refresh",
        cookies={settings.cookie_refresh_name: old_refresh},
    )
    assert replay_resp.status_code == 401
    assert replay_resp.json()["error"]["code"] == "token_reuse_detected"

    # Even the newer token in the same family is now revoked
    after_resp = auth_client.post(
        "/api/v1/auth/refresh",
        cookies={settings.cookie_refresh_name: new_refresh},
    )
    assert after_resp.status_code == 401


def test_expired_session_is_rejected(auth_client, db_session_factory, sent_emails):
    _register_and_verify(auth_client, sent_emails)
    login_resp = auth_client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice", "password": "StrongPassword123"},
    )
    assert login_resp.status_code == 200

    with db_session_factory() as db:
        session = db.scalar(select(UserSession))
        assert session is not None
        session.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    me_resp = auth_client.get("/api/v1/auth/me")
    assert me_resp.status_code == 401
    assert me_resp.json()["error"]["code"] == "session_expired"


def test_logout_and_password_recovery(auth_client, sent_emails):
    _register_and_verify(auth_client, sent_emails)
    assert auth_client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice@zenex.dev", "password": "StrongPassword123"},
    ).status_code == 200

    # Logout revokes session
    assert auth_client.post("/api/v1/auth/logout").status_code == 200
    assert auth_client.get("/api/v1/auth/me").status_code == 401

    # Request password reset (generic 200 even for unknown emails)
    assert auth_client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "nobody@zenex.dev"},
    ).status_code == 200
    assert auth_client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "alice@zenex.dev"},
    ).status_code == 200
    reset_token = _extract_token(sent_emails[-1]["body"])

    # Confirm reset
    confirm = auth_client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "NewPassword456"},
    )
    assert confirm.status_code == 200

    # Old password fails, new password works
    assert auth_client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice@zenex.dev", "password": "StrongPassword123"},
    ).status_code == 401
    assert auth_client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice@zenex.dev", "password": "NewPassword456"},
    ).status_code == 200

    # Reusing reset token fails
    assert auth_client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "AnotherPassword789"},
    ).status_code == 400


def test_profile_privacy_avatar_and_admin_authorization(auth_client, db_session_factory, sent_emails):
    _register_and_verify(auth_client, sent_emails, email="alice@zenex.dev", username="alice")
    auth_client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice", "password": "StrongPassword123"},
    )

    # Update profile to private and hide email
    patch = auth_client.patch(
        "/api/v1/users/me/profile",
        json={
            "bio": "Studying algorithms and systems.",
            "institution": "Zenex Institute",
            "privacy_profile_visibility": "private",
            "privacy_show_email": False,
        },
    )
    assert patch.status_code == 200
    assert patch.json()["bio"] == "Studying algorithms and systems."

    # Upload valid PNG avatar
    avatar_resp = auth_client.post(
        "/api/v1/users/me/avatar",
        files={"file": ("avatar.png", io.BytesIO(TINY_PNG), "image/png")},
    )
    assert avatar_resp.status_code == 200
    avatar_url = avatar_resp.json()["avatar_url"]
    assert avatar_url is not None
    assert auth_client.get(avatar_url).status_code == 200

    # Reject fake image bytes
    bad_avatar = auth_client.post(
        "/api/v1/users/me/avatar",
        files={"file": ("evil.png", io.BytesIO(b"not-a-real-png"), "image/png")},
    )
    assert bad_avatar.status_code == 400

    # Learner cannot call admin status endpoint
    with db_session_factory() as db:
        alice = db.scalar(select(User).where(User.username == "alice"))
        alice_id = str(alice.id)
    forbidden = auth_client.patch(
        f"/api/v1/users/{alice_id}/status",
        json={"status": "suspended"},
    )
    assert forbidden.status_code == 403

    # Sign out and verify private profile is blocked for anonymous viewer
    auth_client.post("/api/v1/auth/logout")
    assert auth_client.get("/api/v1/users/alice").status_code == 403

    # Promote a second user to admin and verify status management works
    _register_and_verify(auth_client, sent_emails, email="admin@zenex.dev", username="admin")
    with db_session_factory() as db:
        admin = db.scalar(select(User).where(User.username == "admin"))
        admin.role = UserRole.ADMIN.value
        db.commit()
    auth_client.post(
        "/api/v1/auth/login",
        json={"identifier": "admin", "password": "StrongPassword123"},
    )
    assert auth_client.patch(
        f"/api/v1/users/{alice_id}/status",
        json={"status": "suspended"},
    ).status_code == 200


def test_login_rate_limiting(auth_client, sent_emails):
    _register_and_verify(auth_client, sent_emails)
    for _ in range(15):
        auth_client.post(
            "/api/v1/auth/login",
            json={"identifier": "alice@zenex.dev", "password": "WrongPassword1"},
        )
    limited = auth_client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice@zenex.dev", "password": "WrongPassword1"},
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limit_exceeded"
