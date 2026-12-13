from typing import NoReturn

from fastapi import APIRouter, HTTPException

from backend.schemas.weather import (
    WeatherStatusResponse,
    WeatherVolcanoListResponse,
    WeatherVolcanoResponse,
)
from backend.services.weather.exceptions import (
    WeatherAPIError,
    WeatherConnectionError,
    WeatherInvalidResponseError,
    WeatherRateLimitError,
    WeatherServerError,
    WeatherTimeoutError,
)
from backend.services.weather.service import weather_service

router = APIRouter(prefix="/weather", tags=["Weather"])


def _raise_weather_http_error(exc: WeatherAPIError) -> NoReturn:
    if isinstance(exc, WeatherRateLimitError):
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
        raise HTTPException(status_code=429, detail=exc.message, headers=headers) from exc
    if isinstance(exc, WeatherTimeoutError):
        raise HTTPException(status_code=504, detail=exc.message) from exc
    if isinstance(exc, (WeatherConnectionError, WeatherServerError, WeatherInvalidResponseError)):
        raise HTTPException(status_code=502, detail=exc.message) from exc
    raise HTTPException(status_code=502, detail=exc.message) from exc


@router.get(
    "/status",
    response_model=WeatherStatusResponse,
    summary="Weather Service Status",
    description="Memeriksa status layanan Open-Meteo Weather API (mode mock/live).",
)
def get_weather_status() -> WeatherStatusResponse:
    return weather_service.get_status()


@router.get(
    "/volcanoes",
    response_model=WeatherVolcanoListResponse,
    summary="Weather for All Volcanoes",
    description="Mengambil ringkasan data cuaca dan angin pada beberapa level tekanan untuk gunung api.",
)
async def get_all_volcanoes_weather() -> WeatherVolcanoListResponse:
    try:
        return await weather_service.get_all_volcanoes_weather()
    except WeatherAPIError as exc:
        _raise_weather_http_error(exc)


@router.get(
    "/volcanoes/{volcano_code}",
    response_model=WeatherVolcanoResponse,
    summary="Weather for Single Volcano",
    description="Mengambil data cuaca untuk satu gunung api berdasarkan kode gunung (mis. SMR, BRO, RAU, KLD).",
)
async def get_volcano_weather(volcano_code: str) -> WeatherVolcanoResponse:
    try:
        res = await weather_service.get_volcano_weather_by_code(volcano_code)
    except WeatherAPIError as exc:
        _raise_weather_http_error(exc)

    if res is None:
        raise HTTPException(status_code=404, detail=f"Volcano '{volcano_code}' not found")
    return res
