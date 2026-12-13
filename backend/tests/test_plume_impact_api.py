from fastapi.testclient import TestClient

from backend.main import app


def test_plume_ash_impact_endpoint_with_and_without_width() -> None:
    client = TestClient(app)

    # Tanpa corridor_half_width_m -> 200 with skipped_width_not_provided
    r_no_width = client.post(
        "/api/plume/ash-impact",
        json={"volcano_code": "SMR", "eruption_column_height_m_agl": 3000},
    )
    assert r_no_width.status_code == 200
    body_no = r_no_width.json()
    assert body_no["gis_analysis"]["status"] == "skipped_width_not_provided"
    assert body_no["gis_analysis"]["results"] == []

    # Dengan corridor_half_width_m & include_districts=False -> 200 with completed GIS
    r_with = client.post(
        "/api/plume/ash-impact",
        json={
            "volcano_code": "SMR",
            "eruption_column_height_m_agl": 3000,
            "corridor_half_width_m": 5000,
            "include_districts": False,
        },
    )
    assert r_with.status_code == 200
    body_with = r_with.json()
    assert body_with["gis_analysis"]["status"] == "completed"
    assert len(body_with["gis_analysis"]["results"]) == 3
    assert len(body_with["gis_analysis"]["results"][0]["gis_result"]["airports"]) == 12


def test_plume_ash_impact_validation_422_and_404() -> None:
    client = TestClient(app)

    for bad_width in [0, -50]:
        r = client.post(
            "/api/plume/ash-impact",
            json={
                "volcano_code": "SMR",
                "eruption_column_height_m_agl": 3000,
                "corridor_half_width_m": bad_width,
            },
        )
        assert r.status_code == 422

    r_404 = client.post(
        "/api/plume/ash-impact",
        json={
            "volcano_code": "UNKNOWN",
            "eruption_column_height_m_agl": 3000,
            "corridor_half_width_m": 5000,
        },
    )
    assert r_404.status_code == 404


def test_plume_ash_impact_in_swagger() -> None:
    client = TestClient(app)
    openapi = client.get("/openapi.json").json()
    assert "/api/plume/ash-impact" in openapi["paths"]
