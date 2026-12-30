from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.rate_limit import reset_memory_rate_limits
from app.main import app
from app.modules.ai.provider import AICompletion, AIProviderError, AIUnconfiguredError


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


def test_analytics_gamification_and_leaderboard_privacy(make_client):
    alice_c = make_client()
    bob_c = make_client()

    _signup_login(alice_c, "alice@p7.dev", "alice", "Alice")
    _signup_login(bob_c, "bob@p7.dev", "bob", "Bob")

    # Fresh account has ZERO invented statistics
    empty = alice_c.get("/api/v1/analytics/summary").json()
    assert empty["totals"]["study_minutes_logged"] == 0
    assert empty["totals"]["sessions_count"] == 0
    assert empty["streaks"]["current_streak"] == 0

    # Bob opts OUT of public activity visibility
    assert bob_c.patch("/api/v1/users/me/profile", json={"privacy_show_activity": False}).status_code == 200

    # Fetch canonical skill ID
    skills = {s["slug"]: s["id"] for s in alice_c.get("/api/v1/skills").json()}
    algo_id = skills["algorithms"]

    # Create goal (100 min target) & join challenge
    goal = alice_c.post("/api/v1/analytics/goals", json={"title": "Finish Graphs", "target_minutes": 100, "target_skill_id": algo_id}).json()
    challenges = alice_c.get("/api/v1/gamification/challenges").json()
    sprint = next(c for c in challenges if c["code"] == "weekly_focus_120")
    assert alice_c.post(f"/api/v1/gamification/challenges/{sprint['id']}/join").status_code == 200

    # Log 3 consecutive UTC days of real study totaling 120 minutes
    now = datetime.now(timezone.utc)
    for days_ago, mins in [(2, 30), (1, 30), (0, 60)]:
        resp = alice_c.post(
            "/api/v1/analytics/activities",
            json={
                "title": f"Graph practice day -{days_ago}",
                "duration_minutes": mins,
                "skill_id": algo_id,
                "goal_id": goal["id"],
                "occurred_at": (now - timedelta(days=days_ago)).isoformat(),
            },
        )
        assert resp.status_code == 201

    # Bob also logs study time
    assert bob_c.post(
        "/api/v1/analytics/activities",
        json={"title": "Private study", "duration_minutes": 90},
    ).status_code == 201

    summary = alice_c.get("/api/v1/analytics/summary").json()
    assert summary["totals"]["study_minutes_logged"] == 120
    assert summary["totals"]["sessions_count"] == 3
    assert summary["streaks"]["current_streak"] == 3
    assert summary["totals"]["completed_goals"] == 1
    assert summary["skill_breakdown"][0]["skill_name"] == "Algorithms"
    assert summary["skill_breakdown"][0]["minutes"] == 120

    # Learning path creation & toggle completion
    path = alice_c.post(
        "/api/v1/analytics/paths",
        json={"title": "Graphs Path", "items": [{"title": "BFS", "estimated_minutes": 30}]},
    ).json()
    item_id = path["items"][0]["id"]
    toggled = alice_c.post(f"/api/v1/analytics/paths/{path['id']}/items/{item_id}/toggle").json()
    assert toggled["status"] == "completed"
    assert toggled["progress_pct"] == 100

    # Verify achievements, bronze skill badge (>=60m), XP & level
    ov = alice_c.get("/api/v1/gamification/overview").json()
    unlocked = {a["code"] for a in ov["achievements"] if a["unlocked"]}
    assert {"first_session", "focus_100m", "streak_3", "first_goal_done", "first_path_done"}.issubset(unlocked)
    assert ov["level"]["total_xp"] > 0
    assert ov["level"]["level"] >= 2
    assert any(b["skill_name"] == "Algorithms" and b["tier"] == "bronze" for b in ov["skill_badges"])

    # Weekly leaderboard includes Alice but EXCLUDES Bob due to privacy_show_activity=False
    lb = alice_c.get("/api/v1/gamification/leaderboard").json()
    names = [e["username"] for e in lb["entries"]]
    assert "alice" in names
    assert "bob" not in names

    # Privacy isolation: Bob cannot read/delete Alice's goals or paths
    assert bob_c.delete(f"/api/v1/analytics/goals/{goal['id']}").status_code == 404
    assert bob_c.delete(f"/api/v1/analytics/paths/{path['id']}").status_code == 404


def test_ai_unconfigured_failure_mock_provider_quota_and_privacy(make_client, monkeypatch):
    alice_c = make_client()
    bob_c = make_client()
    _signup_login(alice_c, "alice@ai.dev", "alice", "Alice")
    _signup_login(bob_c, "bob@ai.dev", "bob", "Bob")

    monkeypatch.setattr(settings, "ai_api_key", None)
    monkeypatch.setattr(settings, "ai_daily_quota_per_user", 3)

    # Status honestly reports unconfigured
    assert alice_c.get("/api/v1/ai/status").json()["configured"] is False

    # Chat returns explicit 503 when unconfigured (no fake completion!)
    conv = alice_c.post("/api/v1/ai/conversations", json={"title": "OS Help"}).json()
    cid = conv["id"]
    unconf = alice_c.post(f"/api/v1/ai/conversations/{cid}/messages", json={"content": "Explain paging"})
    assert unconf.status_code == 503
    assert unconf.json()["error"]["code"] == "ai_provider_unconfigured"

    # Privacy: Bob cannot access Alice's AI conversation
    assert bob_c.get(f"/api/v1/ai/conversations/{cid}/messages").status_code == 404

    # Async background job fails honestly when unconfigured
    job_resp = alice_c.post("/api/v1/ai/jobs", json={"job_type": "learning_plan", "topic": "DSA"})
    assert job_resp.status_code == 202
    job_id = job_resp.json()["id"]
    job_after = alice_c.get(f"/api/v1/ai/jobs/{job_id}").json()
    assert job_after["status"] == "failed"
    assert job_after["error_message"]
    assert bob_c.get(f"/api/v1/ai/jobs/{job_id}").status_code == 404

    # Inject a working test provider to verify async job completion + quota limit
    class FakeProvider:
        name = "test_provider"
        model = "test-model-v1"

        def generate(self, messages, *, system_prompt, json_mode=False):
            if json_mode:
                return AICompletion(
                    content='{"title":"DSA Plan","summary":"Focused 2-week plan","weeks":[]}',
                    provider=self.name,
                    model=self.model,
                )
            return AICompletion(content="Paging splits memory into fixed-size pages.", provider=self.name, model=self.model)

    monkeypatch.setattr("app.modules.ai.router.get_ai_provider", lambda: FakeProvider())
    ok_job = alice_c.post("/api/v1/ai/jobs", json={"job_type": "learning_plan", "topic": "DSA"})
    assert ok_job.status_code == 202
    ok_state = alice_c.get(f"/api/v1/ai/jobs/{ok_job.json()['id']}").json()
    assert ok_state["status"] == "completed"
    assert ok_state["result_json"]["title"] == "DSA Plan"

    # Daily quota (3 requests/day) now exhausted -> 429
    over = alice_c.post("/api/v1/ai/jobs", json={"job_type": "concept_explanation", "topic": "Deadlocks"})
    assert over.status_code == 429
    assert over.json()["error"]["code"] == "ai_quota_exceeded"
