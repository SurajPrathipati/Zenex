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


def _signup_and_login(client: TestClient, *, email: str, username: str, display_name: str, branch: str) -> dict:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "username": username,
            "password": "Password123",
            "display_name": display_name,
            "branch": branch,
        },
    )
    assert reg.status_code == 201, reg.text
    login = client.post("/api/v1/auth/login", json={"identifier": email, "password": "Password123"})
    assert login.status_code == 200, login.text
    return reg.json()


def test_multi_account_discovery_recommendations_and_connections(make_client):
    alice_c = make_client()
    bob_c = make_client()
    charlie_c = make_client()
    private_c = make_client()

    alice = _signup_and_login(alice_c, email="alice@z.dev", username="alice", display_name="Alice", branch="CSE")
    bob = _signup_and_login(bob_c, email="bob@z.dev", username="bob", display_name="Bob", branch="CSE")
    charlie = _signup_and_login(charlie_c, email="charlie@z.dev", username="charlie", display_name="Charlie", branch="MECH")
    priv = _signup_and_login(private_c, email="priv@z.dev", username="priv", display_name="Private User", branch="CSE")

    # Make private user truly private
    assert private_c.patch(
        "/api/v1/users/me/profile", json={"privacy_profile_visibility": "private"}
    ).status_code == 200

    # Load skills catalog
    skills = {s["slug"]: s["id"] for s in alice_c.get("/api/v1/skills").json()}
    assert "algorithms" in skills and "python" in skills

    # Alice wants to learn Algorithms and can teach Python
    assert alice_c.put(
        "/api/v1/discovery/me/skills",
        json={
            "skills": [
                {"skill_id": skills["algorithms"], "kind": "learn", "proficiency": "beginner"},
                {"skill_id": skills["python"], "kind": "teach", "proficiency": "advanced"},
            ]
        },
    ).status_code == 200
    assert alice_c.post(
        "/api/v1/discovery/me/goals",
        json={"title": "Master Algorithms for interviews", "target_skill_id": skills["algorithms"]},
    ).status_code == 201
    assert alice_c.put(
        "/api/v1/discovery/me/preferences",
        json={"mode": "both", "session_format": "video", "availability_days": ["sat", "sun"], "availability_slots": ["evening"], "open_to_connections": True},
    ).status_code == 200

    # Bob is a perfect complementary match
    assert bob_c.put(
        "/api/v1/discovery/me/skills",
        json={
            "skills": [
                {"skill_id": skills["algorithms"], "kind": "teach", "proficiency": "advanced"},
                {"skill_id": skills["python"], "kind": "learn", "proficiency": "beginner"},
            ]
        },
    ).status_code == 200
    assert bob_c.post(
        "/api/v1/discovery/me/goals",
        json={"title": "Learn Python fast", "target_skill_id": skills["algorithms"]},
    ).status_code == 201
    assert bob_c.put(
        "/api/v1/discovery/me/preferences",
        json={"mode": "both", "session_format": "video", "availability_days": ["sat"], "availability_slots": ["evening"], "open_to_connections": True},
    ).status_code == 200

    # Charlie has unrelated skill & branch
    assert charlie_c.put(
        "/api/v1/discovery/me/skills",
        json={"skills": [{"skill_id": skills["thermodynamics"], "kind": "teach", "proficiency": "advanced"}]},
    ).status_code == 200

    # Recommendations rank Bob above Charlie, and exclude private user
    recs = alice_c.get("/api/v1/discovery/recommendations").json()
    usernames = [p["username"] for p in recs["items"]]
    assert "priv" not in usernames
    assert usernames.index("bob") < usernames.index("charlie")
    bob_card = recs["items"][usernames.index("bob")]
    charlie_card = recs["items"][usernames.index("charlie")]
    assert bob_card["compatibility"]["total_score"] == 67.5
    assert charlie_card["compatibility"]["total_score"] == 0.0
    assert any("Algorithms" in r for r in bob_card["compatibility"]["reasons"])

    # Search filter by skill & kind
    search = alice_c.get("/api/v1/discovery/peers?skill=algorithms&kind=teach").json()
    assert [p["username"] for p in search["items"]] == ["bob"]

    # Send connection request Alice -> Bob
    req_resp = alice_c.post(
        "/api/v1/connections/requests",
        json={"receiver_id": bob["id"], "message": "Let's swap Algorithms & Python!"},
    )
    assert req_resp.status_code == 201
    req_id = req_resp.json()["id"]

    # Duplicate request rejected
    assert alice_c.post("/api/v1/connections/requests", json={"receiver_id": bob["id"]}).status_code == 409

    # Bob accepts
    accept = bob_c.post(f"/api/v1/connections/requests/{req_id}/respond", json={"decision": "accept"})
    assert accept.status_code == 200
    assert accept.json()["status"] == "accepted"

    # Both see each other in connections
    assert [c["peer"]["username"] for c in alice_c.get("/api/v1/connections").json()] == ["bob"]
    assert [c["peer"]["username"] for c in bob_c.get("/api/v1/connections").json()] == ["alice"]

    # Cannot send request to private user
    assert alice_c.post("/api/v1/connections/requests", json={"receiver_id": priv["id"]}).status_code == 403

    # Bob blocks Alice -> connection removed, Alice cannot discover/connect/view Bob
    assert bob_c.post("/api/v1/safety/blocks", json={"blocked_user_id": alice["id"], "reason": "test"}).status_code == 201
    assert alice_c.get("/api/v1/connections").json() == []
    assert "bob" not in [p["username"] for p in alice_c.get("/api/v1/discovery/peers").json()["items"]]
    assert alice_c.post("/api/v1/connections/requests", json={"receiver_id": bob["id"]}).status_code == 403
    assert alice_c.get("/api/v1/users/bob").status_code == 404

    # Alice reports Charlie
    rep = alice_c.post("/api/v1/safety/reports", json={"reported_user_id": charlie["id"], "reason": "spam"})
    assert rep.status_code == 201
    assert rep.json()["status"] == "open"
