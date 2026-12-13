import importlib
import json
import math
from pathlib import Path
from typing import Any

import anyio

from backend.schemas.gis import (
    AshImpactRequest,
    AshImpactResponse,
    DatasetStatusSchema,
    GISStatusResponse,
)
from backend.services.gis.exceptions import (
    GISDatasetNotFoundError,
    GISDependencyError,
    GISExecutionError,
    GISValidationError,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _sanitize_json_value(val: Any) -> Any:
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return None
    if isinstance(val, dict):
        return {k: _sanitize_json_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_sanitize_json_value(v) for v in val]
    return val


class GISService:
    """Adapter backend untuk memanggil run_ash_impact_analysis() dari modul GIS."""

    def __init__(self, project_root: Path | None = None) -> None:
        self.project_root = project_root or PROJECT_ROOT

    @property
    def airports_path(self) -> Path:
        return self.project_root / "data" / "raw" / "bandara_jatim.json"

    @property
    def boundaries_path(self) -> Path:
        return self.project_root / "data" / "raw" / "jatim.geojson"

    @property
    def districts_path(self) -> Path:
        return self.project_root / "data" / "raw" / "batas_kecamatan_jatim.geojson"

    def _check_dependencies(self) -> dict[str, bool]:
        deps = {}
        for pkg in ("geopandas", "shapely", "pandas", "folium"):
            try:
                importlib.import_module(pkg)
                deps[pkg] = True
            except ImportError:
                deps[pkg] = False
        return deps

    def _check_engine_importable(self) -> bool:
        try:
            mod = importlib.import_module("script.analisis_dampak_bandara")
            return hasattr(mod, "run_ash_impact_analysis")
        except Exception:
            return False

    def _dataset_status(self, name: str, path: Path) -> DatasetStatusSchema:
        available = path.is_file()
        size_bytes = path.stat().st_size if available else None
        return DatasetStatusSchema(
            name=name,
            path=str(path),
            available=available,
            size_bytes=size_bytes,
        )

    def get_status(self) -> GISStatusResponse:
        deps = self._check_dependencies()
        engine_ok = self._check_engine_importable()
        datasets = [
            self._dataset_status("bandara_jatim.json", self.airports_path),
            self._dataset_status("jatim.geojson", self.boundaries_path),
            self._dataset_status("batas_kecamatan_jatim.geojson", self.districts_path),
        ]
        all_deps_ok = all(deps.values())
        core_datasets_ok = datasets[0].available and datasets[1].available

        if not all_deps_ok or not engine_ok:
            status = "unavailable"
            detail = "GIS dependencies or script.analisis_dampak_bandara not available"
        elif not core_datasets_ok or not datasets[2].available:
            status = "degraded"
            detail = "GIS engine ready, but one or more spatial datasets are missing"
        else:
            status = "ready"
            detail = "GIS engine, dependencies, and all spatial datasets are ready"

        return GISStatusResponse(
            service_status=status,
            engine_importable=engine_ok,
            dependencies=deps,
            datasets=datasets,
            detail=detail,
        )

    def _run_sync(self, req: AshImpactRequest) -> AshImpactResponse:
        deps = self._check_dependencies()
        if not all(deps.values()):
            missing = [k for k, ok in deps.items() if not ok]
            raise GISDependencyError(f"Missing GIS dependencies: {', '.join(missing)}")

        try:
            from script.analisis_dampak_bandara import run_ash_impact_analysis
        except Exception as exc:
            raise GISDependencyError("Failed to import script.analisis_dampak_bandara") from exc

        if not self.airports_path.is_file():
            raise GISDatasetNotFoundError(f"Airports dataset not found: {self.airports_path}")
        if not self.boundaries_path.is_file():
            raise GISDatasetNotFoundError(f"Boundaries dataset not found: {self.boundaries_path}")
        if req.include_districts and not self.districts_path.is_file():
            raise GISDatasetNotFoundError(f"Districts dataset not found: {self.districts_path}")

        try:
            result = run_ash_impact_analysis(
                ash_polygon_geojson=req.ash_polygon_geojson,
                source_coord_lon_lat=req.source_coord_lon_lat,
                airports_json_path=str(self.airports_path),
                boundaries_geojson_path=str(self.boundaries_path),
                district_geojson_path=str(self.districts_path) if req.include_districts else None,
            )
        except ValueError as exc:
            raise GISValidationError(str(exc)) from exc
        except Exception as exc:
            raise GISExecutionError(f"GIS analysis failed: {exc}") from exc

        raw_gdf = result["districts"]["raw_gdf"]
        if raw_gdf is not None and not raw_gdf.empty:
            districts_geojson = json.loads(raw_gdf.to_json(default=str))
        else:
            districts_geojson = {"type": "FeatureCollection", "features": []}

        return AshImpactResponse(
            source_coord_lon_lat=[float(x) for x in result["source_coord_lon_lat"]],
            ash_geometry_type=str(result["ash_geometry_type"]),
            ash_polygon_geojson=_sanitize_json_value(result["ash_polygon_geojson"]),
            airports=_sanitize_json_value(result["airports"]["records"]),
            districts_summary=_sanitize_json_value(result["districts"]["summary_records"]),
            districts_geojson=_sanitize_json_value(districts_geojson),
            dataset_sources={
                "airports": str(self.airports_path),
                "boundaries": str(self.boundaries_path),
                "districts": str(self.districts_path) if req.include_districts else "disabled",
            },
        )

    async def analyze_ash_impact(self, req: AshImpactRequest) -> AshImpactResponse:
        return await anyio.to_thread.run_sync(self._run_sync, req)


gis_service = GISService()
