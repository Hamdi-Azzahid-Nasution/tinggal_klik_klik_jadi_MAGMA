from typing import NoReturn

from fastapi import APIRouter, HTTPException

from backend.schemas.air_quality import (
    AirQualityStatusResponse,
    AirQualityVolcanoListResponse,
    AirQualityVolcanoResponse,
)
from backend.services.air_quality.exceptions import (
    AirQualityAPIError,
    AirQualityConnectionError,
    AirQualityInvalidResponseError,
    AirQualityRateLimitError,
    AirQualityServerError,
    AirQualityTimeoutError,
)
from backend.services.air_quality.service import air_quality_service

router = APIRouter(prefix="/air-quality", tags=["Air Quality"])


def _raise_aq_http_error(exc: AirQualityAPIError) -> NoReturn:
    if isinstance(exc, AirQualityRateLimitError):
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
        raise HTTPException(status_code=429, detail=exc.message, headers=headers) from exc
    if isinstance(exc, AirQualityTimeoutError):
        raise HTTPException(status_code=504, detail=exc.message) from exc
    if isinstance(exc, (AirQualityConnectionError, AirQualityServerError, AirQualityInvalidResponseError)):
        raise HTTPException(status_code=502, detail=exc.message) from exc
    raise HTTPException(status_code=502, detail=exc.message) from exc


@router.get(
    "/status",
    response_model=AirQualityStatusResponse,
    summary="Air Quality Service Status",
    description="Memeriksa status layanan Open-Meteo Air Quality API (mode mock/live).",
)
def get_air_quality_status() -> AirQualityStatusResponse:
    return air_quality_service.get_status()


@router.get(
    "/volcanoes",
    response_model=AirQualityVolcanoListResponse,
    summary="Air Quality for All Volcanoes",
    description="Mengambil data kualitas udara (PM2.5, PM10, dust, AOD, AQI) untuk gunung api.",
)
async def get_all_volcanoes_air_quality() -> AirQualityVolcanoListResponse:
    try:
        return await air_quality_service.get_all_volcanoes_air_quality()
    except AirQualityAPIError as exc:
        _raise_aq_http_error(exc)


@router.get(
    "/volcanoes/{volcano_code}",
    response_model=AirQualityVolcanoResponse,
    summary="Air Quality for Single Volcano",
    description="Mengambil data kualitas udara untuk satu gunung api berdasarkan kode gunung (mis. SMR, BRO, RAU, KLD).",
)
async def get_volcano_air_quality(volcano_code: str) -> AirQualityVolcanoResponse:
    try:
        res = await air_quality_service.get_volcano_air_quality_by_code(volcano_code)
    except AirQualityAPIError as exc:
        _raise_aq_http_error(exc)

    if res is None:
        raise HTTPException(status_code=404, detail=f"Volcano '{volcano_code}' not found")
    return res
