from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.air_quality import router as air_quality_router
from backend.api.gis import router as gis_router
from backend.api.health import router as health_router
from backend.api.magma import router as magma_router
from backend.api.plume import router as plume_router
from backend.api.volcanoes import router as volcanoes_router
from backend.api.weather import router as weather_router
from backend.config import settings

fastapi_app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Backend API untuk sistem estimasi sebaran abu vulkanik Jawa Timur.",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

fastapi_app.include_router(health_router, prefix="/api")
fastapi_app.include_router(magma_router, prefix="/api")
fastapi_app.include_router(volcanoes_router, prefix="/api")
fastapi_app.include_router(weather_router, prefix="/api")
fastapi_app.include_router(air_quality_router, prefix="/api")
fastapi_app.include_router(gis_router, prefix="/api")
fastapi_app.include_router(plume_router, prefix="/api")


@fastapi_app.exception_handler(Exception)
async def global_exception_handler(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# Bungkus keseluruhan FastAPI ASGI app dengan CORSMiddleware sebagai middleware terluar
# agar error 500 dari ServerErrorMiddleware tetap memiliki header CORS.
app = CORSMiddleware(
    fastapi_app,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
