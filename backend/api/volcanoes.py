from typing import NoReturn

from fastapi import APIRouter, HTTPException

from backend.schemas.volcano import (
    VolcanoListResponse,
    VolcanoStatusDateResponse,
    VolcanoStatusResponse,
)
from backend.services.magma.exceptions import (
    MagmaAPIError,
    MagmaAuthError,
    MagmaConfigError,
    MagmaConnectionError,
    MagmaInvalidResponseError,
    MagmaRateLimitError,
    MagmaServerError,
    MagmaTimeoutError,
)
from backend.services.magma.volcano import volcano_service

router = APIRouter(prefix="/volcanoes", tags=["Volcanoes"])


def _raise_http_error(exc: MagmaAPIError) -> NoReturn:
    if isinstance(exc, MagmaConfigError):
        raise HTTPException(status_code=503, detail=exc.message) from exc
    if isinstance(exc, MagmaRateLimitError):
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
        raise HTTPException(status_code=429, detail=exc.message, headers=headers) from exc
    if isinstance(exc, MagmaTimeoutError):
        raise HTTPException(status_code=504, detail=exc.message) from exc
    if isinstance(exc, (MagmaAuthError, MagmaConnectionError, MagmaServerError, MagmaInvalidResponseError)):
        raise HTTPException(status_code=502, detail=exc.message) from exc
    raise HTTPException(status_code=502, detail=exc.message) from exc


@router.get(
    "",
    response_model=VolcanoListResponse,
    summary="List Volcanoes",
    description="Mengambil daftar gunung api dari MAGMA Open API v2 (atau mock provider pada mode mock).",
)
async def list_volcanoes() -> VolcanoListResponse:
    try:
        return await volcano_service.get_volcano_list()
    except MagmaAPIError as exc:
        _raise_http_error(exc)


@router.get(
    "/status",
    response_model=VolcanoStatusResponse,
    summary="Volcano Activity Status Summary",
    description="Mengambil ringkasan tingkat aktivitas gunung api (Level I–IV).",
)
async def get_volcano_status() -> VolcanoStatusResponse:
    try:
        return await volcano_service.get_volcano_status()
    except MagmaAPIError as exc:
        _raise_http_error(exc)


@router.get(
    "/status-date",
    response_model=VolcanoStatusDateResponse,
    summary="Volcano Activity Status with Effective Date",
    description="Mengambil tingkat aktivitas gunung api beserta tanggal berlakunya.",
)
async def get_volcano_status_date() -> VolcanoStatusDateResponse:
    try:
        return await volcano_service.get_volcano_status_date()
    except MagmaAPIError as exc:
        _raise_http_error(exc)
