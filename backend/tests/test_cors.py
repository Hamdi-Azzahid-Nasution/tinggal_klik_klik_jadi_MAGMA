import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.plume import plume_impact_service


def test_cors_health_200_and_404() -> None:
    client = TestClient(app)

    r_health = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r_health.status_code == 200
    assert r_health.headers.get("access-control-allow-origin") == "http://localhost:5173"

    r_404 = client.post(
        "/api/plume/ash-impact",
        headers={"Origin": "http://localhost:5173"},
        json={"volcano_code": "UNKNOWN", "eruption_column_height_m_agl": 3000},
    )
    assert r_404.status_code == 404
    assert r_404.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_unhandled_500_has_allow_origin_and_no_traceback_leak(monkeypatch: pytest.MonkeyPatch) -> None:
    async def boom(_req):
        raise RuntimeError("Unexpected internal failure with secret_token_123")

    monkeypatch.setattr(plume_impact_service, "analyze", boom)
    client = TestClient(app, raise_server_exceptions=False)

    res = client.post(
        "/api/plume/ash-impact",
        headers={"Origin": "http://localhost:5173"},
        json={"volcano_code": "SMR", "eruption_column_height_m_agl": 3000},
    )
    assert res.status_code == 500
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    body = res.json()
    assert body == {"detail": "Internal server error"}
    assert "secret_token_123" not in res.text
    assert "Traceback" not in res.text


def test_cors_disallowed_origin_and_preflight() -> None:
    client = TestClient(app)

    r_disallowed = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
    assert r_disallowed.status_code == 200
    assert r_disallowed.headers.get("access-control-allow-origin") is None

    r_preflight = client.options(
        "/api/plume/ash-impact",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r_preflight.status_code == 200
    assert r_preflight.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
