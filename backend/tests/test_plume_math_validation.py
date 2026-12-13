import math

import pytest

from backend.schemas.plume import PlumeInput
from backend.schemas.weather import (
    CurrentWeatherSchema,
    HourlyForecastItemSchema,
    PressureWindSchema,
    SurfaceWindSchema,
    WindLevelsSchema,
)
from backend.services.plume import meteorological_to_bearing, project_plume


def _slot(ts: str, speed_700: float, dir_700: float) -> HourlyForecastItemSchema:
    return HourlyForecastItemSchema(
        timestamp=ts,
        current_weather=CurrentWeatherSchema(),
        wind_levels=WindLevelsSchema(
            **{
                "10m": SurfaceWindSchema(speed_ms=3.0, direction_deg=180.0),
                "80m": SurfaceWindSchema(speed_ms=4.0, direction_deg=180.0),
                "120m": SurfaceWindSchema(speed_ms=5.0, direction_deg=180.0),
                "850hPa": PressureWindSchema(speed_ms=speed_700, direction_deg=dir_700, geopotential_height_m=1500.0),
                "700hPa": PressureWindSchema(speed_ms=speed_700, direction_deg=dir_700, geopotential_height_m=3140.0),
                "500hPa": PressureWindSchema(speed_ms=speed_700, direction_deg=dir_700, geopotential_height_m=5860.0),
            }
        ),
    )


@pytest.mark.parametrize(
    "elev,col,expected_asl,expected_hpa",
    [
        (1000.0, 900.0, 1900.0, 850),
        (1000.0, 1000.0, 2000.0, 700),
        (1000.0, 3000.0, 4000.0, 700),
        (1000.0, 4000.0, 5000.0, 700),
        (1000.0, 4001.0, 5001.0, 500),
    ],
)
def test_pressure_level_mapping_table(
    elev: float, col: float, expected_asl: float, expected_hpa: int
) -> None:
    forecast = [_slot(f"2026-12-13T{16+h}:00:00+07:00", 10.0, 270.0) for h in range(2)]
    res = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=elev,
            eruption_column_height_m_agl=col,
            weather_forecast=forecast,
            forecast_horizons_hours=[1],
        )
    )
    assert res.plume_altitude_m_asl == expected_asl
    assert res.pressure_level_hpa == expected_hpa


@pytest.mark.parametrize(
    "wind_from,expected_bearing",
    [(45.0, 225.0), (135.0, 315.0), (225.0, 45.0), (315.0, 135.0)],
)
def test_intercardinal_wind_directions(wind_from: float, expected_bearing: float) -> None:
    assert meteorological_to_bearing(wind_from) == expected_bearing


@pytest.mark.parametrize(
    "wind_from,exp_bearing,exp_east,exp_north",
    [
        (270.0, 90.0, 36000.0, 0.0),
        (90.0, 270.0, -36000.0, 0.0),
        (0.0, 180.0, 0.0, -36000.0),
        (180.0, 0.0, 0.0, 36000.0),
    ],
)
def test_cardinal_analytical_displacement(
    wind_from: float, exp_bearing: float, exp_east: float, exp_north: float
) -> None:
    forecast = [
        _slot("2026-12-13T16:00:00+07:00", 10.0, wind_from),
        _slot("2026-12-13T17:00:00+07:00", 10.0, wind_from),
    ]
    res = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=forecast,
            forecast_horizons_hours=[1],
        )
    )
    p = res.projections[0]
    assert pytest.approx(p.bearing_deg, abs=1e-6) == exp_bearing
    assert pytest.approx(p.total_east_m, abs=1e-6) == exp_east
    assert pytest.approx(p.total_north_m, abs=1e-6) == exp_north
    assert pytest.approx(p.distance_m, abs=1e-6) == 36000.0
    assert -90.0 <= p.projected_latitude <= 90.0
    assert -180.0 <= p.projected_longitude <= 180.0
    assert math.isfinite(p.projected_latitude) and math.isfinite(p.projected_longitude)


def test_invariance_double_speed_and_opposite_direction() -> None:
    f1 = [_slot("2026-12-13T16:00:00+07:00", 5.0, 225.0), _slot("2026-12-13T17:00:00+07:00", 5.0, 225.0)]
    f2 = [_slot("2026-12-13T16:00:00+07:00", 10.0, 225.0), _slot("2026-12-13T17:00:00+07:00", 10.0, 225.0)]
    f_opp = [_slot("2026-12-13T16:00:00+07:00", 5.0, 45.0), _slot("2026-12-13T17:00:00+07:00", 5.0, 45.0)]

    def run_one(fc):
        return project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=fc,
                forecast_horizons_hours=[1],
            )
        ).projections[0]

    p1, p2, p_opp = run_one(f1), run_one(f2), run_one(f_opp)
    assert pytest.approx(p2.distance_m, rel=1e-6) == 2.0 * p1.distance_m
    assert pytest.approx(p_opp.total_east_m, abs=1e-6) == -p1.total_east_m
    assert pytest.approx(p_opp.total_north_m, abs=1e-6) == -p1.total_north_m
