from typing import Any, Literal
from pydantic import BaseModel, Field


class DatasetStatusSchema(BaseModel):
    name: str
    path: str
    available: bool
    size_bytes: int | None = None


class GISStatusResponse(BaseModel):
    service_status: Literal["ready", "degraded", "unavailable"]
    engine_importable: bool
    dependencies: dict[str, bool]
    datasets: list[DatasetStatusSchema]
    detail: str


class AshImpactRequest(BaseModel):
    ash_polygon_geojson: dict[str, Any] = Field(
        ...,
        description="GeoJSON Polygon atau MultiPolygon dalam CRS EPSG:4326 ([lon, lat]).",
    )
    source_coord_lon_lat: list[float] | None = Field(
        default=None,
        min_length=2,
        max_length=2,
        description="Koordinat sumber erupsi [longitude, latitude]. Opsional; default centroid poligon.",
    )
    include_districts: bool = Field(
        default=True,
        description="Sertakan analisis overlay kecamatan (membutuhkan batas_kecamatan_jatim.geojson).",
    )


class AshImpactResponse(BaseModel):
    source_coord_lon_lat: list[float]
    ash_geometry_type: str
    ash_polygon_geojson: dict[str, Any]
    airports: list[dict[str, Any]]
    districts_summary: list[dict[str, Any]]
    districts_geojson: dict[str, Any]
    dataset_sources: dict[str, str]
