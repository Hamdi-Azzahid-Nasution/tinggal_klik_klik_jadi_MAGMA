import asyncio
import logging
from typing import Any

import httpx

from backend.config import settings
from backend.services.air_quality.exceptions import (
    AirQualityAPIError,
    AirQualityConnectionError,
    AirQualityInvalidResponseError,
    AirQualityRateLimitError,
    AirQualityServerError,
    AirQualityTimeoutError,
)
from backend.services.weather.client import _parse_retry_after

logger = logging.getLogger("backend.services.air_quality")

AIR_QUALITY_CURRENT_VARS = [
    "pm2_5",
    "pm10",
    "dust",
    "aerosol_optical_depth",
    "european_aqi",
    "us_aqi",
]

AIR_QUALITY_HOURLY_VARS = [
    "pm2_5",
    "pm10",
    "dust",
    "aerosol_optical_depth",
    "european_aqi",
    "european_aqi_pm2_5",
    "european_aqi_pm10",
    "us_aqi",
    "carbon_monoxide",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "ozone",
]


class OpenMeteoAirQualityClient:
    """HTTP client async untuk mengambil data kualitas udara dari Open-Meteo."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url if base_url is not None else settings.air_quality_base_url
        self.timeout = timeout if timeout is not None else settings.air_quality_timeout
        self.max_retries = max_retries if max_retries is not None else settings.air_quality_max_retries
        self._transport = transport

    async def fetch_air_quality(self, latitude: float, longitude: float) -> dict[str, Any]:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": ",".join(AIR_QUALITY_CURRENT_VARS),
            "hourly": ",".join(AIR_QUALITY_HOURLY_VARS),
            "domains": "auto",
            "timezone": "auto",
            "timeformat": "iso8601",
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
                        logger.warning("Open-Meteo Air Quality rate limit (HTTP 429, retry_after=%s)", retry_after)
                        raise AirQualityRateLimitError(
                            "Open-Meteo Air Quality rate limit exceeded (HTTP 429)",
                            status_code=429,
                            retry_after=retry_after,
                        )
                    if 500 <= status < 600:
                        logger.warning("Open-Meteo Air Quality server error (HTTP %s, attempt %d/%d)", status, attempt, attempts)
                        raise AirQualityServerError(f"Open-Meteo Air Quality server error (HTTP {status})", status_code=status)
                    if status >= 400:
                        raise AirQualityAPIError(f"Open-Meteo Air Quality error (HTTP {status})", status_code=status)

                    try:
                        payload = response.json()
                    except ValueError as exc:
                        raise AirQualityInvalidResponseError(
                            "Open-Meteo Air Quality returned invalid JSON",
                            status_code=status,
                        ) from exc

                    if not isinstance(payload, dict) or not isinstance(payload.get("hourly"), dict):
                        raise AirQualityInvalidResponseError("Open-Meteo Air Quality response missing 'hourly' object")
                    return payload

                except httpx.TimeoutException as exc:
                    last_exc = exc
                    logger.warning("Open-Meteo Air Quality timeout (attempt %d/%d)", attempt, attempts)
                    if attempt == attempts:
                        raise AirQualityTimeoutError("Open-Meteo Air Quality request timed out") from exc
                except httpx.RequestError as exc:
                    last_exc = exc
                    logger.warning("Open-Meteo Air Quality connection error (attempt %d/%d)", attempt, attempts)
                    if attempt == attempts:
                        raise AirQualityConnectionError("Failed to connect to Open-Meteo Air Quality API") from exc
                except AirQualityServerError as exc:
                    last_exc = exc
                    if attempt == attempts:
                        raise

                await asyncio.sleep(0.1 * attempt)

        raise AirQualityConnectionError("Open-Meteo Air Quality request failed") from last_exc
