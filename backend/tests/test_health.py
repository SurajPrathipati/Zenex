from fastapi.testclient import TestClient


def test_liveness_returns_alive(client: TestClient) -> None:
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "alive"
    assert "version" in body
    assert response.headers.get("X-Request-ID")


def test_meta_returns_platform_identity(client: TestClient) -> None:
    response = client.get("/api/v1/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Zenex 2.0"
    assert body["tagline"] == "Learn Together. Grow Together."
    assert body["architecture"] == "modular-monolith"


def test_health_overview_ok_when_dependencies_healthy(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(
        "app.modules.health.router.check_database_health",
        lambda: {"status": "ok", "latency_ms": 1.2, "error": None},
    )
    monkeypatch.setattr(
        "app.modules.health.router.check_redis_health",
        lambda: {"status": "ok", "latency_ms": 0.6, "error": None},
    )

    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"]["database"]["status"] == "ok"
    assert body["checks"]["redis"]["status"] == "ok"


def test_readiness_returns_503_when_dependency_fails(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(
        "app.modules.health.router.check_database_health",
        lambda: {"status": "error", "latency_ms": None, "error": "OperationalError"},
    )
    monkeypatch.setattr(
        "app.modules.health.router.check_redis_health",
        lambda: {"status": "ok", "latency_ms": 0.5, "error": None},
    )

    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["database"]["error"] == "OperationalError"


def test_not_found_uses_unified_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "http_404"
    assert "request_id" in body["error"]


def test_cors_allows_configured_frontend_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/health/live",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_custom_request_id_is_propagated(client: TestClient) -> None:
    response = client.get(
        "/api/v1/health/live",
        headers={"X-Request-ID": "trace-zenex-123"},
    )
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") == "trace-zenex-123"
