from fastapi import APIRouter, HTTPException

from backend.schemas.gis import AshImpactRequest, AshImpactResponse, GISStatusResponse
from backend.services.gis.exceptions import (
    GISDatasetNotFoundError,
    GISDependencyError,
    GISError,
    GISExecutionError,
    GISValidationError,
)
from backend.services.gis.service import gis_service

router = APIRouter(prefix="/gis", tags=["GIS"])


@router.get(
    "/status",
    response_model=GISStatusResponse,
    summary="GIS Engine & Dataset Status",
    description="Memeriksa kesiapan modul GIS, dependency Python, dan ketersediaan dataset spasial.",
)
def get_gis_status() -> GISStatusResponse:
    return gis_service.get_status()


@router.post(
    "/ash-impact",
    response_model=AshImpactResponse,
    summary="Run GIS Ash Impact Analysis",
    description="Menjalankan analisis dampak sebaran abu vulkanik terhadap bandara dan kecamatan menggunakan modul GIS.",
)
async def analyze_ash_impact(req: AshImpactRequest) -> AshImpactResponse:
    try:
        return await gis_service.analyze_ash_impact(req)
    except GISValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc
    except (GISDatasetNotFoundError, GISDependencyError) as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc
    except (GISExecutionError, GISError) as exc:
        raise HTTPException(status_code=500, detail=exc.message) from exc
