import asyncio

import httpx
import pytest

from backend.services.air_quality.client import (
    AIR_QUALITY_CURRENT_VARS,
    AIR_QUALITY_HOURLY_VARS,
    OpenMeteoAirQualityClient,
)
from backend.services.air_quality.exceptions import (
    AirQualityConnectionError,
    AirQualityInvalidResponseError,
    AirQualityRateLimitError,
    AirQualityServerError,
    AirQualityTimeoutError,
)


def test_air_quality_client_valid_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["domains"] == "auto"
        assert request.url.params["timezone"] == "auto"
        assert request.url.params["timeformat"] == "iso8601"
        assert request.url.params["forecast_hours"] == "4"
        for var in AIR_QUALITY_CURRENT_VARS:
            assert var in request.url.params["current"].split(",")
        for var in AIR_QUALITY_HOURLY_VARS:
            assert var in request.url.params["hourly"].split(",")
        return httpx.Response(
            200,
            json={
                "timezone": "Asia/Jakarta",
                "current": {"time": "2026-12-13T17:00", "pm2_5": 15.0, "pm10": 22.0},
                "hourly": {"time": ["2026-12-13T17:00"], "pm2_5": [15.0], "pm10": [22.0]},
            },
        )

    client = OpenMeteoAirQualityClient(
        base_url="https://air-quality-api.open-meteo.com/v1/air-quality",
        max_retries=0,
        transport=httpx.MockTransport(handler),
    )
    res = asyncio.run(client.fetch_air_quality(-8.108, 112.92))
    assert res["current"]["pm2_5"] == 15.0


def test_air_quality_client_errors() -> None:
    c_timeout = OpenMeteoAirQualityClient(
        max_retries=1,
        transport=httpx.MockTransport(lambda _: (_ for _ in ()).throw(httpx.ReadTimeout("timeout"))),
    )
    with pytest.raises(AirQualityTimeoutError):
        asyncio.run(c_timeout.fetch_air_quality(-8.108, 112.92))

    c_conn = OpenMeteoAirQualityClient(
        max_retries=1,
        transport=httpx.MockTransport(lambda _: (_ for _ in ()).throw(httpx.ConnectError("conn"))),
    )
    with pytest.raises(AirQualityConnectionError):
        asyncio.run(c_conn.fetch_air_quality(-8.108, 112.92))

    c_429 = OpenMeteoAirQualityClient(
        max_retries=0,
        transport=httpx.MockTransport(lambda _: httpx.Response(429, headers={"Retry-After": "45"})),
    )
    with pytest.raises(AirQualityRateLimitError) as exc_info:
        asyncio.run(c_429.fetch_air_quality(-8.108, 112.92))
    assert exc_info.value.retry_after == 45

    c_5xx = OpenMeteoAirQualityClient(
        max_retries=1,
        transport=httpx.MockTransport(lambda _: httpx.Response(503)),
    )
    with pytest.raises(AirQualityServerError):
        asyncio.run(c_5xx.fetch_air_quality(-8.108, 112.92))

    c_json = OpenMeteoAirQualityClient(
        max_retries=0,
        transport=httpx.MockTransport(lambda _: httpx.Response(200, text="not-json")),
    )
    with pytest.raises(AirQualityInvalidResponseError):
        asyncio.run(c_json.fetch_air_quality(-8.108, 112.92))
