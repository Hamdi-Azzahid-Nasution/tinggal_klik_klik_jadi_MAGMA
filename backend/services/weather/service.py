from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from backend.config import settings
from backend.schemas.weather import (
    CurrentWeatherSchema,
    HourlyForecastItemSchema,
    PressureWindSchema,
    SurfaceWindSchema,
    WeatherStatusResponse,
    WeatherVolcanoListResponse,
    WeatherVolcanoRef,
    WeatherVolcanoResponse,
    WindLevelsSchema,
)
from backend.services.magma.volcano import _MOCK_VOLCANOES, volcano_service
from backend.services.weather.cache import WeatherCache
from backend.services.weather.client import OpenMeteoClient
from backend.services.weather.exceptions import WeatherAPIError, WeatherInvalidResponseError


def _safe_idx(arr: list[Any] | None, idx: int) -> float | None:
    if not isinstance(arr, list) or idx >= len(arr):
        return None
    val = arr[idx]
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _build_wind_levels(hourly: dict[str, Any], idx: int) -> WindLevelsSchema:
    return WindLevelsSchema(
        **{
            "10m": SurfaceWindSchema(
                speed_ms=_safe_idx(hourly.get("wind_speed_10m"), idx),
                direction_deg=_safe_idx(hourly.get("wind_direction_10m"), idx),
            ),
            "80m": SurfaceWindSchema(
                speed_ms=_safe_idx(hourly.get("wind_speed_80m"), idx),
                direction_deg=_safe_idx(hourly.get("wind_direction_80m"), idx),
            ),
            "120m": SurfaceWindSchema(
                speed_ms=_safe_idx(hourly.get("wind_speed_120m"), idx),
                direction_deg=_safe_idx(hourly.get("wind_direction_120m"), idx),
            ),
            "850hPa": PressureWindSchema(
                speed_ms=_safe_idx(hourly.get("wind_speed_850hPa"), idx),
                direction_deg=_safe_idx(hourly.get("wind_direction_850hPa"), idx),
                geopotential_height_m=_safe_idx(hourly.get("geopotential_height_850hPa"), idx),
            ),
            "700hPa": PressureWindSchema(
                speed_ms=_safe_idx(hourly.get("wind_speed_700hPa"), idx),
                direction_deg=_safe_idx(hourly.get("wind_direction_700hPa"), idx),
                geopotential_height_m=_safe_idx(hourly.get("geopotential_height_700hPa"), idx),
            ),
            "500hPa": PressureWindSchema(
                speed_ms=_safe_idx(hourly.get("wind_speed_500hPa"), idx),
                direction_deg=_safe_idx(hourly.get("wind_direction_500hPa"), idx),
                geopotential_height_m=_safe_idx(hourly.get("geopotential_height_500hPa"), idx),
            ),
        }
    )


def _build_current_weather(hourly: dict[str, Any], idx: int) -> CurrentWeatherSchema:
    return CurrentWeatherSchema(
        temperature_c=_safe_idx(hourly.get("temperature_2m"), idx),
        relative_humidity_percent=_safe_idx(hourly.get("relative_humidity_2m"), idx),
        pressure_msl_hpa=_safe_idx(hourly.get("pressure_msl"), idx),
        surface_pressure_hpa=_safe_idx(hourly.get("surface_pressure"), idx),
    )


