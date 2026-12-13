from fastapi.testclient import TestClient

from backend.main import app


def test_plume_project_endpoint_success_and_no_polygons() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/plume/project",
        json={
            "volcano_code": "SMR",
            "eruption_column_height_m_agl": 3000,
            "forecast_horizons_hours": [1, 2, 3],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["volcano"]["code"] == "SMR"
    assert body["volcano"]["source_mode"] == "mock"
    assert body["weather_metadata"]["weather_source_mode"] == "mock"
    assert len(body["projections"]) == 3
    assert [p["forecast_horizon_hours"] for p in body["projections"]] == [1, 2, 3]
    # Pastikan tidak ada Polygon atau MultiPolygon
    raw_text = res.text
    assert "Polygon" not in raw_text
    assert "MultiPolygon" not in raw_text


def test_plume_project_validation_errors_422() -> None:
    client = TestClient(app)

    # Missing eruption_column_height_m_agl
    r1 = client.post("/api/plume/project", json={"volcano_code": "SMR"})
    assert r1.status_code == 422

    # Zero column height
    r2 = client.post("/api/plume/project", json={"volcano_code": "SMR", "eruption_column_height_m_agl": 0})
    assert r2.status_code == 422

    # Negative column height
    r3 = client.post("/api/plume/project", json={"volcano_code": "SMR", "eruption_column_height_m_agl": -100})
    assert r3.status_code == 422

    # Invalid horizon
    r4 = client.post(
        "/api/plume/project",
        json={"volcano_code": "SMR", "eruption_column_height_m_agl": 2000, "forecast_horizons_hours": [4]},
    )
    assert r4.status_code == 422


def test_plume_project_volcano_not_found_404() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/plume/project",
        json={"volcano_code": "UNKNOWN", "eruption_column_height_m_agl": 2000},
    )
    assert res.status_code == 404


def test_plume_endpoint_in_swagger() -> None:
    client = TestClient(app)
    openapi = client.get("/openapi.json").json()
    assert "/api/plume/project" in openapi["paths"]


def test_plume_api_timestamp_validation_422() -> None:
    client = TestClient(app)

    # Naive timestamp -> 422
    r_naive = client.post(
        "/api/plume/project",
        json={
            "volcano_code": "SMR",
            "eruption_column_height_m_agl": 2000,
            "forecast_base_timestamp": "2026-12-13T16:00:00",
        },
    )
    assert r_naive.status_code == 422

    # Invalid format -> 422
    r_invalid = client.post(
        "/api/plume/project",
        json={
            "volcano_code": "SMR",
            "eruption_column_height_m_agl": 2000,
            "forecast_base_timestamp": "invalid-ts",
        },
    )
    assert r_invalid.status_code == 422

    # Valid ISO-8601 with Z but not matching any forecast slot -> 422
    r_mismatch = client.post(
        "/api/plume/project",
        json={
            "volcano_code": "SMR",
            "eruption_column_height_m_agl": 2000,
            "forecast_base_timestamp": "2099-01-01T00:00:00Z",
        },
    )
    assert r_mismatch.status_code == 422
