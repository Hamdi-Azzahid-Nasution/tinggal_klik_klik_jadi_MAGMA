import math
from datetime import datetime, timedelta, timezone
from typing import Literal

from pyproj import Geod

from backend.schemas.plume import (
    PlumeHorizonProjection,
    PlumeInput,
    PlumeIntervalDetail,
    PlumeModelMetadata,
    PlumeProjectionResult,
    PlumeSourceCoordinates,
)
from backend.schemas.weather import HourlyForecastItemSchema, PressureWindSchema
from backend.services.plume.exceptions import (
    PlumeDataUnavailableError,
    PlumeValidationError,
)

_WGS84_GEOD = Geod(ellps="WGS84")

_MODEL_ASSUMPTIONS = [
    "Horizontal wind advection using piecewise hourly intervals (delta_east = v * sin(bearing) * dt, delta_north = v * cos(bearing) * dt).",
    "Pressure level selected by MVP altitude rule (<2000m ASL: 850 hPa; 2000-5000m ASL: 700 hPa; >5000m ASL: 500 hPa) without vertical interpolation.",
    "Meteorological wind direction (origin) converted to plume movement bearing via (wind_dir + 180) mod 360.",
    "Geodesic destination coordinates computed on WGS84 ellipsoid.",
]

_MODEL_LIMITATIONS = [
    "Estimates horizontal translation by wind only; not a full atmospheric dispersion or eruption physics simulation.",
    "Does not model ash emission rate, particle size distribution, gravitational settling/sedimentation, or deposition thickness.",
    "Does not model atmospheric turbulence, continuous vertical wind shear, or local topographic effects.",
    "Weather forecast inputs from Open-Meteo carry numerical weather prediction uncertainty.",
    "Assumes spatially uniform wind conditions along the plume trajectory, using forecast wind data sampled at the volcano source location.",
]


def select_pressure_level_hpa(plume_altitude_m_asl: float) -> Literal[850, 700, 500]:
    """Memilih pressure level berdasarkan aturan operasional MVP (meter ASL)."""
    if plume_altitude_m_asl < 2000.0:
        return 850
    if plume_altitude_m_asl <= 5000.0:
        return 700
    return 500


def meteorological_to_bearing(wind_direction_deg: float) -> float:
    """Mengonversi arah angin meteorologis (arah asal) ke bearing tujuan (0 <= bearing < 360)."""
    if not math.isfinite(wind_direction_deg) or wind_direction_deg < 0.0 or wind_direction_deg > 360.0:
        raise PlumeValidationError(
            f"Invalid wind_direction_deg: {wind_direction_deg}. Must be between 0 and 360 degrees."
        )
    bearing = (wind_direction_deg + 180.0) % 360.0
    if bearing == 360.0:
        bearing = 0.0
    return bearing


def _parse_iso_timestamp(ts: str) -> datetime:
    try:
        dt = datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise PlumeDataUnavailableError(f"Invalid forecast timestamp format: '{ts}'") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise PlumeDataUnavailableError(f"Forecast timestamp must be timezone-aware: '{ts}'")
    return dt.astimezone(timezone.utc)


def _extract_pressure_wind(
    slot: HourlyForecastItemSchema,
    pressure_hpa: Literal[850, 700, 500],
) -> PressureWindSchema:
    if pressure_hpa == 850:
        return slot.wind_levels.level_850hPa
    if pressure_hpa == 700:
        return slot.wind_levels.level_700hPa
    return slot.wind_levels.level_500hPa