def normalize_open_meteo_response(
    raw: dict[str, Any],
    volcano: WeatherVolcanoRef,
    source_mode: Literal["mock", "live"],
    cache_status: Literal["mock", "miss", "hit", "stale"],
    fetched_at: datetime,
    volcano_source_mode: Literal["magma_live", "magma_mock", "local_reference"] = "local_reference",
) -> WeatherVolcanoResponse:
    hourly = raw.get("hourly")
    if not isinstance(hourly, dict):
        raise WeatherInvalidResponseError("Missing 'hourly' object in Open-Meteo response")

    times = hourly.get("time")
    if not isinstance(times, list) or len(times) == 0:
        raise WeatherInvalidResponseError("Missing 'hourly.time' array in Open-Meteo response")

    tz = str(raw.get("timezone") or "UTC")
    current_idx = 0
    current_obj = raw.get("current")
    if isinstance(current_obj, dict):
        current_weather = CurrentWeatherSchema(
            temperature_c=float(current_obj["temperature_2m"]) if current_obj.get("temperature_2m") is not None else None,
            relative_humidity_percent=(
                float(current_obj["relative_humidity_2m"])
                if current_obj.get("relative_humidity_2m") is not None
                else None
            ),
            pressure_msl_hpa=float(current_obj["pressure_msl"]) if current_obj.get("pressure_msl") is not None else None,
            surface_pressure_hpa=(
                float(current_obj["surface_pressure"]) if current_obj.get("surface_pressure") is not None else None
            ),
        )
        current_ts = str(current_obj.get("time")) if current_obj.get("time") else str(times[current_idx])
    else:
        current_weather = _build_current_weather(hourly, current_idx)
        current_ts = str(times[current_idx])

    pressure_ts = str(times[current_idx])
    forecast_items: list[HourlyForecastItemSchema] = []
    # Ambil minimal 4 slot (jam ke-0 + 3 jam ke depan) jika tersedia
    for i in range(min(len(times), 6)):
        forecast_items.append(
            HourlyForecastItemSchema(
                timestamp=str(times[i]),
                current_weather=_build_current_weather(hourly, i),
                wind_levels=_build_wind_levels(hourly, i),
            )
        )

    return WeatherVolcanoResponse(
        provider="open_meteo",
        source_mode=source_mode,
        volcano_source_mode=volcano_source_mode,
        cache_status=cache_status,
        volcano=volcano,
        current_weather=current_weather,
        wind_levels=_build_wind_levels(hourly, current_idx),
        forecast=forecast_items,
        fetched_at=fetched_at,
        data_timestamp=current_ts,
        current_timestamp=current_ts,
        pressure_level_timestamp=pressure_ts,
        timezone=tz,
    )


def _mock_open_meteo_payload(lat: float, lon: float) -> dict[str, Any]:
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    times = [(now + timedelta(hours=h)).isoformat() for h in range(6)]
    return {
        "latitude": lat,
        "longitude": lon,
        "timezone": "Asia/Jakarta",
        "hourly": {
            "time": times,
            "temperature_2m": [21.5, 21.0, 20.4, 19.8, 19.5, 19.2],
            "relative_humidity_2m": [78, 80, 82, 84, 85, 86],
            "pressure_msl": [1011.2, 1011.0, 1010.8, 1010.9, 1011.1, 1011.3],
            "surface_pressure": [920.5, 920.3, 920.1, 920.2, 920.4, 920.5],
            "wind_speed_10m": [3.5, 3.8, 4.0, 4.2, 4.1, 3.9],
            "wind_direction_10m": [110, 115, 120, 125, 120, 115],
            "wind_speed_80m": [5.2, 5.5, 5.8, 6.0, 5.9, 5.6],
            "wind_direction_80m": [112, 118, 122, 126, 122, 118],
            "wind_speed_120m": [6.1, 6.4, 6.7, 7.0, 6.8, 6.5],
            "wind_direction_120m": [115, 120, 125, 128, 125, 120],
            "wind_speed_850hPa": [7.5, 7.8, 8.1, 8.4, 8.2, 7.9],
            "wind_direction_850hPa": [120, 122, 125, 128, 126, 124],
            "geopotential_height_850hPa": [1510, 1511, 1512, 1510, 1509, 1510],
            "wind_speed_700hPa": [10.2, 10.5, 10.8, 11.0, 10.7, 10.4],
            "wind_direction_700hPa": [130, 132, 135, 136, 134, 132],
            "geopotential_height_700hPa": [3140, 3141, 3142, 3140, 3139, 3140],
            "wind_speed_500hPa": [14.5, 14.8, 15.1, 15.3, 15.0, 14.7],
            "wind_direction_500hPa": [250, 252, 255, 256, 254, 252],
            "geopotential_height_500hPa": [5860, 5861, 5862, 5860, 5859, 5860],
        },
    }


