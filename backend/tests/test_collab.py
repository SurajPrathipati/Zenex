import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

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


def test_communities_and_workspaces_end_to_end(make_client):
    owner_c = make_client()
    member_c = make_client()
    outsider_c = make_client()

    _signup_login(owner_c, "owner@c.dev", "owner", "Owner")
    member = _signup_login(member_c, "mem@c.dev", "member", "Member")
    _signup_login(outsider_c, "out@c.dev", "outsider", "Outsider")

    # ---- MODULE A: COMMUNITIES ----
    comm = owner_c.post("/api/v1/communities", json={"name": "DSA Masters", "topic": "DSA", "visibility": "public"}).json()
    cid = comm["id"]
    assert member_c.post(f"/api/v1/communities/{cid}/join").status_code == 200

    # Outsider cannot post before joining
    assert outsider_c.post(f"/api/v1/communities/{cid}/posts", json={"title": "Hello", "body": "x"}).status_code == 403

    post = member_c.post(
        f"/api/v1/communities/{cid}/posts",
        json={"title": "Best graph algo?", "body": "Dijkstra vs Bellman-Ford?", "post_type": "question"},
    ).json()
    pid = post["id"]

    # Voting
    assert owner_c.post(f"/api/v1/communities/posts/{pid}/vote", json={"value": 1}).json()["vote_score"] == 1
    assert owner_c.post(f"/api/v1/communities/posts/{pid}/vote", json={"value": -1}).json()["vote_score"] == -1

    # Threaded comment & accepted answer
    c1 = owner_c.post(f"/api/v1/communities/posts/{pid}/comments", json={"body": "Use Dijkstra for non-negative weights."}).json()
    c2 = member_c.post(
        f"/api/v1/communities/posts/{pid}/comments",
        json={"body": "Thanks!", "parent_comment_id": c1["id"]},
    ).json()
    assert c2["parent_comment_id"] == c1["id"]
    assert member_c.post(f"/api/v1/communities/posts/{pid}/accept/{c1['id']}").status_code == 200

    # Reporting & moderation
    rep = member_c.post(f"/api/v1/communities/{cid}/reports", json={"target_type": "post", "target_id": pid, "reason": "duplicate"}).json()
    assert member_c.get(f"/api/v1/communities/{cid}/reports").status_code == 403
    assert len(owner_c.get(f"/api/v1/communities/{cid}/reports").json()) == 1
    assert owner_c.post(f"/api/v1/communities/{cid}/reports/{rep['id']}/resolve", json={"status": "resolved"}).json()["status"] == "resolved"

    # ---- MODULE B: COLLABORATIVE WORKSPACE ----
    ws = owner_c.post("/api/v1/workspaces", json={"name": "Project Zenex"}).json()
    wid = ws["id"]
    assert outsider_c.get(f"/api/v1/workspaces/{wid}/tasks").status_code == 403

    # Invite member as viewer (read-only!)
    inv = owner_c.post(f"/api/v1/workspaces/{wid}/invitations", json={"invitee_id": member["id"], "role": "viewer"}).json()
    assert member_c.post(f"/api/v1/workspaces/{wid}/invitations/{inv['id']}/accept").status_code == 200
    assert member_c.get(f"/api/v1/workspaces/{wid}/tasks").status_code == 200
    assert member_c.post(f"/api/v1/workspaces/{wid}/tasks", json={"title": "Blocked"}).status_code == 403

    # Owner creates note, task, resource & syncs Yjs/whiteboard over WS
    note = owner_c.post(f"/api/v1/workspaces/{wid}/notes", json={"title": "Spec", "content": "v1"}).json()
    task = owner_c.post(f"/api/v1/workspaces/{wid}/tasks", json={"title": "Ship Phase 06", "priority": "high"}).json()
    assert owner_c.patch(f"/api/v1/workspaces/{wid}/tasks/{task['id']}", json={"status": "done"}).json()["status"] == "done"
    assert owner_c.post(f"/api/v1/workspaces/{wid}/resources", json={"title": "Docs", "url": "https://yjs.dev"}).status_code == 201

    with owner_c.websocket_connect(f"/api/v1/workspaces/{wid}/ws") as socket:
        socket.send_json({"event": "yjs.update", "note_id": note["id"], "update_b64": "AQI=", "content": "v2 live"})
        socket.send_json({"event": "whiteboard.stroke", "stroke": {"x0": 0, "y0": 0, "x1": 10, "y1": 10, "color": "#7c3aed"}})
        socket.send_json({"event": "ping"})
        assert socket.receive_json()["event"] == "pong"

    assert owner_c.get(f"/api/v1/workspaces/{wid}/notes").json()[0]["content"] == "v2 live"
    assert len(owner_c.get(f"/api/v1/workspaces/{wid}/whiteboard").json()["strokes"]) == 1
