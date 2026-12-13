from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class VolcanoSinceSchema(BaseModel):
    date: str
    timezone_type: int | None = None
    timezone: str | None = None


class VolcanoItemSchema(BaseModel):
    """Schema item gunung api sesuai respons array GET /api/v2/volcano/list."""

    ga_code: str = Field(..., min_length=1)
    smithsonian_id: int | None = None
    ga_nama_gapi: str = Field(..., min_length=1)
    ga_kab_gapi: str | None = None
    ga_prov_gapi: str | None = None
    ga_koter_gapi: str | None = None
    ga_elev_gapi: int | float | None = None
    ga_lon_gapi: float
    ga_lat_gapi: float
    ga_status: Literal[1, 2, 3, 4]
    has_vona: bool
    url: str | None = None
    since: VolcanoSinceSchema | None = None


class VolcanoListResponse(BaseModel):
    source_mode: Literal["mock", "live", "snapshot"]
    source: str
    original_source: str | None = None
    fetched_at: datetime
    served_at: datetime | None = None
    is_stale: bool = False
    count: int
    items: list[VolcanoItemSchema]


class VolcanoStatusGroupSchema(BaseModel):
    """Kelompok tingkat aktivitas pada GET /api/v2/volcano/list/status."""

    level: Literal[1, 2, 3, 4]
    status: str
    jumlah: int
    daftar_gunungapi: list[str]


class VolcanoStatusResponse(BaseModel):
    source_mode: Literal["mock", "live"]
    source: str
    fetched_at: datetime
    url: str | None = None
    latest: list[VolcanoStatusGroupSchema]


class VolcanoStatusDateItemSchema(BaseModel):
    name: str
    date: str


class VolcanoStatusDateGroupSchema(BaseModel):
    """Kelompok tingkat aktivitas beserta tanggal berlaku pada GET /api/v2/volcano/list/status-date."""

    level: Literal[1, 2, 3, 4]
    status: str
    jumlah: int
    daftar_gunungapi: list[VolcanoStatusDateItemSchema]


class VolcanoStatusDateResponse(BaseModel):
    source_mode: Literal["mock", "live"]
    source: str
    fetched_at: datetime
    url: str | None = None
    latest: list[VolcanoStatusDateGroupSchema]