class WeatherService:
    """Service orkestrasi data cuaca Open-Meteo untuk gunung api Jawa Timur."""

    def __init__(
        self,
        mode: Literal["live", "mock"] | None = None,
        client: OpenMeteoClient | None = None,
        cache: WeatherCache | None = None,
    ) -> None:
        self.mode: Literal["live", "mock"] = mode if mode is not None else settings.weather_mode
        self._client = client or OpenMeteoClient()
        self._cache = cache or WeatherCache(ttl_seconds=settings.weather_cache_ttl)
        self._last_checked_at: datetime | None = None

    def get_status(self) -> WeatherStatusResponse:
        return WeatherStatusResponse(
            provider="open_meteo",
            mode=self.mode,
            configured=bool(settings.weather_base_url),
            service_status="mock_active" if self.mode == "mock" else "live_configured",
            last_checked_at=self._last_checked_at,
        )

    async def _get_volcano_refs(
        self,
    ) -> tuple[list[WeatherVolcanoRef], Literal["magma_live", "magma_mock", "local_reference"]]:
        try:
            v_list = await volcano_service.get_volcano_list()
            v_mode: Literal["magma_live", "magma_mock", "local_reference"] = (
                "magma_live" if v_list.source_mode == "live" else "magma_mock"
            )
            return [
                WeatherVolcanoRef(
                    code=v.ga_code,
                    name=v.ga_nama_gapi,
                    latitude=v.ga_lat_gapi,
                    longitude=v.ga_lon_gapi,
                )
                for v in v_list.items
            ], v_mode
        except Exception:
            # Jika MAGMA live gagal, gunakan daftar referensi koordinat lokal yang tersedia
            return [
                WeatherVolcanoRef(
                    code=v["ga_code"],
                    name=v["ga_nama_gapi"],
                    latitude=v["ga_lat_gapi"],
                    longitude=v["ga_lon_gapi"],
                )
                for v in _MOCK_VOLCANOES
            ], "local_reference"

    async def get_weather_for_volcano(
        self,
        volcano: WeatherVolcanoRef,
        volcano_source_mode: Literal["magma_live", "magma_mock", "local_reference"] = "local_reference",
    ) -> WeatherVolcanoResponse:
        now = datetime.now(timezone.utc)
        self._last_checked_at = now

        if self.mode == "mock":
            raw = _mock_open_meteo_payload(volcano.latitude, volcano.longitude)
            return normalize_open_meteo_response(raw, volcano, "mock", "mock", now, volcano_source_mode)

        cache_key = f"{volcano.code}:{volcano.latitude:.4f},{volcano.longitude:.4f}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            cached_raw, is_stale = cached
            if not is_stale:
                return normalize_open_meteo_response(cached_raw, volcano, "live", "hit", now, volcano_source_mode)

        try:
            raw = await self._client.fetch_forecast(volcano.latitude, volcano.longitude)
            self._cache.set(cache_key, raw)
            return normalize_open_meteo_response(raw, volcano, "live", "miss", now, volcano_source_mode)
        except WeatherAPIError:
            if cached is not None:
                cached_raw, _ = cached
                return normalize_open_meteo_response(cached_raw, volcano, "live", "stale", now, volcano_source_mode)
            raise

    async def get_all_volcanoes_weather(self) -> WeatherVolcanoListResponse:
        refs, v_mode = await self._get_volcano_refs()
        items: list[WeatherVolcanoResponse] = []
        for ref in refs:
            items.append(await self.get_weather_for_volcano(ref, v_mode))
        return WeatherVolcanoListResponse(
            provider="open_meteo",
            source_mode=self.mode,
            volcano_source_mode=v_mode,
            count=len(items),
            items=items,
        )

    async def get_volcano_weather_by_code(self, volcano_code: str) -> WeatherVolcanoResponse | None:
        refs, v_mode = await self._get_volcano_refs()
        target = next((r for r in refs if r.code.upper() == volcano_code.upper()), None)
        if target is None:
            return None
        return await self.get_weather_for_volcano(target, v_mode)


weather_service = WeatherService()
