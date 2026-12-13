import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from backend.schemas.weather import WeatherVolcanoRef
from backend.services.weather.cache import WeatherCache
from backend.services.weather.client import OpenMeteoClient
from backend.services.weather.service import WeatherService, normalize_open_meteo_response


def test_normalize_handles_null_and_missing_variables() -> None:
    raw = {
        "timezone": "Asia/Jakarta",
        "hourly": {
            "time": ["2026-12-13T10:00", "2026-12-13T11:00", "2026-12-13T12:00", "2026-12-13T13:00"],
            "temperature_2m": [None, 21.0, 20.5, 20.0],
            "wind_speed_700hPa": [11.5, 12.0, 12.5, 13.0],
            "wind_direction_700hPa": [135, 140, 145, 150],
        },
    }
    volcano = WeatherVolcanoRef(code="SMR", name="Semeru", latitude=-8.108, longitude=112.92)
    res = normalize_open_meteo_response(raw, volcano, "live", "miss", datetime.now(timezone.utc))

    assert res.current_weather.temperature_c is None
    assert res.wind_levels.level_700hPa.speed_ms == 11.5
    assert res.wind_levels.level_700hPa.direction_deg == 135.0
    assert res.wind_levels.level_700hPa.geopotential_height_m is None
    assert len(res.forecast) == 4


def test_weather_service_cache_hit_and_stale_on_error() -> None:
    calls = 0
    fail_now = False

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if fail_now:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "timezone": "Asia/Jakarta",
                "hourly": {
                    "time": ["2026-12-13T10:00", "2026-12-13T11:00", "2026-12-13T12:00", "2026-12-13T13:00"],
                    "wind_speed_700hPa": [10.0, 10.5, 11.0, 11.5],
                },
            },
        )

    cache = WeatherCache(ttl_seconds=600)
    client = OpenMeteoClient(max_retries=0, transport=httpx.MockTransport(handler))
    svc = WeatherService(mode="live", client=client, cache=cache)
    volcano = WeatherVolcanoRef(code="SMR", name="Semeru", latitude=-8.108, longitude=112.92)

    r1 = asyncio.run(svc.get_weather_for_volcano(volcano))
    assert r1.cache_status == "miss"
    assert calls == 1

    r2 = asyncio.run(svc.get_weather_for_volcano(volcano))
    assert r2.cache_status == "hit"
    assert calls == 1

    # Simulasikan cache expired lalu upstream gagal -> kembalikan stale
    for entry in cache._store.values():
        entry.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    fail_now = True

    r3 = asyncio.run(svc.get_weather_for_volcano(volcano))
    assert r3.cache_status == "stale"
    assert calls == 2
