import math
from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator

from backend.schemas.gis import AshImpactResponse
from backend.schemas.weather import HourlyForecastItemSchema


class PlumeSourceCoordinates(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class PlumeInput(BaseModel):
    """Input tervalidasi untuk perhitungan arah dan perpindahan plume (tanpa default tinggi kolom)."""

    volcano_code: str = Field(..., min_length=1)
    source_latitude: float = Field(..., ge=-90.0, le=90.0, allow_inf_nan=False)
    source_longitude: float = Field(..., ge=-180.0, le=180.0, allow_inf_nan=False)
    volcano_elevation_m: float = Field(..., ge=0.0, allow_inf_nan=False)
    eruption_column_height_m_agl: float = Field(..., gt=0.0, allow_inf_nan=False)
    weather_forecast: list[HourlyForecastItemSchema] = Field(..., min_length=2)
    forecast_base_timestamp: str | None = None
    forecast_horizons_hours: list[int] = Field(default_factory=lambda: [1, 2, 3], min_length=1)

    @field_validator("source_latitude", "source_longitude", "volcano_elevation_m", "eruption_column_height_m_agl")
    @classmethod
    def _must_be_finite(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Value must be finite (not NaN or Infinity)")
        return v

    @field_validator("forecast_base_timestamp")
    @classmethod
    def _validate_base_timestamp(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        try:
            dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"Invalid ISO-8601 forecast_base_timestamp: '{v}'") from exc
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError(f"forecast_base_timestamp must be timezone-aware: '{v}'")
        _ = dt.astimezone(timezone.utc)
        return cleaned

    @field_validator("forecast_horizons_hours")
    @classmethod
    def _validate_mvp_horizons(cls, v: list[int]) -> list[int]:
        for h in v:
            if h not in (1, 2, 3):
                raise ValueError(f"Invalid horizon {h}; MVP only supports horizons 1, 2, or 3 hours")
        return v


class PlumeIntervalDetail(BaseModel):
    start_timestamp: str
    end_timestamp: str
    duration_seconds: float
    pressure_level_hpa: Literal[850, 700, 500]
    wind_speed_ms: float
    wind_direction_deg: float
    bearing_deg: float
    geopotential_height_m: float | None = None
    delta_east_m: float
    delta_north_m: float


class PlumeHorizonProjection(BaseModel):
    forecast_horizon_hours: int
    forecast_timestamp: str
    distance_m: float
    bearing_deg: float | None = None
    total_east_m: float
    total_north_m: float
    projected_latitude: float = Field(..., ge=-90.0, le=90.0)
    projected_longitude: float = Field(..., ge=-180.0, le=180.0)
    intervals_used: list[PlumeIntervalDetail]


class PlumeModelMetadata(BaseModel):
    method: str = "piecewise_hourly_simple_advection"
    model_type: str = "horizontal_wind_advection"
    coordinate_method: str = "wgs84_geodesic_fwd"
    assumptions: list[str]
    limitations: list[str]


class PlumeProjectionResult(BaseModel):
    volcano_code: str
    source_coordinates: PlumeSourceCoordinates
    volcano_elevation_m: float
    eruption_column_height_m_agl: float
    plume_altitude_m_asl: float
    pressure_level_hpa: Literal[850, 700, 500]
    projections: list[PlumeHorizonProjection]
    model_metadata: PlumeModelMetadata


class PlumeProjectRequest(BaseModel):
    """Request body untuk endpoint POST /api/plume/project."""

    volcano_code: str = Field(..., min_length=1)
    eruption_column_height_m_agl: float = Field(..., gt=0.0, allow_inf_nan=False)
    forecast_base_timestamp: str | None = None
    forecast_horizons_hours: list[int] = Field(default_factory=lambda: [1, 2, 3], min_length=1)

    @field_validator("volcano_code")
    @classmethod
    def _strip_volcano_code(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("volcano_code must not be empty")
        return cleaned

    @field_validator("eruption_column_height_m_agl")
    @classmethod
    def _finite_column_height(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("eruption_column_height_m_agl must be finite")
        return v

    @field_validator("forecast_base_timestamp")
    @classmethod
    def _validate_base_timestamp(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        try:
            dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"Invalid ISO-8601 forecast_base_timestamp: '{v}'") from exc
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError(f"forecast_base_timestamp must be timezone-aware: '{v}'")
        _ = dt.astimezone(timezone.utc)
        return cleaned

    @field_validator("forecast_horizons_hours")
    @classmethod
    def _validate_horizons(cls, v: list[int]) -> list[int]:
        for h in v:
            if h not in (1, 2, 3):
                raise ValueError(f"Invalid horizon {h}; MVP only supports 1, 2, or 3 hours")
        return v


class PlumeVolcanoInfo(BaseModel):
    code: str
    name: str
    latitude: float
    longitude: float
    elevation_m: float
    source_mode: str


class PlumeInputSummary(BaseModel):
    eruption_column_height_m_agl: float
    plume_altitude_m_asl: float
    pressure_level_hpa: Literal[850, 700, 500]


class PlumeWeatherMetadata(BaseModel):
    weather_source_mode: Literal["mock", "live"]
    forecast_base_timestamp: str
    timezone: str


class PlumeProjectResponse(BaseModel):
    volcano: PlumeVolcanoInfo
    plume_input: PlumeInputSummary
    weather_metadata: PlumeWeatherMetadata
    projections: list[PlumeHorizonProjection]
    model_metadata: PlumeModelMetadata


class PlumeGeometryResult(BaseModel):
    """Hasil pembentukan geometri GeoJSON (Point, LineString, dan opsional Polygon koridor)."""

    volcano_code: str
    corridor_generated: bool
    corridor_status: str
    corridor_half_width_m: float | None = None
    corridor_width_m: float | None = None
    stationary_horizons: list[int] = Field(default_factory=list)
    feature_collection: dict[str, Any]


class PlumeImpactRequest(PlumeProjectRequest):
    """Request body untuk endpoint integrasi POST /api/plume/ash-impact."""

    corridor_half_width_m: float | None = Field(
        default=None,
        gt=0.0,
        allow_inf_nan=False,
        description="Setengah lebar koridor operasional (meter). Tanpa default; jika null, analisis GIS dilewati.",
    )
    include_districts: bool = Field(
        default=False,
        description="Aktifkan analisis overlay batas kecamatan (~92.9 MB).",
    )

    @field_validator("corridor_half_width_m")
    @classmethod
    def _finite_corridor_width(cls, v: float | None) -> float | None:
        if v is not None and not math.isfinite(v):
            raise ValueError("corridor_half_width_m must be finite")
        return v


class PlumeHorizonGISResult(BaseModel):
    forecast_horizon_hours: int
    forecast_timestamp: str
    gis_result: AshImpactResponse


class PlumeGISAnalysisSummary(BaseModel):
    status: Literal["completed", "skipped_width_not_provided", "skipped_stationary_plume"]
    geometry_semantics: str = "operational_trajectory_corridor"
    results: list[PlumeHorizonGISResult] = Field(default_factory=list)


class PlumeImpactResponse(BaseModel):
    plume: PlumeProjectResponse
    geometry: PlumeGeometryResult
    gis_analysis: PlumeGISAnalysisSummary
