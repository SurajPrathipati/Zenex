import base64
import hashlib
import json

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.rate_limit import reset_memory_rate_limits
from app.main import app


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


def _sign_webhook(body_bytes: bytes) -> str:
    sha = base64.b64encode(hashlib.sha256(body_bytes).digest()).decode("utf-8")
    return jwt.encode({"iss": settings.livekit_api_key, "sha256": sha}, settings.livekit_api_secret, algorithm="HS256")


def test_study_rooms_livekit_tokens_invitations_pomodoro_and_webhooks(make_client):
    host_c = make_client()
    peer_c = make_client()
    outsider_c = make_client()

    _signup_login(host_c, "host@r.dev", "host", "Host User")
    peer = _signup_login(peer_c, "peer@r.dev", "peer", "Peer User")
    _signup_login(outsider_c, "out@r.dev", "outsider", "Outsider")

    # Host creates a private room with capacity 2
    created = host_c.post(
        "/api/v1/rooms",
        json={"title": "OS Deep Dive", "topic": "Operating Systems", "visibility": "private", "capacity": 2},
    )
    assert created.status_code == 201
    room = created.json()
    room_id = room["id"]
    lk_room_name = room["livekit_room_name"]

    # Outsider cannot view, join, or get LiveKit token
    assert outsider_c.get(f"/api/v1/rooms/{room_id}").status_code == 403
    assert outsider_c.post(f"/api/v1/rooms/{room_id}/join").status_code == 403
    assert outsider_c.post(f"/api/v1/rooms/{room_id}/token").status_code == 403

    # Host invites Peer, Peer accepts, then joins and gets LiveKit token
    inv = host_c.post(
        f"/api/v1/rooms/{room_id}/invitations",
        json={"invitee_id": peer["id"], "kind": "invite"},
    )
    assert inv.status_code == 201
    inv_id = inv.json()["id"]
    assert peer_c.post(f"/api/v1/rooms/{room_id}/invitations/{inv_id}/respond", json={"decision": "accept"}).status_code == 200
    assert peer_c.post(f"/api/v1/rooms/{room_id}/join").status_code == 200

    tok_resp = peer_c.post(f"/api/v1/rooms/{room_id}/token")
    assert tok_resp.status_code == 200
    tok = tok_resp.json()
    assert tok["room_name"] == lk_room_name
    decoded = jwt.decode(tok["token"], settings.livekit_api_secret, algorithms=["HS256"])
    assert decoded["video"]["room"] == lk_room_name
    assert decoded["video"]["roomAdmin"] is False

    # Room chat & Pomodoro timer
    assert peer_c.post(f"/api/v1/rooms/{room_id}/messages", json={"content": "Ready to study!"}).status_code == 201
    assert len(host_c.get(f"/api/v1/rooms/{room_id}/messages").json()) == 1
    pomo = host_c.post(f"/api/v1/rooms/{room_id}/pomodoro", json={"action": "start_focus", "duration_minutes": 25})
    assert pomo.status_code == 200
    assert pomo.json()["pomodoro_phase"] == "focus"
    assert peer_c.post(f"/api/v1/rooms/{room_id}/pomodoro", json={"action": "reset"}).status_code == 403

    # LiveKit webhook rejects unsigned request
    payload = json.dumps({
        "event": "participant_left",
        "room": {"name": lk_room_name},
        "participant": {"identity": peer["id"]},
    }).encode("utf-8")
    assert host_c.post("/api/v1/rooms/webhooks/livekit", content=payload).status_code == 401

    # Valid signed webhook updates attendance & session event count
    wh = host_c.post(
        "/api/v1/rooms/webhooks/livekit",
        content=payload,
        headers={"Authorization": f"Bearer {_sign_webhook(payload)}"},
    )
    assert wh.status_code == 200
    assert wh.json()["status"] == "processed"

    hist = host_c.get(f"/api/v1/rooms/{room_id}/history").json()
    assert hist["sessions"][0]["peak_participants"] == 2
    assert hist["sessions"][0]["webhook_event_count"] == 1

    # Host ends & reopens room (recovery)
    assert host_c.delete(f"/api/v1/rooms/{room_id}").json()["status"] == "ended"
    assert host_c.post(f"/api/v1/rooms/{room_id}/reopen").json()["status"] == "active"


def test_livekit_token_matches_dev_server_credentials(monkeypatch):
    from app.modules.rooms.livekit import mint_livekit_token

    monkeypatch.setattr(settings, "livekit_api_key", "devkey")
    monkeypatch.setattr(settings, "livekit_api_secret", "secret")

    token = mint_livekit_token(
        room_name="zenex-dev-room",
        identity="user-123",
        display_name="Dev Learner",
        is_host=False,
        can_publish=True,
    )
    decoded = jwt.decode(token, "secret", algorithms=["HS256"])
    assert decoded["iss"] == "devkey"
    assert decoded["sub"] == "user-123"
    assert decoded["name"] == "Dev Learner"
    assert decoded["video"]["roomJoin"] is True
    assert decoded["video"]["room"] == "zenex-dev-room"

    # Signing mismatch must fail verification (reproduces original bug condition)
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, "devsecret_change_me_in_production_min_32_chars", algorithms=["HS256"])
