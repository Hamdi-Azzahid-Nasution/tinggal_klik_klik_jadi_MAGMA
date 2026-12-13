from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class WeatherVolcanoRef(BaseModel):
    code: str
    name: str
    latitude: float
    longitude: float


class CurrentWeatherSchema(BaseModel):
    temperature_c: float | None = None
    relative_humidity_percent: float | None = None
    pressure_msl_hpa: float | None = None
    surface_pressure_hpa: float | None = None


class SurfaceWindSchema(BaseModel):
    speed_ms: float | None = None
    direction_deg: float | None = None


class PressureWindSchema(BaseModel):
    speed_ms: float | None = None
    direction_deg: float | None = None
    geopotential_height_m: float | None = None


class WindLevelsSchema(BaseModel):
    level_10m: SurfaceWindSchema = Field(alias="10m")
    level_80m: SurfaceWindSchema = Field(alias="80m")
    level_120m: SurfaceWindSchema = Field(alias="120m")
    level_850hPa: PressureWindSchema = Field(alias="850hPa")
    level_700hPa: PressureWindSchema = Field(alias="700hPa")
    level_500hPa: PressureWindSchema = Field(alias="500hPa")

    model_config = {"populate_by_name": True}


class HourlyForecastItemSchema(BaseModel):
    timestamp: str
    current_weather: CurrentWeatherSchema
    wind_levels: WindLevelsSchema


class WeatherVolcanoResponse(BaseModel):
    provider: Literal["open_meteo"] = "open_meteo"
    source_mode: Literal["mock", "live"]
    volcano_source_mode: Literal["magma_live", "magma_mock", "magma_snapshot", "local_reference"] = "local_reference"
    cache_status: Literal["mock", "miss", "hit", "stale"]
    volcano: WeatherVolcanoRef
    current_weather: CurrentWeatherSchema
    wind_levels: WindLevelsSchema
    forecast: list[HourlyForecastItemSchema]
    fetched_at: datetime
    data_timestamp: str | None = None
    current_timestamp: str | None = None
    pressure_level_timestamp: str | None = None
    timezone: str


class WeatherVolcanoListResponse(BaseModel):
    provider: Literal["open_meteo"] = "open_meteo"
    source_mode: Literal["mock", "live"]
    volcano_source_mode: Literal["magma_live", "magma_mock", "magma_snapshot", "local_reference"] = "local_reference"
    count: int
    items: list[WeatherVolcanoResponse]


class WeatherStatusResponse(BaseModel):
    provider: Literal["open_meteo"] = "open_meteo"
    mode: Literal["mock", "live"]
    configured: bool
    service_status: str
    last_checked_at: datetime | None = None
