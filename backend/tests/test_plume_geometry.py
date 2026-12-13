import pytest
from shapely.geometry import shape

from backend.schemas.plume import PlumeInput
from backend.schemas.weather import (
    CurrentWeatherSchema,
    HourlyForecastItemSchema,
    PressureWindSchema,
    SurfaceWindSchema,
    WindLevelsSchema,
)
from backend.services.plume import PlumeValidationError, build_plume_geometry, project_plume


def _slot(ts: str, speed_700: float, dir_700: float) -> HourlyForecastItemSchema:
    return HourlyForecastItemSchema(
        timestamp=ts,
        current_weather=CurrentWeatherSchema(),
        wind_levels=WindLevelsSchema(
            **{
                "10m": SurfaceWindSchema(speed_ms=3.0, direction_deg=180.0),
                "80m": SurfaceWindSchema(speed_ms=4.0, direction_deg=180.0),
                "120m": SurfaceWindSchema(speed_ms=5.0, direction_deg=180.0),
                "850hPa": PressureWindSchema(speed_ms=6.0, direction_deg=90.0, geopotential_height_m=1500.0),
                "700hPa": PressureWindSchema(speed_ms=speed_700, direction_deg=dir_700, geopotential_height_m=3140.0),
                "500hPa": PressureWindSchema(speed_ms=10.0, direction_deg=270.0, geopotential_height_m=5860.0),
            }
        ),
    )


def _curved_projection():
    forecast = [
        _slot("2026-12-13T16:00+07:00", 10.0, 270.0),  # -> East
        _slot("2026-12-13T17:00+07:00", 10.0, 180.0),  # -> North
        _slot("2026-12-13T18:00+07:00", 10.0, 90.0),   # -> West
        _slot("2026-12-13T19:00+07:00", 10.0, 0.0),
    ]
    return project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=forecast,
        )
    )


def test_points_and_linestrings_without_width() -> None:
    proj_res = _curved_projection()
    geom_res = build_plume_geometry(proj_res, corridor_half_width_m=None)

    assert geom_res.corridor_generated is False
    assert geom_res.corridor_status == "not_generated_width_not_provided"
    fc = geom_res.feature_collection
    assert fc["type"] == "FeatureCollection"

    points = [f for f in fc["features"] if f["geometry"]["type"] == "Point"]
    lines = [f for f in fc["features"] if f["geometry"]["type"] == "LineString"]
    polys = [f for f in fc["features"] if f["geometry"]["type"] in ("Polygon", "MultiPolygon")]

    assert len(points) == 3
    assert len(lines) == 3
    assert len(polys) == 0

    for h_idx, pt in enumerate(points):
        p = proj_res.projections[h_idx]
        assert pt["geometry"]["coordinates"] == [p.projected_longitude, p.projected_latitude]
        assert pt["properties"]["geometry_semantics"] == "projected_plume_position"
        assert pt["properties"]["is_observed_footprint"] is False

    # LineString +1h (2 vertices), +2h (3 vertices), +3h (4 vertices)
    assert len(lines[0]["geometry"]["coordinates"]) == 2
    assert len(lines[1]["geometry"]["coordinates"]) == 3
    assert len(lines[2]["geometry"]["coordinates"]) == 4
    for h_idx, ln in enumerate(lines):
        p = proj_res.projections[h_idx]
        assert ln["geometry"]["coordinates"][-1] == pytest.approx(
            [p.projected_longitude, p.projected_latitude], abs=1e-5
        )
        assert ln["properties"]["geometry_semantics"] == "plume_trajectory"


def test_stationary_plume_produces_points_only() -> None:
    forecast = [_slot(f"2026-12-13T{16+h}:00+07:00", 0.0, 90.0) for h in range(4)]
    proj_res = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=forecast,
        )
    )
    geom_res = build_plume_geometry(proj_res, corridor_half_width_m=5000.0)
    assert geom_res.corridor_generated is False
    assert geom_res.corridor_status == "not_generated_stationary_plume"
    assert geom_res.stationary_horizons == [1, 2, 3]
    assert all(f["geometry"]["type"] == "Point" for f in geom_res.feature_collection["features"])


def test_corridor_polygon_generated_with_explicit_width_and_valid_wgs84() -> None:
    proj_res = _curved_projection()
    geom_res = build_plume_geometry(proj_res, corridor_half_width_m=5000.0)

    assert geom_res.corridor_generated is True
    assert geom_res.corridor_status == "generated"
    assert geom_res.corridor_half_width_m == 5000.0
    assert geom_res.corridor_width_m == 10000.0

    polys = [f for f in geom_res.feature_collection["features"] if f["geometry"]["type"] in ("Polygon", "MultiPolygon")]
    assert len(polys) == 3

    areas = []
    for poly_feat in polys:
        geom = shape(poly_feat["geometry"])
        assert geom.is_valid
        assert not geom.is_empty
        areas.append(geom.area)
        props = poly_feat["properties"]
        assert props["geometry_semantics"] == "operational_trajectory_corridor"
        assert props["corridor_half_width_m"] == 5000.0
        assert props["corridor_width_m"] == 10000.0
        assert props["width_source"] == "explicit_user_input"
        assert props["is_observed_footprint"] is False
        assert props["is_dispersion_footprint"] is False

    # +1h < +2h < +3h area
    assert areas[0] < areas[1] < areas[2]


@pytest.mark.parametrize("bad_width", [0.0, -100.0, float("nan"), float("inf"), float("-inf")])
def test_invalid_corridor_width_rejected(bad_width: float) -> None:
    proj_res = _curved_projection()
    with pytest.raises(PlumeValidationError):
        build_plume_geometry(proj_res, corridor_half_width_m=bad_width)


def test_teardrop_corridor_tapers_at_source_and_widens_downwind() -> None:
    from shapely.geometry import Point

    forecast = [_slot(f"2026-12-13T{16+h}:00+07:00", 10.0, 270.0) for h in range(4)]  # straight East
    proj_res = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=forecast,
        )
    )
    geom_res = build_plume_geometry(proj_res, corridor_half_width_m=10000.0)
    polys = [f for f in geom_res.feature_collection["features"] if f["geometry"]["type"] in ("Polygon", "MultiPolygon")]
    assert len(polys) == 3

    p1 = shape(polys[0]["geometry"])
    assert polys[0]["properties"]["corridor_shape"] == "teardrop_tapered"
    # Ujung sumber runcing: tidak melebar ke belakang (barat) dari gunung sumber
    min_lon, _, _, _ = p1.bounds
    assert min_lon == pytest.approx(112.92, abs=1e-4)
    # Titik sumber berada di batas poligon
    assert p1.boundary.distance(Point(112.92, -8.108)) < 1e-4
