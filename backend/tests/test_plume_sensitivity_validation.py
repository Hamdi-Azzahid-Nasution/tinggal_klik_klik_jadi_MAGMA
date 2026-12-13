import math

import pytest
from pyproj import Geod

from backend.schemas.plume import PlumeInput
from backend.schemas.weather import (
    CurrentWeatherSchema,
    HourlyForecastItemSchema,
    PressureWindSchema,
    SurfaceWindSchema,
    WindLevelsSchema,
)
from backend.services.plume import project_plume

_GEOD = Geod(ellps="WGS84")
_SRC_LAT = -8.108
_SRC_LON = 112.92


def _slot_multi(
    ts: str,
    s850: float = 5.0,
    d850: float = 90.0,
    s700: float = 10.0,
    d700: float = 270.0,
    s500: float = 20.0,
    d500: float = 180.0,
) -> HourlyForecastItemSchema:
    return HourlyForecastItemSchema(
        timestamp=ts,
        current_weather=CurrentWeatherSchema(),
        wind_levels=WindLevelsSchema(
            **{
                "10m": SurfaceWindSchema(speed_ms=3.0, direction_deg=180.0),
                "80m": SurfaceWindSchema(speed_ms=4.0, direction_deg=180.0),
                "120m": SurfaceWindSchema(speed_ms=5.0, direction_deg=180.0),
                "850hPa": PressureWindSchema(speed_ms=s850, direction_deg=d850, geopotential_height_m=1500.0),
                "700hPa": PressureWindSchema(speed_ms=s700, direction_deg=d700, geopotential_height_m=3140.0),
                "500hPa": PressureWindSchema(speed_ms=s500, direction_deg=d500, geopotential_height_m=5860.0),
            }
        ),
    )


def test_wind_speed_sensitivity_monotonic_and_linear() -> None:
    speeds = [0.0, 5.0, 10.0, 20.0, 40.0, 60.0]
    distances = []
    for spd in speeds:
        fc = [_slot_multi(f"2026-12-13T{16+h}:00:00+07:00", s700=spd, d700=270.0) for h in range(2)]
        p = project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=_SRC_LAT,
                source_longitude=_SRC_LON,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=fc,
                forecast_horizons_hours=[1],
            )
        ).projections[0]
        assert pytest.approx(p.distance_m, abs=1e-6) == spd * 3600.0
        assert math.isfinite(p.projected_latitude) and math.isfinite(p.projected_longitude)
        if spd > 0:
            assert pytest.approx(p.bearing_deg, abs=1e-6) == 90.0
            _, _, geod_dist = _GEOD.inv(_SRC_LON, _SRC_LAT, p.projected_longitude, p.projected_latitude)
            assert pytest.approx(geod_dist, abs=0.05) == p.distance_m
        distances.append(p.distance_m)

    assert all(distances[i] < distances[i + 1] for i in range(len(distances) - 1))


def test_wind_direction_circular_boundary_0_360() -> None:
    def run_dir(deg: float):
        fc = [_slot_multi(f"2026-12-13T{16+h}:00:00+07:00", s700=10.0, d700=deg) for h in range(2)]
        return project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=_SRC_LAT,
                source_longitude=_SRC_LON,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=fc,
                forecast_horizons_hours=[1],
            )
        ).projections[0]

    p0 = run_dir(0.0)
    p360 = run_dir(360.0)
    _, _, diff_0_360 = _GEOD.inv(p0.projected_longitude, p0.projected_latitude, p360.projected_longitude, p360.projected_latitude)
    assert diff_0_360 < 1e-6

    p359_9 = run_dir(359.9)
    p0_1 = run_dir(0.1)
    _, _, diff_near = _GEOD.inv(
        p359_9.projected_longitude, p359_9.projected_latitude, p0_1.projected_longitude, p0_1.projected_latitude
    )
    # 0.2 deg difference over 36 km -> ~125.6 m
    assert diff_near < 150.0


