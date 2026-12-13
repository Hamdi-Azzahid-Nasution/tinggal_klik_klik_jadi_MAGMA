from fastapi import APIRouter, HTTPException

from backend.schemas.plume import (
    PlumeImpactRequest,
    PlumeImpactResponse,
    PlumeProjectRequest,
    PlumeProjectResponse,
)
from backend.services.gis.exceptions import (
    GISDatasetNotFoundError,
    GISDependencyError,
    GISError,
    GISExecutionError,
    GISValidationError,
)
from backend.services.magma.exceptions import (
    MagmaAPIError,
    MagmaConfigError,
    MagmaRateLimitError,
    MagmaTimeoutError,
)
from backend.services.plume import (
    PlumeDataUnavailableError,
    PlumeGeometryError,
    PlumeValidationError,
    PlumeVolcanoNotFoundError,
    plume_impact_service,
    plume_service,
)
from backend.services.weather.exceptions import (
    WeatherAPIError,
    WeatherRateLimitError,
    WeatherTimeoutError,
)

router = APIRouter(prefix="/plume", tags=["Plume"])


@router.post(
    "/project",
    response_model=PlumeProjectResponse,
    summary="Project Volcanic Ash Plume (+1h, +2h, +3h)",
    description=(
        "Menghitung proyeksi arah dan perpindahan titik plume (+1h, +2h, +3h) "
        "berdasarkan data gunung api, prakiraan angin Open-Meteo, dan Plume Engine."
    ),
)
async def project_plume_endpoint(req: PlumeProjectRequest) -> PlumeProjectResponse:
    try:
        return await plume_service.project(req)
    except PlumeVolcanoNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    except PlumeValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc
    except PlumeDataUnavailableError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc
    except MagmaConfigError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc
    except MagmaRateLimitError as exc:
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
        raise HTTPException(status_code=429, detail=exc.message, headers=headers) from exc
    except MagmaTimeoutError as exc:
        raise HTTPException(status_code=504, detail=exc.message) from exc
    except MagmaAPIError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc
    except WeatherRateLimitError as exc:
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
        raise HTTPException(status_code=429, detail=exc.message, headers=headers) from exc
    except WeatherTimeoutError as exc:
        raise HTTPException(status_code=504, detail=exc.message) from exc
    except WeatherAPIError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc


@router.post(
    "/ash-impact",
    response_model=PlumeImpactResponse,
    summary="Project Plume, Build Geometry, and Run GIS Impact Analysis",
    description=(
        "Menggabungkan Plume Engine (+1h, +2h, +3h), Geometry Builder (Point, LineString, "
        "dan opsional Corridor Polygon), serta GIS Engine untuk analisis bandara dan wilayah."
    ),
)
async def project_plume_ash_impact(req: PlumeImpactRequest) -> PlumeImpactResponse:
    try:
        return await plume_impact_service.analyze(req)
    except PlumeVolcanoNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    except (PlumeValidationError, GISValidationError) as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc
    except (PlumeDataUnavailableError, MagmaConfigError, GISDatasetNotFoundError, GISDependencyError) as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc
    except MagmaRateLimitError as exc:
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
        raise HTTPException(status_code=429, detail=exc.message, headers=headers) from exc
    except MagmaTimeoutError as exc:
        raise HTTPException(status_code=504, detail=exc.message) from exc
    except MagmaAPIError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc
    except WeatherRateLimitError as exc:
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
        raise HTTPException(status_code=429, detail=exc.message, headers=headers) from exc
    except WeatherTimeoutError as exc:
        raise HTTPException(status_code=504, detail=exc.message) from exc
    except WeatherAPIError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc
    except (PlumeGeometryError, GISExecutionError, GISError) as exc:
        raise HTTPException(status_code=500, detail=exc.message) from exc
