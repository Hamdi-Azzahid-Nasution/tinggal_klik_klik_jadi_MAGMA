import asyncio
import math

import pytest
from pydantic import ValidationError

from backend.schemas.plume import PlumeInput
from backend.schemas.weather import (
    CurrentWeatherSchema,
    HourlyForecastItemSchema,
    PressureWindSchema,
    SurfaceWindSchema,
    WeatherVolcanoRef,
    WindLevelsSchema,
)
from backend.services.plume import (
    PlumeDataUnavailableError,
    PlumeValidationError,
    meteorological_to_bearing,
    project_plume,
    select_pressure_level_hpa,
)
from backend.services.weather.service import WeatherService


def _make_slot(ts: str, speed_700: float | None = 10.0, dir_700: float | None = 270.0) -> HourlyForecastItemSchema:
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
                "500hPa": PressureWindSchema(speed_ms=None, direction_deg=None, geopotential_height_m=None),
            }
        ),
    )


def _sample_forecast() -> list[HourlyForecastItemSchema]:
    return [
        _make_slot("2026-12-13T16:00+07:00", speed_700=10.0, dir_700=270.0),  # -> East (90°)
        _make_slot("2026-12-13T17:00+07:00", speed_700=10.0, dir_700=180.0),  # -> North (0°)
        _make_slot("2026-12-13T18:00+07:00", speed_700=10.0, dir_700=90.0),   # -> West (270°)
        _make_slot("2026-12-13T19:00+07:00", speed_700=10.0, dir_700=0.0),
    ]


@pytest.mark.parametrize(
    "wind_dir,expected_bearing",
    [(0.0, 180.0), (90.0, 270.0), (180.0, 0.0), (270.0, 90.0), (360.0, 180.0)],
)
def test_wind_direction_conversion(wind_dir: float, expected_bearing: float) -> None:
    assert meteorological_to_bearing(wind_dir) == expected_bearing


@pytest.mark.parametrize(
    "altitude_m,expected_hpa",
    [(1999.0, 850), (2000.0, 700), (5000.0, 700), (5001.0, 500)],
)
def test_pressure_level_mapping_boundaries(altitude_m: float, expected_hpa: int) -> None:
    assert select_pressure_level_hpa(altitude_m) == expected_hpa


def test_piecewise_advection_1h_2h_3h_with_direction_change() -> None:
    inp = PlumeInput(
        volcano_code="SMR",
        source_latitude=-8.108,
        source_longitude=112.92,
        volcano_elevation_m=1000.0,
        eruption_column_height_m_agl=2000.0,  # 3000m ASL -> 700 hPa
        weather_forecast=_sample_forecast(),
    )
    res = project_plume(inp)
    assert res.plume_altitude_m_asl == 3000.0
    assert res.pressure_level_hpa == 700
    assert len(res.projections) == 3

    p1, p2, p3 = res.projections
    # +1h: 10 m/s * 3600s East (90°)
    assert p1.forecast_horizon_hours == 1
    assert p1.forecast_timestamp == "2026-12-13T17:00+07:00"
    assert pytest.approx(p1.total_east_m, rel=1e-6) == 36000.0
    assert pytest.approx(p1.total_north_m, abs=1e-6) == 0.0
    assert pytest.approx(p1.distance_m, rel=1e-6) == 36000.0
    assert pytest.approx(p1.bearing_deg, abs=1e-6) == 90.0
    assert p1.projected_longitude > inp.source_longitude

    # +2h: 36000m East + 36000m North -> 45°
    assert p2.forecast_horizon_hours == 2
    assert p2.forecast_timestamp == "2026-12-13T18:00+07:00"
    assert pytest.approx(p2.distance_m, rel=1e-6) == math.hypot(36000.0, 36000.0)
    assert pytest.approx(p2.bearing_deg, abs=1e-6) == 45.0
    assert p2.projected_latitude > inp.source_latitude

    # +3h: 36000m East + 36000m North + 36000m West -> net 0m East, 36000m North (0°)
    assert p3.forecast_horizon_hours == 3
    assert p3.forecast_timestamp == "2026-12-13T19:00+07:00"
    assert pytest.approx(p3.total_east_m, abs=1e-6) == 0.0
    assert pytest.approx(p3.total_north_m, rel=1e-6) == 36000.0
    assert pytest.approx(p3.bearing_deg, abs=1e-6) == 0.0


