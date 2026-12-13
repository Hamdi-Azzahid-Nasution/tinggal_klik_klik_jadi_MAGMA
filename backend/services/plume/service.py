import math
from datetime import datetime, timezone
from typing import Literal

from backend.schemas.plume import (
    PlumeInput,
    PlumeInputSummary,
    PlumeProjectRequest,
    PlumeProjectResponse,
    PlumeVolcanoInfo,
    PlumeWeatherMetadata,
)
from backend.schemas.weather import WeatherVolcanoRef
from backend.services.magma.volcano import MagmaVolcanoService, volcano_service as default_volcano_service
from backend.services.plume.engine import project_plume
from backend.services.plume.exceptions import (
    PlumeDataUnavailableError,
    PlumeValidationError,
    PlumeVolcanoNotFoundError,
)
from backend.services.weather.service import WeatherService, weather_service as default_weather_service


class PlumeService:
    """Orchestration layer untuk menggabungkan VolcanoService, WeatherService, dan Plume Engine."""

    def __init__(
        self,
        volcano_svc: MagmaVolcanoService | None = None,
        weather_svc: WeatherService | None = None,
    ) -> None:
        self._volcano_svc = volcano_svc or default_volcano_service
        self._weather_svc = weather_svc or default_weather_service

    async def project(self, req: PlumeProjectRequest) -> PlumeProjectResponse:
        # 1. Ambil daftar gunung berapi dari VolcanoService (tanpa fallback diam-diam ke mock)
        volcano_list = await self._volcano_svc.get_volcano_list()
        if volcano_list.source_mode == "live":
            volcano_source_mode: Literal["magma_live", "magma_mock", "magma_snapshot", "local_reference"] = "magma_live"
        elif volcano_list.source_mode == "mock":
            volcano_source_mode = "magma_mock"
        elif volcano_list.source_mode == "snapshot":
            volcano_source_mode = "magma_snapshot"
        elif volcano_list.source_mode == "local_reference":
            volcano_source_mode = "local_reference"
        else:
            raise PlumeValidationError(f"Unsupported volcano source_mode: '{volcano_list.source_mode}'")

        target = next(
            (v for v in volcano_list.items if v.ga_code.upper() == req.volcano_code.upper()),
            None,
        )
        if target is None:
            raise PlumeVolcanoNotFoundError(f"Volcano '{req.volcano_code}' not found")

        # 2. Validasi koordinat dan elevasi gunung
        lat = target.ga_lat_gapi
        lon = target.ga_lon_gapi
        elev = target.ga_elev_gapi
        if lat is None or lon is None or not math.isfinite(lat) or not math.isfinite(lon):
            raise PlumeDataUnavailableError(f"Volcano '{target.ga_code}' coordinates are unavailable or invalid")
        if lat < -90.0 or lat > 90.0 or lon < -180.0 or lon > 180.0:
            raise PlumeValidationError(f"Volcano '{target.ga_code}' coordinates out of range: ({lat}, {lon})")
        if elev is None or not math.isfinite(elev):
            raise PlumeDataUnavailableError(f"Volcano '{target.ga_code}' elevation is unavailable")
        if elev < 0.0:
            raise PlumeValidationError(f"Volcano '{target.ga_code}' elevation cannot be negative: {elev}")

        # 3. Ambil weather forecast dari WeatherService
        volcano_ref = WeatherVolcanoRef(
            code=target.ga_code,
            name=target.ga_nama_gapi,
            latitude=lat,
            longitude=lon,
        )
        weather = await self._weather_svc.get_weather_for_volcano(
            volcano_ref,
            volcano_source_mode=volcano_source_mode,
        )

        if not weather.forecast:
            raise PlumeDataUnavailableError(f"Weather forecast is empty for volcano '{target.ga_code}'")

        if req.forecast_base_timestamp is not None:
            try:
                req_dt = datetime.fromisoformat(req.forecast_base_timestamp.strip().replace("Z", "+00:00"))
                if req_dt.tzinfo is None or req_dt.utcoffset() is None:
                    raise PlumeValidationError(
                        f"forecast_base_timestamp must be timezone-aware: '{req.forecast_base_timestamp}'"
                    )
                req_utc = req_dt.astimezone(timezone.utc)
            except ValueError as exc:
                raise PlumeValidationError(
                    f"Invalid ISO-8601 forecast_base_timestamp: '{req.forecast_base_timestamp}'"
                ) from exc

            matched_slot = None
            for slot in weather.forecast:
                try:
                    slot_dt = datetime.fromisoformat(slot.timestamp.strip().replace("Z", "+00:00"))
                    if slot_dt.tzinfo is not None and slot_dt.utcoffset() is not None:
                        if slot_dt.astimezone(timezone.utc) == req_utc:
                            matched_slot = slot
                            break
                except ValueError:
                    continue

            if matched_slot is None:
                raise PlumeValidationError(
                    f"forecast_base_timestamp '{req.forecast_base_timestamp}' does not match any available forecast slot"
                )
            base_ts = req.forecast_base_timestamp
        else:
            base_ts = weather.forecast[0].timestamp

        # 4. Susun PlumeInput dan panggil project_plume() dari P2.2.2
        plume_inp = PlumeInput(
            volcano_code=target.ga_code,
            source_latitude=lat,
            source_longitude=lon,
            volcano_elevation_m=float(elev),
            eruption_column_height_m_agl=req.eruption_column_height_m_agl,
            weather_forecast=weather.forecast,
            forecast_base_timestamp=base_ts,
            forecast_horizons_hours=req.forecast_horizons_hours,
        )
        result = project_plume(plume_inp)

        return PlumeProjectResponse(
            volcano=PlumeVolcanoInfo(
                code=target.ga_code,
                name=target.ga_nama_gapi,
                latitude=lat,
                longitude=lon,
                elevation_m=float(elev),
                source_mode=volcano_list.source_mode,
            ),
            plume_input=PlumeInputSummary(
                eruption_column_height_m_agl=result.eruption_column_height_m_agl,
                plume_altitude_m_asl=result.plume_altitude_m_asl,
                pressure_level_hpa=result.pressure_level_hpa,
            ),
            weather_metadata=PlumeWeatherMetadata(
                weather_source_mode=weather.source_mode,
                forecast_base_timestamp=base_ts,
                timezone=weather.timezone,
            ),
            projections=result.projections,
            model_metadata=result.model_metadata,
        )


plume_service = PlumeService()
