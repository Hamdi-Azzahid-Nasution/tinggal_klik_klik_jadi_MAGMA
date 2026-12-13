from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from backend.config import settings
from backend.schemas.air_quality import (
    AirQualityStatusResponse,
    AirQualityVolcanoListResponse,
    AirQualityVolcanoResponse,
    CurrentAirQualitySchema,
    HourlyAirQualityItemSchema,
)
from backend.schemas.weather import WeatherVolcanoRef
from backend.services.air_quality.client import AIR_QUALITY_HOURLY_VARS, OpenMeteoAirQualityClient
from backend.services.air_quality.exceptions import AirQualityAPIError, AirQualityInvalidResponseError
from backend.services.magma.volcano import _MOCK_VOLCANOES, volcano_service
from backend.services.weather.cache import WeatherCache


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


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def normalize_air_quality_response(
    raw: dict[str, Any],
    volcano: WeatherVolcanoRef,
    source_mode: Literal["mock", "live"],
    cache_status: Literal["mock", "miss", "hit", "stale"],
    fetched_at: datetime,
    volcano_source_mode: Literal["magma_live", "magma_mock", "local_reference"] = "local_reference",
) -> AirQualityVolcanoResponse:
    hourly = raw.get("hourly")
    if not isinstance(hourly, dict):
        raise AirQualityInvalidResponseError("Missing 'hourly' object in Air Quality response")

    times = hourly.get("time")
    if not isinstance(times, list) or len(times) == 0:
        raise AirQualityInvalidResponseError("Missing 'hourly.time' array in Air Quality response")

    tz = str(raw.get("timezone") or "UTC")
    current_obj = raw.get("current")
    if isinstance(current_obj, dict):
        current_ts = str(current_obj.get("time")) if current_obj.get("time") else None
        current_aq = CurrentAirQualitySchema(
            timestamp=current_ts,
            pm2_5=_safe_float(current_obj.get("pm2_5")),
            pm10=_safe_float(current_obj.get("pm10")),
            dust=_safe_float(current_obj.get("dust")),
            aerosol_optical_depth=_safe_float(current_obj.get("aerosol_optical_depth")),
            european_aqi=_safe_float(current_obj.get("european_aqi")),
            us_aqi=_safe_float(current_obj.get("us_aqi")),
        )
    else:
        current_ts = None
        current_aq = CurrentAirQualitySchema(timestamp=None)

    unavailable: list[str] = []
    for var in AIR_QUALITY_HOURLY_VARS:
        arr = hourly.get(var)
        if not isinstance(arr, list) or all(v is None for v in arr):
            unavailable.append(var)

    hourly_items: list[HourlyAirQualityItemSchema] = []
    for i in range(min(len(times), 6)):
        hourly_items.append(
            HourlyAirQualityItemSchema(
                timestamp=str(times[i]),
                pm2_5=_safe_idx(hourly.get("pm2_5"), i),
                pm10=_safe_idx(hourly.get("pm10"), i),
                dust=_safe_idx(hourly.get("dust"), i),
                aerosol_optical_depth=_safe_idx(hourly.get("aerosol_optical_depth"), i),
                european_aqi=_safe_idx(hourly.get("european_aqi"), i),
                european_aqi_pm2_5=_safe_idx(hourly.get("european_aqi_pm2_5"), i),
                european_aqi_pm10=_safe_idx(hourly.get("european_aqi_pm10"), i),
                us_aqi=_safe_idx(hourly.get("us_aqi"), i),
                carbon_monoxide=_safe_idx(hourly.get("carbon_monoxide"), i),
                nitrogen_dioxide=_safe_idx(hourly.get("nitrogen_dioxide"), i),
                sulphur_dioxide=_safe_idx(hourly.get("sulphur_dioxide"), i),
                ozone=_safe_idx(hourly.get("ozone"), i),
            )
        )

    raw_units = raw.get("hourly_units") or raw.get("current_units") or {}
    units = {str(k): str(v) for k, v in raw_units.items()} if isinstance(raw_units, dict) else {}
    hourly_ts = str(times[0])

    return AirQualityVolcanoResponse(
        provider="open_meteo",
        source_mode=source_mode,
        volcano_source_mode=volcano_source_mode,
        cache_status=cache_status,
        model_domain="auto (cams_global ~45km for Indonesia)",
        volcano=volcano,
        current_air_quality=current_aq,
        hourly=hourly_items,
        units=units,
        unavailable_variables=unavailable,
        timezone=tz,
        fetched_at=fetched_at,
        data_timestamp=current_ts or hourly_ts,
        current_timestamp=current_ts,
        hourly_timestamp=hourly_ts,
    )


