import logging

from backend.schemas.gis import AshImpactRequest
from backend.schemas.plume import (
    PlumeGISAnalysisSummary,
    PlumeHorizonGISResult,
    PlumeImpactRequest,
    PlumeImpactResponse,
    PlumeProjectionResult,
    PlumeSourceCoordinates,
)
from backend.services.gis.service import GISService, gis_service as default_gis_service
from backend.services.plume.geometry import build_plume_geometry
from backend.services.plume.service import PlumeService, plume_service as default_plume_service

logger = logging.getLogger("backend.services.plume.impact")


class PlumeImpactService:
    """Orchestration service: PlumeService -> Geometry Builder -> GISService."""

    def __init__(
        self,
        plume_svc: PlumeService | None = None,
        gis_svc: GISService | None = None,
    ) -> None:
        self._plume_svc = plume_svc or default_plume_service
        self._gis_svc = gis_svc or default_gis_service

    async def analyze(self, req: PlumeImpactRequest) -> PlumeImpactResponse:
        # 1. Jalankan proyeksi plume melalui PlumeService
        plume_res = await self._plume_svc.project(req)

        # 2. Bangun geometri GeoJSON melalui build_plume_geometry()
        projection_result = PlumeProjectionResult(
            volcano_code=plume_res.volcano.code,
            source_coordinates=PlumeSourceCoordinates(
                latitude=plume_res.volcano.latitude,
                longitude=plume_res.volcano.longitude,
            ),
            volcano_elevation_m=plume_res.volcano.elevation_m,
            eruption_column_height_m_agl=plume_res.plume_input.eruption_column_height_m_agl,
            plume_altitude_m_asl=plume_res.plume_input.plume_altitude_m_asl,
            pressure_level_hpa=plume_res.plume_input.pressure_level_hpa,
            projections=plume_res.projections,
            model_metadata=plume_res.model_metadata,
        )
        geom_res = build_plume_geometry(
            projection_result,
            corridor_half_width_m=req.corridor_half_width_m,
        )

        # 3. Cek apakah GIS analysis perlu dijalankan
        if req.corridor_half_width_m is None:
            return PlumeImpactResponse(
                plume=plume_res,
                geometry=geom_res,
                gis_analysis=PlumeGISAnalysisSummary(
                    status="skipped_width_not_provided",
                    results=[],
                ),
            )

        if not geom_res.corridor_generated:
            return PlumeImpactResponse(
                plume=plume_res,
                geometry=geom_res,
                gis_analysis=PlumeGISAnalysisSummary(
                    status="skipped_stationary_plume",
                    results=[],
                ),
            )

        # 4. Ekstrak operational_trajectory_corridor per horizon & jalankan GIS secara berurutan
        corridor_features = [
            f
            for f in geom_res.feature_collection.get("features", [])
            if f.get("properties", {}).get("geometry_semantics") == "operational_trajectory_corridor"
            and f.get("geometry", {}).get("type") in ("Polygon", "MultiPolygon")
        ]

        gis_results: list[PlumeHorizonGISResult] = []
        source_lon_lat = [plume_res.volcano.longitude, plume_res.volcano.latitude]

        for feat in corridor_features:
            props = feat["properties"]
            horizon = int(props["forecast_horizon_hours"])
            ts = str(props["forecast_timestamp"])

            try:
                gis_out = await self._gis_svc.analyze_ash_impact(
                    AshImpactRequest(
                        ash_polygon_geojson=feat["geometry"],
                        source_coord_lon_lat=source_lon_lat,
                        include_districts=req.include_districts,
                    )
                )
            except Exception as exc:
                logger.error(
                    "GIS analysis failed for volcano=%s horizon=+%dh: %s",
                    plume_res.volcano.code,
                    horizon,
                    type(exc).__name__,
                )
                raise

            gis_results.append(
                PlumeHorizonGISResult(
                    forecast_horizon_hours=horizon,
                    forecast_timestamp=ts,
                    gis_result=gis_out,
                )
            )

        return PlumeImpactResponse(
            plume=plume_res,
            geometry=geom_res,
            gis_analysis=PlumeGISAnalysisSummary(
                status="completed",
                results=gis_results,
            ),
        )


plume_impact_service = PlumeImpactService()
