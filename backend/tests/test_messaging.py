import io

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
def make_client(db_session_factory, tmp_path, monkeypatch):
    reset_memory_rate_limits()
    monkeypatch.setattr("app.core.rate_limit._check_redis", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.core.email.send_email", lambda **kwargs: None)
    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setattr(settings, "storage_local_dir", str(tmp_path / "uploads"))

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
    l = client.post("/api/v1/auth/login", json={"identifier": email, "password": "Password123"})
    assert l.status_code == 200
    return r.json()


def test_messaging_rest_ws_dedup_attachments_and_permissions(make_client):
    alice_c = make_client()
    bob_c = make_client()
    eve_c = make_client()

    alice = _signup_login(alice_c, "alice@m.dev", "alice", "Alice")
    bob = _signup_login(bob_c, "bob@m.dev", "bob", "Bob")
    _signup_login(eve_c, "eve@m.dev", "eve", "Eve")

    # Create direct conversation Alice <-> Bob (idempotent)
    dm1 = alice_c.post("/api/v1/messaging/conversations/direct", json={"peer_user_id": bob["id"]})
    assert dm1.status_code == 201
    cid = dm1.json()["id"]
    dm2 = bob_c.post("/api/v1/messaging/conversations/direct", json={"peer_user_id": alice["id"]})
    assert dm2.json()["id"] == cid

    # Non-member Eve cannot read/send/upload
    assert eve_c.get(f"/api/v1/messaging/conversations/{cid}/messages").status_code == 403
    assert eve_c.post(f"/api/v1/messaging/conversations/{cid}/messages", json={"content": "spy"}).status_code == 403

    # Upload attachment & verify safe validation
    att = alice_c.post(
        f"/api/v1/messaging/conversations/{cid}/attachments",
        files={"file": ("notes.txt", io.BytesIO(b"DSA notes"), "text/plain")},
    )
    assert att.status_code == 201
    att_id = att.json()["id"]
    assert eve_c.get(f"/api/v1/messaging/attachments/{att_id}").status_code == 403
    assert bob_c.get(f"/api/v1/messaging/attachments/{att_id}").status_code == 200

    # Reject unsupported MIME
    bad_att = alice_c.post(
        f"/api/v1/messaging/conversations/{cid}/attachments",
        files={"file": ("run.exe", io.BytesIO(b"MZ"), "application/x-msdownload")},
    )
    assert bad_att.status_code == 400

    # Authenticated WebSocket delivery + duplicate prevention + persistence + ack
    with alice_c.websocket_connect("/api/v1/messaging/ws") as ws_a:
        ws_a.send_json({"event": "ping"})
        assert ws_a.receive_json()["event"] == "pong"

        ws_a.send_json({"event": "typing.start", "conversation_id": cid})

        # Send message with client_message_id
        ws_a.send_json({
            "event": "message.send",
            "conversation_id": cid,
            "client_message_id": "dup-key-1",
            "content": "Hello Bob!",
            "attachment_ids": [att_id],
        })
        ack = ws_a.receive_json()
        assert ack["event"] == "message.ack"
        assert ack["duplicate"] is False
        created_a = ws_a.receive_json()
        assert created_a["event"] == "message.created"
        assert created_a["message"]["content"] == "Hello Bob!"
        assert len(created_a["message"]["attachments"]) == 1
        msg_id = created_a["message"]["id"]

        # Re-send duplicate client_message_id -> ack duplicate=True, no second DB row
        ws_a.send_json({
            "event": "message.send",
            "conversation_id": cid,
            "client_message_id": "dup-key-1",
            "content": "Hello Bob!",
        })
        dup_ack = ws_a.receive_json()
        assert dup_ack["event"] == "message.ack"
        assert dup_ack["duplicate"] is True
        assert dup_ack["message_id"] == msg_id

    # Message persisted & paginated
    hist = bob_c.get(f"/api/v1/messaging/conversations/{cid}/messages?limit=10").json()
    assert len(hist["items"]) == 1
    assert hist["items"][0]["id"] == msg_id

    # Bob marks read, verifies notification exists
    assert bob_c.post(f"/api/v1/messaging/conversations/{cid}/read", json={"message_id": msg_id}).status_code == 200
    assert len(bob_c.get("/api/v1/messaging/notifications").json()) >= 1

    # Edit & delete permissions
    assert bob_c.patch(f"/api/v1/messaging/conversations/{cid}/messages/{msg_id}", json={"content": "hack"}).status_code == 403
    edited = alice_c.patch(f"/api/v1/messaging/conversations/{cid}/messages/{msg_id}", json={"content": "Hello Bob (edited)"})
    assert edited.status_code == 200
    assert edited.json()["edited_at"] is not None

    deleted = alice_c.delete(f"/api/v1/messaging/conversations/{cid}/messages/{msg_id}")
    assert deleted.status_code == 200
    assert deleted.json()["is_deleted"] is True

    # Group conversation
    grp = alice_c.post("/api/v1/messaging/conversations/group", json={"title": "Study Group", "member_user_ids": [bob["id"]]})
    assert grp.status_code == 201
    assert grp.json()["kind"] == "group"
    assert len(grp.json()["members"]) == 2
