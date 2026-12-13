import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from backend.schemas.weather import WeatherVolcanoRef
from backend.services.air_quality.client import OpenMeteoAirQualityClient
from backend.services.air_quality.service import AirQualityService, normalize_air_quality_response
from backend.services.weather.cache import WeatherCache


def test_normalize_air_quality_current_hourly_units_and_nulls() -> None:
    raw = {
        "timezone": "Asia/Jakarta",
        "current": {
            "time": "2026-12-13T17:15",
            "pm2_5": 16.5,
            "pm10": 24.0,
            "dust": None,
            "aerosol_optical_depth": 0.19,
            "european_aqi": 25,
            "us_aqi": 60,
        },
        "hourly_units": {"pm2_5": "µg/m³", "pm10": "µg/m³"},
        "hourly": {
            "time": ["2026-12-13T17:00", "2026-12-13T18:00", "2026-12-13T19:00", "2026-12-13T20:00"],
            "pm2_5": [16.5, 17.0, 17.5, 18.0],
            "pm10": [24.0, 25.0, 26.0, 27.0],
        },
    }
    volcano = WeatherVolcanoRef(code="SMR", name="Semeru", latitude=-8.108, longitude=112.92)
    res = normalize_air_quality_response(raw, volcano, "live", "miss", datetime.now(timezone.utc))

    assert res.current_air_quality.pm2_5 == 16.5
    assert res.current_air_quality.dust is None
    assert res.current_timestamp == "2026-12-13T17:15"
    assert res.hourly_timestamp == "2026-12-13T17:00"
    assert len(res.hourly) == 4
    assert res.units["pm2_5"] == "µg/m³"
    assert "dust" in res.unavailable_variables


def test_air_quality_cache_hit_expired_and_stale() -> None:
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
                "current": {"time": "2026-12-13T17:15", "pm2_5": 12.0, "pm10": 18.0},
                "hourly": {
                    "time": ["2026-12-13T17:00", "2026-12-13T18:00", "2026-12-13T19:00", "2026-12-13T20:00"],
                    "pm2_5": [12.0, 12.5, 13.0, 13.5],
                    "pm10": [18.0, 18.5, 19.0, 19.5],
                },
            },
        )

    cache = WeatherCache(ttl_seconds=600)
    client = OpenMeteoAirQualityClient(max_retries=0, transport=httpx.MockTransport(handler))
    svc = AirQualityService(mode="live", client=client, cache=cache)
    volcano = WeatherVolcanoRef(code="SMR", name="Semeru", latitude=-8.108, longitude=112.92)

    r1 = asyncio.run(svc.get_air_quality_for_volcano(volcano))
    assert r1.cache_status == "miss"
    assert calls == 1

    r2 = asyncio.run(svc.get_air_quality_for_volcano(volcano))
    assert r2.cache_status == "hit"
    assert calls == 1

    for entry in cache._store.values():
        entry.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    fail_now = True

    r3 = asyncio.run(svc.get_air_quality_for_volcano(volcano))
    assert r3.cache_status == "stale"
    assert calls == 2