def test_zero_wind_speed_keeps_source_coordinates() -> None:
    forecast = [_make_slot(f"2026-12-13T{16+h}:00+07:00", speed_700=0.0, dir_700=90.0) for h in range(4)]
    inp = PlumeInput(
        volcano_code="SMR",
        source_latitude=-8.108,
        source_longitude=112.92,
        volcano_elevation_m=1000.0,
        eruption_column_height_m_agl=2000.0,
        weather_forecast=forecast,
    )
    res = project_plume(inp)
    for proj in res.projections:
        assert proj.distance_m == 0.0
        assert proj.bearing_deg is None
        assert proj.projected_latitude == -8.108
        assert proj.projected_longitude == 112.92


def test_null_and_invalid_wind_errors() -> None:
    # Null wind speed
    f_null_spd = _sample_forecast()
    f_null_spd[0] = _make_slot("2026-12-13T16:00+07:00", speed_700=None, dir_700=90.0)
    with pytest.raises(PlumeDataUnavailableError):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=f_null_spd,
            )
        )

    # Null wind direction
    f_null_dir = _sample_forecast()
    f_null_dir[1] = _make_slot("2026-12-13T17:00+07:00", speed_700=5.0, dir_700=None)
    with pytest.raises(PlumeDataUnavailableError):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=f_null_dir,
            )
        )

    # Negative wind speed
    f_neg = _sample_forecast()
    f_neg[0] = _make_slot("2026-12-13T16:00+07:00", speed_700=-1.0, dir_700=90.0)
    with pytest.raises(PlumeValidationError):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=f_neg,
            )
        )

    # Invalid wind direction > 360
    with pytest.raises(PlumeValidationError):
        meteorological_to_bearing(361.0)


def test_no_silent_pressure_level_fallback() -> None:
    # 500 hPa is None in _make_slot -> must raise PlumeDataUnavailableError, not fall back to 700 hPa
    inp = PlumeInput(
        volcano_code="SMR",
        source_latitude=-8.108,
        source_longitude=112.92,
        volcano_elevation_m=3676.0,
        eruption_column_height_m_agl=3000.0,  # 6676m ASL -> 500 hPa
        weather_forecast=_sample_forecast(),
    )
    with pytest.raises(PlumeDataUnavailableError):
        project_plume(inp)


def test_timestamp_errors_non_chronological_duplicate_and_incomplete() -> None:
    # Non-chronological
    f_bad_order = _sample_forecast()
    f_bad_order[1], f_bad_order[2] = f_bad_order[2], f_bad_order[1]
    with pytest.raises(PlumeDataUnavailableError):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=f_bad_order,
            )
        )

    # Duplicate
    f_dup = _sample_forecast()
    f_dup[1] = _make_slot("2026-12-13T16:00+07:00")
    with pytest.raises(PlumeDataUnavailableError):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=f_dup,
            )
        )

    # Incomplete intervals (only 2 slots for +3h)
    with pytest.raises(PlumeDataUnavailableError):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=_sample_forecast()[:2],
            )
        )


def test_input_validation_coords_and_required_column_height() -> None:
    with pytest.raises(ValidationError):
        PlumeInput(
            volcano_code="SMR",
            source_latitude=95.0,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=_sample_forecast(),
        )

    with pytest.raises(ValidationError):
        PlumeInput(  # type: ignore[call-arg]
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            weather_forecast=_sample_forecast(),
        )


def test_integration_with_mock_weather_service() -> None:
    svc = WeatherService(mode="mock")
    volcano = WeatherVolcanoRef(code="SMR", name="Semeru", latitude=-8.108, longitude=112.92)
    weather = asyncio.run(svc.get_weather_for_volcano(volcano))

    res = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=volcano.latitude,
            source_longitude=volcano.longitude,
            volcano_elevation_m=3676.0,
            eruption_column_height_m_agl=2000.0,  # 5676m ASL -> 500 hPa
            weather_forecast=weather.forecast,
        )
    )
    assert res.pressure_level_hpa == 500
    assert len(res.projections) == 3
    assert all(p.distance_m > 0 for p in res.projections)


