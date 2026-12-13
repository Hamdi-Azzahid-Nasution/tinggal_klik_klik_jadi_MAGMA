import asyncio

import httpx
import pytest

from backend.services.weather.client import OPEN_METEO_HOURLY_VARS, OpenMeteoClient
from backend.services.weather.exceptions import (
    WeatherConnectionError,
    WeatherInvalidResponseError,
    WeatherRateLimitError,
    WeatherServerError,
    WeatherTimeoutError,
)


def test_open_meteo_client_valid_request_and_ms_unit() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["wind_speed_unit"] == "ms"
        assert request.url.params["timezone"] == "auto"
        hourly_param = request.url.params["hourly"].split(",")
        for var in OPEN_METEO_HOURLY_VARS:
            assert var in hourly_param
        return httpx.Response(
            200,
            json={
                "timezone": "Asia/Jakarta",
                "hourly": {"time": ["2026-12-13T10:00", "2026-12-13T11:00"], "wind_speed_10m": [4.2, 4.5]},
            },
        )

    client = OpenMeteoClient(
        base_url="https://api.open-meteo.com/v1/forecast",
        max_retries=0,
        transport=httpx.MockTransport(handler),
    )
    res = asyncio.run(client.fetch_forecast(-8.108, 112.92))
    assert res["timezone"] == "Asia/Jakarta"
    assert res["hourly"]["wind_speed_10m"] == [4.2, 4.5]


def test_open_meteo_client_timeout() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout")

    client = OpenMeteoClient(max_retries=1, transport=httpx.MockTransport(handler))
    with pytest.raises(WeatherTimeoutError):
        asyncio.run(client.fetch_forecast(-8.108, 112.92))


def test_open_meteo_client_connection_error() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    client = OpenMeteoClient(max_retries=1, transport=httpx.MockTransport(handler))
    with pytest.raises(WeatherConnectionError):
        asyncio.run(client.fetch_forecast(-8.108, 112.92))


def test_open_meteo_client_429_retry_after() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "60"})

    client = OpenMeteoClient(max_retries=0, transport=httpx.MockTransport(handler))
    with pytest.raises(WeatherRateLimitError) as exc_info:
        asyncio.run(client.fetch_forecast(-8.108, 112.92))
    assert exc_info.value.retry_after == 60


def test_open_meteo_client_5xx_and_invalid_json() -> None:
    c1 = OpenMeteoClient(max_retries=1, transport=httpx.MockTransport(lambda _: httpx.Response(503)))
    with pytest.raises(WeatherServerError):
        asyncio.run(c1.fetch_forecast(-8.108, 112.92))

    c2 = OpenMeteoClient(max_retries=0, transport=httpx.MockTransport(lambda _: httpx.Response(200, text="bad-json")))
    with pytest.raises(WeatherInvalidResponseError):
        asyncio.run(c2.fetch_forecast(-8.108, 112.92))