def test_duration_horizon_sensitivity_1h_2h_3h() -> None:
    fc = [_slot_multi(f"2026-12-13T{16+h}:00:00+07:00", s700=10.0, d700=270.0) for h in range(4)]
    res = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=_SRC_LAT,
            source_longitude=_SRC_LON,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=fc,
            forecast_horizons_hours=[1, 2, 3],
        )
    )
    d1, d2, d3 = [p.distance_m for p in res.projections]
    assert pytest.approx(d1, abs=1e-6) == 36000.0
    assert pytest.approx(d2, abs=1e-6) == 72000.0
    assert pytest.approx(d3, abs=1e-6) == 108000.0
    assert d1 < d2 < d3


def test_opposing_wind_intervals_cancel_displacement() -> None:
    fc = [
        _slot_multi("2026-12-13T16:00:00+07:00", s700=10.0, d700=270.0),
        _slot_multi("2026-12-13T17:00:00+07:00", s700=10.0, d700=90.0),
        _slot_multi("2026-12-13T18:00:00+07:00", s700=10.0, d700=0.0),
    ]
    res = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=_SRC_LAT,
            source_longitude=_SRC_LON,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=fc,
            forecast_horizons_hours=[1, 2],
        )
    )
    assert pytest.approx(res.projections[0].distance_m, abs=1e-6) == 36000.0
    assert pytest.approx(res.projections[1].distance_m, abs=1e-6) == 0.0
    _, _, return_dist = _GEOD.inv(
        _SRC_LON,
        _SRC_LAT,
        res.projections[1].projected_longitude,
        res.projections[1].projected_latitude,
    )
    assert return_dist < 1e-6


def test_column_height_crossing_pressure_boundaries_is_discrete() -> None:
    fc = [
        _slot_multi(f"2026-12-13T{16+h}:00:00+07:00", s850=5.0, d850=90.0, s700=10.0, d700=270.0, s500=20.0, d500=180.0)
        for h in range(2)
    ]

    def run_col(col_m: float):
        return project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=_SRC_LAT,
                source_longitude=_SRC_LON,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=col_m,
                weather_forecast=fc,
                forecast_horizons_hours=[1],
            )
        )

    r_850 = run_col(999.0)   # 1999m ASL -> 850 hPa (5 m/s)
    r_700 = run_col(1000.0)  # 2000m ASL -> 700 hPa (10 m/s)
    r_500 = run_col(4001.0)  # 5001m ASL -> 500 hPa (20 m/s)

    assert r_850.pressure_level_hpa == 850 and pytest.approx(r_850.projections[0].distance_m, abs=1e-6) == 18000.0
    assert r_700.pressure_level_hpa == 700 and pytest.approx(r_700.projections[0].distance_m, abs=1e-6) == 36000.0
    assert r_500.pressure_level_hpa == 500 and pytest.approx(r_500.projections[0].distance_m, abs=1e-6) == 72000.0


@pytest.mark.parametrize("factor", [0.8, 0.9, 1.1, 1.2])
def test_wind_speed_percentage_perturbation_sensitivity(factor: float) -> None:
    base_fc = [_slot_multi(f"2026-12-13T{16+h}:00:00+07:00", s700=10.0, d700=270.0) for h in range(2)]
    pert_fc = [_slot_multi(f"2026-12-13T{16+h}:00:00+07:00", s700=10.0 * factor, d700=270.0) for h in range(2)]

    d_base = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=_SRC_LAT,
            source_longitude=_SRC_LON,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=base_fc,
            forecast_horizons_hours=[1],
        )
    ).projections[0].distance_m

    d_pert = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=_SRC_LAT,
            source_longitude=_SRC_LON,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=pert_fc,
            forecast_horizons_hours=[1],
        )
    ).projections[0].distance_m

    assert pytest.approx(d_pert, rel=1e-6) == d_base * factor
