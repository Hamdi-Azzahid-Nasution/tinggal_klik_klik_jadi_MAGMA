import asyncio

import httpx
import pytest

from backend.schemas.gis import AshImpactRequest, AshImpactResponse
from backend.schemas.plume import PlumeImpactRequest
from backend.services.gis.exceptions import GISExecutionError
from backend.services.gis.service import GISService
from backend.services.magma.client import MagmaClient
from backend.services.magma.volcano import MagmaVolcanoService
from backend.services.plume import PlumeImpactService, PlumeService
from backend.services.weather.cache import WeatherCache
from backend.services.weather.client import OpenMeteoClient
from backend.services.weather.service import WeatherService


class _FakeGISService(GISService):
    def __init__(self, fail: bool = False) -> None:
        super().__init__()
        self.calls: list[AshImpactRequest] = []
        self.fail = fail

    async def analyze_ash_impact(self, req: AshImpactRequest) -> AshImpactResponse:
        self.calls.append(req)
        if self.fail:
            raise GISExecutionError("Simulated GIS failure")
        assert req.ash_polygon_geojson["type"] in ("Polygon", "MultiPolygon")
        return AshImpactResponse(
            source_coord_lon_lat=req.source_coord_lon_lat or [112.92, -8.108],
            ash_geometry_type=req.ash_polygon_geojson["type"],
            ash_polygon_geojson=req.ash_polygon_geojson,
            airports=[],
            districts_summary=[],
            districts_geojson={"type": "FeatureCollection", "features": []},
            dataset_sources={"airports": "mock", "boundaries": "mock", "districts": "disabled"},
        )


def _make_plume_svc(zero_wind: bool = False) -> PlumeService:
    if not zero_wind:
        return PlumeService(
            volcano_svc=MagmaVolcanoService(client=MagmaClient(mode="mock")),
            weather_svc=WeatherService(mode="mock"),
        )

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "timezone": "Asia/Jakarta",
                "hourly": {
                    "time": [
                        "2026-12-13T16:00+07:00",
                        "2026-12-13T17:00+07:00",
                        "2026-12-13T18:00+07:00",
                        "2026-12-13T19:00+07:00",
                    ],
                    "wind_speed_500hPa": [0.0, 0.0, 0.0, 0.0],
                    "wind_direction_500hPa": [90.0, 90.0, 90.0, 90.0],
                },
            },
        )

    return PlumeService(
        volcano_svc=MagmaVolcanoService(client=MagmaClient(mode="mock")),
        weather_svc=WeatherService(
            mode="live",
            client=OpenMeteoClient(max_retries=0, transport=httpx.MockTransport(handler)),
            cache=WeatherCache(ttl_seconds=600),
        ),
    )


def test_plume_impact_service_runs_gis_for_3_horizons() -> None:
    fake_gis = _FakeGISService()
    svc = PlumeImpactService(plume_svc=_make_plume_svc(), gis_svc=fake_gis)

    res = asyncio.run(
        svc.analyze(
            PlumeImpactRequest(
                volcano_code="SMR",
                eruption_column_height_m_agl=3000.0,
                corridor_half_width_m=5000.0,
                include_districts=True,
            )
        )
    )
    assert res.gis_analysis.status == "completed"
    assert len(res.gis_analysis.results) == 3
    assert [r.forecast_horizon_hours for r in res.gis_analysis.results] == [1, 2, 3]
    assert len(fake_gis.calls) == 3
    assert all(c.include_districts is True for c in fake_gis.calls)


def test_plume_impact_service_skips_gis_when_width_missing() -> None:
    fake_gis = _FakeGISService()
    svc = PlumeImpactService(plume_svc=_make_plume_svc(), gis_svc=fake_gis)

    res = asyncio.run(
        svc.analyze(
            PlumeImpactRequest(
                volcano_code="SMR",
                eruption_column_height_m_agl=3000.0,
                corridor_half_width_m=None,
            )
        )
    )
    assert res.gis_analysis.status == "skipped_width_not_provided"
    assert res.gis_analysis.results == []
    assert len(fake_gis.calls) == 0


def test_plume_impact_service_skips_gis_when_stationary() -> None:
    fake_gis = _FakeGISService()
    svc = PlumeImpactService(plume_svc=_make_plume_svc(zero_wind=True), gis_svc=fake_gis)

    res = asyncio.run(
        svc.analyze(
            PlumeImpactRequest(
                volcano_code="SMR",
                eruption_column_height_m_agl=3000.0,
                corridor_half_width_m=5000.0,
            )
        )
    )
    assert res.gis_analysis.status == "skipped_stationary_plume"
    assert res.gis_analysis.results == []
    assert len(fake_gis.calls) == 0


def test_plume_impact_service_propagates_gis_error() -> None:
    fake_gis = _FakeGISService(fail=True)
    svc = PlumeImpactService(plume_svc=_make_plume_svc(), gis_svc=fake_gis)

    with pytest.raises(GISExecutionError):
        asyncio.run(
            svc.analyze(
                PlumeImpactRequest(
                    volcano_code="SMR",
                    eruption_column_height_m_agl=3000.0,
                    corridor_half_width_m=5000.0,
                )
            )
        )
