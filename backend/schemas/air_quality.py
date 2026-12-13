from datetime import datetime
from typing import Literal
from pydantic import BaseModel

from backend.schemas.weather import WeatherVolcanoRef


class CurrentAirQualitySchema(BaseModel):
    timestamp: str | None = None
    pm2_5: float | None = None
    pm10: float | None = None
    dust: float | None = None
    aerosol_optical_depth: float | None = None
    european_aqi: float | None = None
    us_aqi: float | None = None


class HourlyAirQualityItemSchema(BaseModel):
    timestamp: str
    pm2_5: float | None = None
    pm10: float | None = None
    dust: float | None = None
    aerosol_optical_depth: float | None = None
    european_aqi: float | None = None
    european_aqi_pm2_5: float | None = None
    european_aqi_pm10: float | None = None
    us_aqi: float | None = None
    carbon_monoxide: float | None = None
    nitrogen_dioxide: float | None = None
    sulphur_dioxide: float | None = None
    ozone: float | None = None


class AirQualityVolcanoResponse(BaseModel):
    provider: Literal["open_meteo"] = "open_meteo"
    source_mode: Literal["mock", "live"]
    volcano_source_mode: Literal["magma_live", "magma_mock", "magma_snapshot", "local_reference"] = "local_reference"
    cache_status: Literal["mock", "miss", "hit", "stale"]
    model_domain: str = "auto"
    volcano: WeatherVolcanoRef
    current_air_quality: CurrentAirQualitySchema
    hourly: list[HourlyAirQualityItemSchema]
    units: dict[str, str]
    unavailable_variables: list[str]
    timezone: str
    fetched_at: datetime
    data_timestamp: str | None = None
    current_timestamp: str | None = None
    hourly_timestamp: str | None = None


class AirQualityVolcanoListResponse(BaseModel):
    provider: Literal["open_meteo"] = "open_meteo"
    source_mode: Literal["mock", "live"]
    volcano_source_mode: Literal["magma_live", "magma_mock", "magma_snapshot", "local_reference"] = "local_reference"
    count: int
    items: list[AirQualityVolcanoResponse]


class AirQualityStatusResponse(BaseModel):
    provider: Literal["open_meteo"] = "open_meteo"
    mode: Literal["mock", "live"]
    configured: bool
    service_status: str
    last_checked_at: datetime | None = None
