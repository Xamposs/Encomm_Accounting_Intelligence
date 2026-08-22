from __future__ import annotations


def test_liveness_is_ok_without_dependencies(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "encomm-api"
    assert body["version"] == "0.1.0"


def test_api_health_shape_and_degraded_redis(client) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"  # redis is unreachable in tests
    assert body["version"] == "0.1.0"
    checks = body["checks"]
    assert set(checks) == {"api", "postgresql", "redis"}
    assert checks["api"]["status"] == "ok"
    # In-memory SQLite answers the SELECT 1 probe.
    assert checks["postgresql"]["status"] == "ok"
    assert checks["postgresql"]["latency_ms"] is not None
    # Redis on an unused loopback port fails fast -> structured "unavailable".
    assert checks["redis"]["status"] == "unavailable"
    assert checks["redis"]["message"] == "redis check failed"


def test_unknown_v1_path_is_404(client) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404


def test_openapi_documentation_is_served(client) -> None:
    assert client.get("/api/v1/openapi.json").status_code == 200


def test_cors_allows_configured_frontend_origin(client) -> None:
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_auth_skeleton_is_declared_but_not_implemented(client) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@demo.gr", "password": "synthetic-pass-123"},
    )
    assert response.status_code == 501
    body = response.json()
    assert body["error"]["code"] == "not_implemented"