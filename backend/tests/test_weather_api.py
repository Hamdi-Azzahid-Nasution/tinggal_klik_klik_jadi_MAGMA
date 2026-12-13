from fastapi.testclient import TestClient

from backend.main import app


def test_weather_endpoints_mock_mode() -> None:
    client = TestClient(app)

    r_status = client.get("/api/weather/status")
    assert r_status.status_code == 200
    assert r_status.json()["provider"] == "open_meteo"
    assert r_status.json()["mode"] == "mock"

    r_all = client.get("/api/weather/volcanoes")
    assert r_all.status_code == 200
    body_all = r_all.json()
    assert body_all["source_mode"] == "mock"
    assert body_all["count"] >= 1
    assert len(body_all["items"][0]["forecast"]) >= 4

    r_one = client.get("/api/weather/volcanoes/SMR")
    assert r_one.status_code == 200
    assert r_one.json()["volcano"]["code"] == "SMR"

    r_404 = client.get("/api/weather/volcanoes/UNKNOWN_CODE")
    assert r_404.status_code == 404