def _mock_air_quality_payload(lat: float, lon: float) -> dict[str, Any]:
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    times = [(now + timedelta(hours=h)).isoformat() for h in range(4)]
    return {
        "latitude": lat,
        "longitude": lon,
        "timezone": "Asia/Jakarta",
        "current": {
            "time": times[0],
            "pm2_5": 18.4,
            "pm10": 26.2,
            "dust": 4.1,
            "aerosol_optical_depth": 0.22,
            "european_aqi": 28,
            "us_aqi": 64,
        },
        "hourly_units": {
            "pm2_5": "µg/m³",
            "pm10": "µg/m³",
            "dust": "µg/m³",
            "aerosol_optical_depth": "",
            "european_aqi": "EAQI",
            "us_aqi": "USAQI",
            "carbon_monoxide": "µg/m³",
            "nitrogen_dioxide": "µg/m³",
            "sulphur_dioxide": "µg/m³",
            "ozone": "µg/m³",
        },
        "hourly": {
            "time": times,
            "pm2_5": [18.4, 19.1, 20.0, 21.2],
            "pm10": [26.2, 27.5, 29.0, 30.4],
            "dust": [4.1, 4.3, 4.5, 4.8],
            "aerosol_optical_depth": [0.22, 0.23, 0.24, 0.25],
            "european_aqi": [28, 29, 30, 31],
            "european_aqi_pm2_5": [28, 29, 30, 31],
            "european_aqi_pm10": [20, 21, 22, 23],
            "us_aqi": [64, 66, 68, 70],
            "carbon_monoxide": [210.0, 215.0, 220.0, 225.0],
            "nitrogen_dioxide": [8.5, 9.0, 9.2, 9.5],
            "sulphur_dioxide": [3.2, 3.4, 3.5, 3.8],
            "ozone": [42.0, 44.0, 45.0, 46.0],
        },
    }


class AirQualityService:
    """Service orkestrasi data kualitas udara Open-Meteo untuk gunung api."""

    def __init__(
        self,
        mode: Literal["live", "mock"] | None = None,
        client: OpenMeteoAirQualityClient | None = None,
        cache: WeatherCache | None = None,
    ) -> None:
        self.mode: Literal["live", "mock"] = mode if mode is not None else settings.air_quality_mode
        self._client = client or OpenMeteoAirQualityClient()
        self._cache = cache or WeatherCache(ttl_seconds=settings.air_quality_cache_ttl)
        self._last_checked_at: datetime | None = None

    def get_status(self) -> AirQualityStatusResponse:
        return AirQualityStatusResponse(
            provider="open_meteo",
            mode=self.mode,
            configured=bool(settings.air_quality_base_url),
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
            return [
                WeatherVolcanoRef(
                    code=v["ga_code"],
                    name=v["ga_nama_gapi"],
                    latitude=v["ga_lat_gapi"],
                    longitude=v["ga_lon_gapi"],
                )
                for v in _MOCK_VOLCANOES
            ], "local_reference"

    async def get_air_quality_for_volcano(
        self,
        volcano: WeatherVolcanoRef,
        volcano_source_mode: Literal["magma_live", "magma_mock", "local_reference"] = "local_reference",
    ) -> AirQualityVolcanoResponse:
        now = datetime.now(timezone.utc)
        self._last_checked_at = now

        if self.mode == "mock":
            raw = _mock_air_quality_payload(volcano.latitude, volcano.longitude)
            return normalize_air_quality_response(raw, volcano, "mock", "mock", now, volcano_source_mode)

        cache_key = f"aq:{volcano.code}:{volcano.latitude:.4f},{volcano.longitude:.4f}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            cached_raw, is_stale = cached
            if not is_stale:
                return normalize_air_quality_response(cached_raw, volcano, "live", "hit", now, volcano_source_mode)

        try:
            raw = await self._client.fetch_air_quality(volcano.latitude, volcano.longitude)
            self._cache.set(cache_key, raw)
            return normalize_air_quality_response(raw, volcano, "live", "miss", now, volcano_source_mode)
        except AirQualityAPIError:
            if cached is not None:
                cached_raw, _ = cached
                return normalize_air_quality_response(cached_raw, volcano, "live", "stale", now, volcano_source_mode)
            raise

    async def get_all_volcanoes_air_quality(self) -> AirQualityVolcanoListResponse:
        refs, v_mode = await self._get_volcano_refs()
        items = [await self.get_air_quality_for_volcano(ref, v_mode) for ref in refs]
        return AirQualityVolcanoListResponse(
            provider="open_meteo",
            source_mode=self.mode,
            volcano_source_mode=v_mode,
            count=len(items),
            items=items,
        )

    async def get_volcano_air_quality_by_code(self, volcano_code: str) -> AirQualityVolcanoResponse | None:
        refs, v_mode = await self._get_volcano_refs()
        target = next((r for r in refs if r.code.upper() == volcano_code.upper()), None)
        if target is None:
            return None
        return await self.get_air_quality_for_volcano(target, v_mode)


air_quality_service = AirQualityService()
