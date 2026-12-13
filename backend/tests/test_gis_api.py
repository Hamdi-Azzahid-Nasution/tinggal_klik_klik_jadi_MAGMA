from fastapi.testclient import TestClient

from backend.main import app


def test_gis_status_endpoint() -> None:
    client = TestClient(app)
    res = client.get("/api/gis/status")
    assert res.status_code == 200
    body = res.json()
    assert body["service_status"] == "ready"
    assert body["engine_importable"] is True
    assert all(body["dependencies"].values())
    assert len(body["datasets"]) == 3


def test_gis_ash_impact_endpoint_without_90mb_districts() -> None:
    client = TestClient(app)
    payload = {
        "ash_polygon_geojson": {
            "type": "Polygon",
            "coordinates": [[[112.68, -7.96], [112.75, -7.96], [112.75, -7.90], [112.68, -7.90], [112.68, -7.96]]],
        },
        "source_coord_lon_lat": [112.714, -7.926],
        "include_districts": False,
    }
    res = client.post("/api/gis/ash-impact", json=payload)
    assert res.status_code == 200
    body = res.json()
    assert body["ash_geometry_type"] == "Polygon"
    assert len(body["airports"]) == 12
    assert body["districts_geojson"]["type"] == "FeatureCollection"
