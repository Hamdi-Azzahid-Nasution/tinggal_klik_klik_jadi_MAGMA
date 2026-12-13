from fastapi.testclient import TestClient

from backend.main import app


def test_air_quality_endpoints_mock_mode() -> None:
    client = TestClient(app)

    r_status = client.get("/api/air-quality/status")
    assert r_status.status_code == 200
    assert r_status.json()["provider"] == "open_meteo"
    assert r_status.json()["mode"] == "mock"

    r_all = client.get("/api/air-quality/volcanoes")
    assert r_all.status_code == 200
    body = r_all.json()
    assert body["source_mode"] == "mock"
    assert body["count"] >= 1
    assert len(body["items"][0]["hourly"]) == 4

    r_one = client.get("/api/air-quality/volcanoes/SMR")
    assert r_one.status_code == 200
    assert r_one.json()["volcano"]["code"] == "SMR"

    r_404 = client.get("/api/air-quality/volcanoes/UNKNOWN_CODE")
    assert r_404.status_code == 404