def test_30min_and_non_uniform_intervals_and_partial_horizons() -> None:
    # 30-min intervals supporting +1h, plus non-uniform 20m+40m for +2h, only requesting [1, 2]
    forecast = [
        _make_slot("2026-12-13T16:00+07:00", speed_700=10.0, dir_700=270.0),
        _make_slot("2026-12-13T16:30+07:00", speed_700=10.0, dir_700=270.0),
        _make_slot("2026-12-13T17:00+07:00", speed_700=10.0, dir_700=270.0),
        _make_slot("2026-12-13T17:20+07:00", speed_700=10.0, dir_700=270.0),
        _make_slot("2026-12-13T18:00+07:00", speed_700=10.0, dir_700=270.0),
    ]
    res = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=forecast,
            forecast_horizons_hours=[1, 2],
        )
    )
    assert [p.forecast_horizon_hours for p in res.projections] == [1, 2]
    assert len(res.projections[0].intervals_used) == 2
    assert pytest.approx(res.projections[0].distance_m, rel=1e-6) == 36000.0
    assert len(res.projections[1].intervals_used) == 4
    assert pytest.approx(res.projections[1].distance_m, rel=1e-6) == 72000.0


def test_90min_interval_missing_target_horizon_raises_error() -> None:
    forecast = [
        _make_slot("2026-12-13T16:00+07:00"),
        _make_slot("2026-12-13T17:30+07:00"),
        _make_slot("2026-12-13T19:00+07:00"),
    ]
    with pytest.raises(PlumeDataUnavailableError):
        project_plume(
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


def test_timezone_naive_and_offset_normalization() -> None:
    # Naive timestamp rejected
    f_naive = _sample_forecast()
    f_naive[0] = _make_slot("2026-12-13T16:00")
    with pytest.raises(PlumeDataUnavailableError):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=f_naive,
                forecast_horizons_hours=[1],
            )
        )

    # Naive forecast_base_timestamp rejected
    with pytest.raises((PlumeDataUnavailableError, ValidationError)):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=_sample_forecast(),
                forecast_base_timestamp="2026-12-13T16:00",
                forecast_horizons_hours=[1],
            )
        )

    # Different offsets representing same instant -> duplicate detected
    f_same_instant = [
        _make_slot("2026-12-13T16:00+07:00"),
        _make_slot("2026-12-13T09:00Z"),
    ]
    with pytest.raises(PlumeDataUnavailableError):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=f_same_instant,
                forecast_horizons_hours=[1],
            )
        )

    # forecast_base_timestamp in UTC matching +07:00 slot
    res = project_plume(
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=_sample_forecast(),
            forecast_base_timestamp="2026-12-13T09:00:00Z",
            forecast_horizons_hours=[1, 3],
        )
    )
    assert [p.forecast_horizon_hours for p in res.projections] == [1, 3]


@pytest.mark.parametrize("bad_val", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_inputs_rejected(bad_val: float) -> None:
    with pytest.raises(ValidationError):
        PlumeInput(
            volcano_code="SMR",
            source_latitude=bad_val,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=_sample_forecast(),
        )
    with pytest.raises(ValidationError):
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=bad_val,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=_sample_forecast(),
        )
    with pytest.raises(ValidationError):
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=bad_val,
            weather_forecast=_sample_forecast(),
        )

    f_nan_wind = _sample_forecast()
    f_nan_wind[0] = _make_slot("2026-12-13T16:00+07:00", speed_700=bad_val, dir_700=90.0)
    with pytest.raises(PlumeValidationError):
        project_plume(
            PlumeInput(
                volcano_code="SMR",
                source_latitude=-8.108,
                source_longitude=112.92,
                volcano_elevation_m=1000.0,
                eruption_column_height_m_agl=2000.0,
                weather_forecast=f_nan_wind,
                forecast_horizons_hours=[1],
            )
        )


@pytest.mark.parametrize("bad_horizon", [0, -1, 4])
def test_invalid_mvp_horizons_rejected(bad_horizon: int) -> None:
    with pytest.raises(ValidationError):
        PlumeInput(
            volcano_code="SMR",
            source_latitude=-8.108,
            source_longitude=112.92,
            volcano_elevation_m=1000.0,
            eruption_column_height_m_agl=2000.0,
            weather_forecast=_sample_forecast(),
            forecast_horizons_hours=[bad_horizon],
        )
