from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from backend.config import settings
from backend.schemas.volcano import (
    VolcanoItemSchema,
    VolcanoListResponse,
    VolcanoStatusDateGroupSchema,
    VolcanoStatusDateResponse,
    VolcanoStatusGroupSchema,
    VolcanoStatusResponse,
)
from backend.services.magma.client import MagmaClient, magma_client
from backend.services.magma.exceptions import MagmaAPIError, MagmaInvalidResponseError

logger = logging.getLogger("backend.services.magma")

_MOCK_VOLCANOES: list[dict[str, Any]] = [
    {
        "ga_code": "SMR",
        "smithsonian_id": 263300,
        "ga_nama_gapi": "Semeru",
        "ga_kab_gapi": "Malang, Lumajang, Probolinggo, Pasuruan",
        "ga_prov_gapi": "Jawa Timur",
        "ga_koter_gapi": "Malang, Lumajang, Probolinggo, Pasuruan",
        "ga_elev_gapi": 3676,
        "ga_lon_gapi": 112.92,
        "ga_lat_gapi": -8.108,
        "ga_status": 3,
        "has_vona": True,
        "url": "https://vsi.esdm.go.id/data/api/v2/volcano/var/SMR",
        "since": {"date": "2026-07-15", "timezone_type": 7, "timezone": "Asia/Jakarta"},
    },
    {
        "ga_code": "BRO",
        "smithsonian_id": 263310,
        "ga_nama_gapi": "Bromo",
        "ga_kab_gapi": "KOTA PROBOLINGGO",
        "ga_prov_gapi": "Jawa Timur",
        "ga_koter_gapi": "KOTA PROBOLINGGO",
        "ga_elev_gapi": 2329,
        "ga_lon_gapi": 112.95,
        "ga_lat_gapi": -7.942,
        "ga_status": 2,
        "has_vona": False,
        "url": "https://vsi.esdm.go.id/data/api/v2/volcano/var/BRO",
        "since": {"date": "2026-07-14", "timezone_type": 7, "timezone": "Asia/Jakarta"},
    },
    {
        "ga_code": "RAU",
        "smithsonian_id": 263340,
        "ga_nama_gapi": "Raung",
        "ga_kab_gapi": "Banyuwangi, Bondowoso",
        "ga_prov_gapi": "Jawa Timur",
        "ga_koter_gapi": "Banyuwangi, Bondowoso",
        "ga_elev_gapi": 3332,
        "ga_lon_gapi": 114.042,
        "ga_lat_gapi": -8.125,
        "ga_status": 2,
        "has_vona": False,
        "url": "https://vsi.esdm.go.id/data/api/v2/volcano/var/RAU",
        "since": {"date": "2026-07-14", "timezone_type": 7, "timezone": "Asia/Jakarta"},
    },
    {
        "ga_code": "KLD",
        "smithsonian_id": 263280,
        "ga_nama_gapi": "Kelud",
        "ga_kab_gapi": "Kediri",
        "ga_prov_gapi": "Jawa Timur",
        "ga_koter_gapi": "Kediri",
        "ga_elev_gapi": 1731,
        "ga_lon_gapi": 112.308,
        "ga_lat_gapi": -7.93,
        "ga_status": 1,
        "has_vona": False,
        "url": "https://vsi.esdm.go.id/data/api/v2/volcano/var/KLD",
        "since": {"date": "2026-07-14", "timezone_type": 7, "timezone": "Asia/Jakarta"},
    },
]