def project_plume(inp: PlumeInput) -> PlumeProjectionResult:
    """Menghitung proyeksi arah dan perpindahan plume berbasis piecewise hourly advection."""
    plume_altitude_m_asl = inp.volcano_elevation_m + inp.eruption_column_height_m_agl
    if not math.isfinite(plume_altitude_m_asl):
        raise PlumeValidationError("plume_altitude_m_asl must be finite")
    pressure_hpa = select_pressure_level_hpa(plume_altitude_m_asl)

    # Validasi kronologi dan duplikasi timestamp pada weather_forecast (setelah normalisasi UTC)
    parsed_times: list[datetime] = []
    for slot in inp.weather_forecast:
        dt = _parse_iso_timestamp(slot.timestamp)
        if parsed_times:
            if dt == parsed_times[-1]:
                raise PlumeDataUnavailableError(f"Duplicate forecast timestamp detected: '{slot.timestamp}'")
            if dt < parsed_times[-1]:
                raise PlumeDataUnavailableError(
                    f"Non-chronological forecast timestamps: '{inp.weather_forecast[len(parsed_times)-1].timestamp}' -> '{slot.timestamp}'"
                )
        parsed_times.append(dt)

    # Tentukan indeks awal (t0)
    start_idx = 0
    if inp.forecast_base_timestamp is not None:
        base_dt = _parse_iso_timestamp(inp.forecast_base_timestamp)
        matches = [i for i, dt in enumerate(parsed_times) if dt == base_dt]
        if not matches:
            raise PlumeDataUnavailableError(
                f"forecast_base_timestamp '{inp.forecast_base_timestamp}' not found in weather_forecast"
            )
        start_idx = matches[0]
    else:
        base_dt = parsed_times[0]

    requested_horizons = sorted(set(inp.forecast_horizons_hours))
    for h in requested_horizons:
        if h not in (1, 2, 3):
            raise PlumeValidationError(f"Invalid horizon {h}; MVP only supports 1, 2, or 3 hours")

    # Pastikan setiap target timestamp tersedia secara eksplisit
    target_indices: dict[int, int] = {}
    for horizon in requested_horizons:
        target_dt = base_dt + timedelta(hours=horizon)
        matches = [i for i, dt in enumerate(parsed_times) if dt == target_dt]
        if not matches:
            raise PlumeDataUnavailableError(
                f"Target timestamp '{target_dt.isoformat()}' for +{horizon}h horizon not found in weather_forecast"
            )
        target_indices[horizon] = matches[0]

    max_target_idx = max(target_indices.values())
    if max_target_idx <= start_idx:
        raise PlumeDataUnavailableError("Target horizon timestamp must be after base timestamp")

    # Hitung perpindahan per interval [t_i -> t_{i+1}] hingga max_target_idx
    interval_details: list[PlumeIntervalDetail] = []
    for idx in range(start_idx, max_target_idx):
        slot_start = inp.weather_forecast[idx]
        slot_end = inp.weather_forecast[idx + 1]
        dt_start = parsed_times[idx]
        dt_end = parsed_times[idx + 1]
        duration_seconds = (dt_end - dt_start).total_seconds()
        if duration_seconds <= 0:
            raise PlumeDataUnavailableError(
                f"Invalid interval duration ({duration_seconds}s) between '{slot_start.timestamp}' and '{slot_end.timestamp}'"
            )

        wind = _extract_pressure_wind(slot_start, pressure_hpa)
        if wind.speed_ms is None:
            raise PlumeDataUnavailableError(
                f"Wind speed is unavailable (null) at {pressure_hpa} hPa for timestamp '{slot_start.timestamp}'"
            )
        if not math.isfinite(wind.speed_ms):
            raise PlumeValidationError(
                f"Invalid non-finite wind_speed_ms ({wind.speed_ms}) at '{slot_start.timestamp}'"
            )
        if wind.speed_ms < 0:
            raise PlumeValidationError(
                f"Invalid negative wind_speed_ms ({wind.speed_ms}) at '{slot_start.timestamp}'"
            )
        if wind.direction_deg is None:
            raise PlumeDataUnavailableError(
                f"Wind direction is unavailable (null) at {pressure_hpa} hPa for timestamp '{slot_start.timestamp}'"
            )
        if wind.geopotential_height_m is not None and not math.isfinite(wind.geopotential_height_m):
            raise PlumeValidationError(
                f"Invalid non-finite geopotential_height_m ({wind.geopotential_height_m}) at '{slot_start.timestamp}'"
            )

        bearing_deg = meteorological_to_bearing(wind.direction_deg)
        bearing_rad = math.radians(bearing_deg)
        delta_east_m = wind.speed_ms * math.sin(bearing_rad) * duration_seconds
        delta_north_m = wind.speed_ms * math.cos(bearing_rad) * duration_seconds

        interval_details.append(
            PlumeIntervalDetail(
                start_timestamp=slot_start.timestamp,
                end_timestamp=slot_end.timestamp,
                duration_seconds=duration_seconds,
                pressure_level_hpa=pressure_hpa,
                wind_speed_ms=wind.speed_ms,
                wind_direction_deg=wind.direction_deg,
                bearing_deg=bearing_deg,
                geopotential_height_m=wind.geopotential_height_m,
                delta_east_m=delta_east_m,
                delta_north_m=delta_north_m,
            )
        )

    projections: list[PlumeHorizonProjection] = []
    for horizon in requested_horizons:
        end_offset = target_indices[horizon] - start_idx
        used = interval_details[:end_offset]
        total_east_m = sum(iv.delta_east_m for iv in used)
        total_north_m = sum(iv.delta_north_m for iv in used)
        distance_m = math.hypot(total_east_m, total_north_m)

        if distance_m == 0.0:
            bearing_result_deg = None
            proj_lon, proj_lat = inp.source_longitude, inp.source_latitude
        else:
            raw_bearing = math.degrees(math.atan2(total_east_m, total_north_m)) % 360.0
            bearing_result_deg = 0.0 if raw_bearing == 360.0 else raw_bearing
            proj_lon, proj_lat, _ = _WGS84_GEOD.fwd(
                inp.source_longitude,
                inp.source_latitude,
                bearing_result_deg,
                distance_m,
            )

        projections.append(
            PlumeHorizonProjection(
                forecast_horizon_hours=horizon,
                forecast_timestamp=used[-1].end_timestamp,
                distance_m=distance_m,
                bearing_deg=bearing_result_deg,
                total_east_m=total_east_m,
                total_north_m=total_north_m,
                projected_latitude=proj_lat,
                projected_longitude=proj_lon,
                intervals_used=used,
            )
        )

    return PlumeProjectionResult(
        volcano_code=inp.volcano_code,
        source_coordinates=PlumeSourceCoordinates(
            latitude=inp.source_latitude,
            longitude=inp.source_longitude,
        ),
        volcano_elevation_m=inp.volcano_elevation_m,
        eruption_column_height_m_agl=inp.eruption_column_height_m_agl,
        plume_altitude_m_asl=plume_altitude_m_asl,
        pressure_level_hpa=pressure_hpa,
        projections=projections,
        model_metadata=PlumeModelMetadata(
            assumptions=_MODEL_ASSUMPTIONS,
            limitations=_MODEL_LIMITATIONS,
        ),
    )
