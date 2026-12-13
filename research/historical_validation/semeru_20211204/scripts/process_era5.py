"""Konversi komponen angin ERA5 (U, V) dan geopotential ke wind speed, direction-from, dan height."""

import math
from datetime import datetime, timezone

GRAVITY_STANDARD = 9.80665


def uv_to_wind_speed_and_direction(u: float, v: float) -> tuple[float, float | None]:
    """Menghitung wind speed (m/s) dan meteorological wind direction (direction-from, deg).

    Rumus:
    - wind_speed = sqrt(u^2 + v^2)
    - wind_direction_deg = degrees(atan2(-u, -v)) mod 360
    Jika wind_speed == 0, arah tidak terdefinisi (None).
    """
    if not (math.isfinite(u) and math.isfinite(v)):
        raise ValueError("U and V wind components must be finite")
    speed = math.hypot(u, v)
    if speed == 0.0:
        return 0.0, None
    direction = math.degrees(math.atan2(-u, -v)) % 360.0
    if direction == 360.0:
        direction = 0.0
    return speed, direction


def geopotential_to_height_m(geopotential_m2_s2: float) -> float:
    """Mengonversi geopotential (m^2/s^2) menjadi geopotential height (meter)."""
    if not math.isfinite(geopotential_m2_s2):
        raise ValueError("Geopotential must be finite")
    return geopotential_m2_s2 / GRAVITY_STANDARD


def normalize_utc_timestamp(ts: str) -> str:
    """Menormalisasi string ISO-8601 ke UTC ISO-8601."""
    dt = datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"Timestamp must be timezone-aware: {ts}")
    return dt.astimezone(timezone.utc).isoformat()
