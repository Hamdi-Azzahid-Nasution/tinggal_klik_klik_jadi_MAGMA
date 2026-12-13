import asyncio
from datetime import datetime, timezone

import httpx
import pytest

from pydantic import ValidationError

from backend.schemas.plume import PlumeProjectRequest
from backend.schemas.volcano import VolcanoItemSchema, VolcanoListResponse
from backend.services.magma.client import MagmaClient
from backend.services.magma.volcano import MagmaVolcanoService
from backend.services.plume import (
    PlumeDataUnavailableError,
    PlumeService,
    PlumeValidationError,
    PlumeVolcanoNotFoundError,
)
from backend.services.weather.cache import WeatherCache
from backend.services.weather.client import OpenMeteoClient
from backend.services.weather.exceptions import WeatherServerError
from backend.services.weather.service import WeatherService


def test_plume_service_success_mock_mode() -> None:
    svc = PlumeService(
        volcano_svc=MagmaVolcanoService(client=MagmaClient(mode="mock")),
        weather_svc=WeatherService(mode="mock"),
    )
    res = asyncio.run(
        svc.project(PlumeProjectRequest(volcano_code="SMR", eruption_column_height_m_agl=3000.0))
    )
    assert res.volcano.code == "SMR"
    assert res.volcano.source_mode == "mock"
    assert res.weather_metadata.weather_source_mode == "mock"
    assert res.plume_input.plume_altitude_m_asl == 6676.0
    assert res.plume_input.pressure_level_hpa == 500
    assert [p.forecast_horizon_hours for p in res.projections] == [1, 2, 3]


def test_plume_service_volcano_not_found() -> None:
    svc = PlumeService(
        volcano_svc=MagmaVolcanoService(client=MagmaClient(mode="mock")),
        weather_svc=WeatherService(mode="mock"),
    )
    with pytest.raises(PlumeVolcanoNotFoundError):
        asyncio.run(svc.project(PlumeProjectRequest(volcano_code="UNKNOWN", eruption_column_height_m_agl=2000.0)))


def test_plume_service_missing_elevation_raises_unavailable() -> None:
    class NoElevVolcanoSvc(MagmaVolcanoService):
        async def get_volcano_list(self) -> VolcanoListResponse:
            return VolcanoListResponse(
                source_mode="mock",
                source="test",
                fetched_at=datetime.now(timezone.utc),
                count=1,
                items=[
                    VolcanoItemSchema(
                        ga_code="SMR",
                        ga_nama_gapi="Semeru",
                        ga_elev_gapi=None,
                        ga_lon_gapi=112.92,
                        ga_lat_gapi=-8.108,
                        ga_status=3,
                        has_vona=True,
                    )
                ],
            )

    svc = PlumeService(volcano_svc=NoElevVolcanoSvc(), weather_svc=WeatherService(mode="mock"))
    with pytest.raises(PlumeDataUnavailableError):
        asyncio.run(svc.project(PlumeProjectRequest(volcano_code="SMR", eruption_column_height_m_agl=2000.0)))


def test_plume_service_weather_failure_no_fallback_to_mock() -> None:
    weather_svc = WeatherService(
        mode="live",
        client=OpenMeteoClient(max_retries=0, transport=httpx.MockTransport(lambda _: httpx.Response(503))),
        cache=WeatherCache(ttl_seconds=600),
    )
    svc = PlumeService(
        volcano_svc=MagmaVolcanoService(client=MagmaClient(mode="mock")),
        weather_svc=weather_svc,
    )
    with pytest.raises(WeatherServerError):
        asyncio.run(svc.project(PlumeProjectRequest(volcano_code="SMR", eruption_column_height_m_agl=2000.0)))


def test_plume_service_base_timestamp_not_found() -> None:
    svc = PlumeService(
        volcano_svc=MagmaVolcanoService(client=MagmaClient(mode="mock")),
        weather_svc=WeatherService(mode="mock"),
    )
    with pytest.raises(PlumeValidationError):
        asyncio.run(
            svc.project(
                PlumeProjectRequest(
                    volcano_code="SMR",
                    eruption_column_height_m_agl=2000.0,
                    forecast_base_timestamp="2099-01-01T00:00:00+00:00",
                )
            )
        )


def test_plume_service_timestamp_validation_and_offset_matching() -> None:
    # Naive & invalid timestamp rejected at schema level
    with pytest.raises(ValidationError):
        PlumeProjectRequest(
            volcano_code="SMR",
            eruption_column_height_m_agl=2000.0,
            forecast_base_timestamp="2026-12-13T16:00:00",
        )
    with pytest.raises(ValidationError):
        PlumeProjectRequest(
            volcano_code="SMR",
            eruption_column_height_m_agl=2000.0,
            forecast_base_timestamp="not-a-timestamp",
        )

    # Different offset (+07:00 vs Z) representing same instant is accepted
    weather_svc = WeatherService(mode="mock")
    svc = PlumeService(
        volcano_svc=MagmaVolcanoService(client=MagmaClient(mode="mock")),
        weather_svc=weather_svc,
    )
    w = asyncio.run(
        weather_svc.get_weather_for_volcano(
            __import__("backend.schemas.weather", fromlist=["WeatherVolcanoRef"]).WeatherVolcanoRef(
                code="SMR", name="Semeru", latitude=-8.108, longitude=112.92
            )
        )
    )
    first_dt = datetime.fromisoformat(w.forecast[0].timestamp.replace("Z", "+00:00"))
    plus7_ts = first_dt.astimezone(__import__("datetime").timezone(__import__("datetime").timedelta(hours=7))).isoformat()

    res = asyncio.run(
        svc.project(
            PlumeProjectRequest(
                volcano_code="SMR",
                eruption_column_height_m_agl=2000.0,
                forecast_base_timestamp=plus7_ts,
            )
        )
    )
    assert len(res.projections) == 3
