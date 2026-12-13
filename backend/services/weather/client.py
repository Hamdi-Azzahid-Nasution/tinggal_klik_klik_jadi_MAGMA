import asyncio
import logging
from typing import Any

import httpx

from backend.config import settings
from backend.services.weather.exceptions import (
    WeatherAPIError,
    WeatherConnectionError,
    WeatherInvalidResponseError,
    WeatherRateLimitError,
    WeatherServerError,
    WeatherTimeoutError,
)

logger = logging.getLogger("backend.services.weather")

OPEN_METEO_CURRENT_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "pressure_msl",
    "surface_pressure",
    "wind_speed_10m",
    "wind_direction_10m",
]

OPEN_METEO_HOURLY_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "pressure_msl",
    "surface_pressure",
    "wind_speed_10m",
    "wind_direction_10m",
    "wind_speed_80m",
    "wind_direction_80m",
    "wind_speed_120m",
    "wind_direction_120m",
    "wind_speed_850hPa",
    "wind_direction_850hPa",
    "geopotential_height_850hPa",
    "wind_speed_700hPa",
    "wind_direction_700hPa",
    "geopotential_height_700hPa",
    "wind_speed_500hPa",
    "wind_direction_500hPa",
    "geopotential_height_500hPa",
]


def _parse_retry_after(header_val: str | None) -> int | None:
    if not header_val:
        return None
    try:
        return max(0, int(header_val.strip()))
    except ValueError:
        return None


class OpenMeteoClient:
    """HTTP client async untuk mengambil data prakiraan cuaca dari Open-Meteo."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url if base_url is not None else settings.weather_base_url
        self.timeout = timeout if timeout is not None else settings.weather_timeout
        self.max_retries = max_retries if max_retries is not None else settings.weather_max_retries
        self._transport = transport

    async def fetch_forecast(self, latitude: float, longitude: float) -> dict[str, Any]:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": ",".join(OPEN_METEO_CURRENT_VARS),
            "hourly": ",".join(OPEN_METEO_HOURLY_VARS),
            "wind_speed_unit": "ms",
            "timezone": "auto",
            "forecast_hours": 4,
        }

        attempts = max(1, self.max_retries + 1)
        last_exc: Exception | None = None

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout),
            transport=self._transport,
        ) as client:
            for attempt in range(1, attempts + 1):
                try:
                    response = await client.get(self.base_url, params=params)
                    status = response.status_code

                    if status == 429:
                        retry_after = _parse_retry_after(response.headers.get("Retry-After"))
                        logger.warning("Open-Meteo rate limit (HTTP 429, retry_after=%s)", retry_after)
                        raise WeatherRateLimitError(
                            "Open-Meteo API rate limit exceeded (HTTP 429)",
                            status_code=429,
                            retry_after=retry_after,
                        )
                    if 500 <= status < 600:
                        logger.warning("Open-Meteo server error (HTTP %s, attempt %d/%d)", status, attempt, attempts)
                        raise WeatherServerError(f"Open-Meteo server error (HTTP {status})", status_code=status)
                    if status >= 400:
                        raise WeatherAPIError(f"Open-Meteo API error (HTTP {status})", status_code=status)

                    try:
                        payload = response.json()
                    except ValueError as exc:
                        raise WeatherInvalidResponseError("Open-Meteo returned invalid JSON", status_code=status) from exc

                    if not isinstance(payload, dict) or not isinstance(payload.get("hourly"), dict):
                        raise WeatherInvalidResponseError("Open-Meteo response missing 'hourly' object")
                    return payload

                except httpx.TimeoutException as exc:
                    last_exc = exc
                    logger.warning("Open-Meteo timeout (attempt %d/%d)", attempt, attempts)
                    if attempt == attempts:
                        raise WeatherTimeoutError("Open-Meteo API request timed out") from exc
                except httpx.RequestError as exc:
                    last_exc = exc
                    logger.warning("Open-Meteo connection error (attempt %d/%d)", attempt, attempts)
                    if attempt == attempts:
                        raise WeatherConnectionError("Failed to connect to Open-Meteo API") from exc
                except WeatherServerError as exc:
                    last_exc = exc
                    if attempt == attempts:
                        raise

                await asyncio.sleep(0.1 * attempt)

        raise WeatherConnectionError("Open-Meteo API request failed") from last_exc