class MagmaVolcanoService:
    """Service untuk mengambil data gunung api dan status aktivitas dari MAGMA Open API v2."""

    def __init__(
        self,
        client: MagmaClient | None = None,
        fallback_mode: Literal["none", "snapshot"] | None = None,
        snapshot_path: Path | str | None = None,
    ) -> None:
        self._client = client or magma_client
        self._fallback_mode_override = fallback_mode
        self._snapshot_path_override = Path(snapshot_path) if snapshot_path is not None else None

    @property
    def fallback_mode(self) -> Literal["none", "snapshot"]:
        return self._fallback_mode_override if self._fallback_mode_override is not None else settings.magma_fallback_mode

    @property
    def snapshot_path(self) -> Path:
        return self._snapshot_path_override if self._snapshot_path_override is not None else Path(settings.magma_snapshot_path)

    def _load_snapshot_volcano_list(self, served_at: datetime) -> VolcanoListResponse:
        path = self.snapshot_path
        if not path.exists():
            raise MagmaInvalidResponseError(f"Offline volcano snapshot file not found: {path}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise MagmaInvalidResponseError(f"Invalid offline volcano snapshot JSON: {exc}") from exc

        if not isinstance(raw, dict):
            raise MagmaInvalidResponseError("Offline volcano snapshot must be a JSON object")

        raw_items = raw.get("items")
        raw_fetched_at = raw.get("fetched_at")
        raw_count = raw.get("count")
        if not isinstance(raw_items, list) or len(raw_items) == 0:
            raise MagmaInvalidResponseError("Offline volcano snapshot items are missing or empty")
        if not isinstance(raw_fetched_at, str) or not raw_fetched_at.strip():
            raise MagmaInvalidResponseError("Offline volcano snapshot missing original fetched_at")
        if raw_count is not None and raw_count != len(raw_items):
            raise MagmaInvalidResponseError("Offline volcano snapshot count does not match items length")

        try:
            original_fetched_at = datetime.fromisoformat(raw_fetched_at.replace("Z", "+00:00"))
            if original_fetched_at.tzinfo is None:
                original_fetched_at = original_fetched_at.replace(tzinfo=timezone.utc)
            items = [VolcanoItemSchema.model_validate(item) for item in raw_items]
        except (ValueError, ValidationError) as exc:
            raise MagmaInvalidResponseError(f"Invalid offline volcano snapshot schema: {exc}") from exc

        return VolcanoListResponse(
            source_mode="snapshot",
            source="magma_snapshot",
            original_source=str(raw.get("source") or "magma_open_api_v2"),
            fetched_at=original_fetched_at,
            served_at=served_at,
            is_stale=True,
            count=len(items),
            items=items,
        )

    async def get_volcano_list(self) -> VolcanoListResponse:
        now = datetime.now(timezone.utc)
        if self._client.mode == "mock":
            items = [VolcanoItemSchema.model_validate(item) for item in _MOCK_VOLCANOES]
            return VolcanoListResponse(
                source_mode="mock",
                source="mock_magma_volcano_provider",
                fetched_at=now,
                served_at=now,
                is_stale=False,
                count=len(items),
                items=items,
            )

        if self._client.mode == "snapshot":
            return self._load_snapshot_volcano_list(served_at=now)

        try:
            raw = await self._client.request("GET", "/api/v2/volcano/list")
            if not isinstance(raw, list):
                raise MagmaInvalidResponseError("Expected JSON array from /api/v2/volcano/list")

            try:
                items = [VolcanoItemSchema.model_validate(item) for item in raw]
            except ValidationError as exc:
                raise MagmaInvalidResponseError(f"Invalid volcano list schema: {exc}") from exc

            return VolcanoListResponse(
                source_mode="live",
                source="magma_open_api_v2",
                original_source="magma_open_api_v2",
                fetched_at=now,
                served_at=now,
                is_stale=False,
                count=len(items),
                items=items,
            )
        except MagmaAPIError as exc:
            if self.fallback_mode == "snapshot":
                logger.warning(
                    "MAGMA live volcano list failed (%s); falling back to offline snapshot",
                    type(exc).__name__,
                )
                return self._load_snapshot_volcano_list(served_at=now)
            raise

    async def get_volcano_status(self) -> VolcanoStatusResponse:
        now = datetime.now(timezone.utc)
        if self._client.mode == "mock":
            latest = [
                VolcanoStatusGroupSchema(level=1, status="Level I (Normal)", jumlah=1, daftar_gunungapi=["Kelud"]),
                VolcanoStatusGroupSchema(level=2, status="Level II (Waspada)", jumlah=2, daftar_gunungapi=["Bromo", "Raung"]),
                VolcanoStatusGroupSchema(level=3, status="Level III (Siaga)", jumlah=1, daftar_gunungapi=["Semeru"]),
                VolcanoStatusGroupSchema(level=4, status="Level IV (Awas)", jumlah=0, daftar_gunungapi=[]),
            ]
            return VolcanoStatusResponse(
                source_mode="mock",
                source="mock_magma_volcano_provider",
                fetched_at=now,
                url="mock://magma/volcano/status",
                latest=latest,
            )

        raw = await self._client.request("GET", "/api/v2/volcano/list/status")
        if not isinstance(raw, dict) or not isinstance(raw.get("latest"), list):
            raise MagmaInvalidResponseError("Invalid response structure from /api/v2/volcano/list/status")

        try:
            latest = [VolcanoStatusGroupSchema.model_validate(g) for g in raw["latest"]]
        except ValidationError as exc:
            raise MagmaInvalidResponseError(f"Invalid volcano status schema: {exc}") from exc

        return VolcanoStatusResponse(
            source_mode="live",
            source="magma_open_api_v2",
            fetched_at=now,
            url=raw.get("url"),
            latest=latest,
        )

    async def get_volcano_status_date(self) -> VolcanoStatusDateResponse:
        now = datetime.now(timezone.utc)
        if self._client.mode == "mock":
            latest = [
                VolcanoStatusDateGroupSchema(
                    level=1,
                    status="Level I (Normal)",
                    jumlah=1,
                    daftar_gunungapi=[{"name": "Kelud", "date": "2026-07-14"}],
                ),
                VolcanoStatusDateGroupSchema(
                    level=2,
                    status="Level II (Waspada)",
                    jumlah=2,
                    daftar_gunungapi=[
                        {"name": "Bromo", "date": "2026-07-14"},
                        {"name": "Raung", "date": "2026-07-14"},
                    ],
                ),
                VolcanoStatusDateGroupSchema(
                    level=3,
                    status="Level III (Siaga)",
                    jumlah=1,
                    daftar_gunungapi=[{"name": "Semeru", "date": "2026-07-15"}],
                ),
                VolcanoStatusDateGroupSchema(
                    level=4,
                    status="Level IV (Awas)",
                    jumlah=0,
                    daftar_gunungapi=[],
                ),
            ]
            return VolcanoStatusDateResponse(
                source_mode="mock",
                source="mock_magma_volcano_provider",
                fetched_at=now,
                url="mock://magma/volcano/status-date",
                latest=latest,
            )

        raw = await self._client.request("GET", "/api/v2/volcano/list/status-date")
        if not isinstance(raw, dict) or not isinstance(raw.get("latest"), list):
            raise MagmaInvalidResponseError("Invalid response structure from /api/v2/volcano/list/status-date")

        try:
            latest = [VolcanoStatusDateGroupSchema.model_validate(g) for g in raw["latest"]]
        except ValidationError as exc:
            raise MagmaInvalidResponseError(f"Invalid volcano status-date schema: {exc}") from exc

        return VolcanoStatusDateResponse(
            source_mode="live",
            source="magma_open_api_v2",
            fetched_at=now,
            url=raw.get("url"),
            latest=latest,
        )


volcano_service = MagmaVolcanoService()
