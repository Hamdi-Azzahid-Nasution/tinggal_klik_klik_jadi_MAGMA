import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.main import app
from backend.schemas.plume import PlumeImpactRequest
from backend.services.magma.client import MagmaClient
from backend.services.magma.exceptions import MagmaAuthError, MagmaInvalidResponseError
from backend.services.magma.volcano import MagmaVolcanoService
from backend.services.plume.impact_service import PlumeImpactService
from backend.services.plume.service import PlumeService
from backend.services.weather.service import WeatherService

SNAPSHOT_PATH = Path(__file__).resolve().parents[1] / "data" / "snapshots" / "magma_volcanoes_20261213.json"
PROVENANCE_PATH = Path(__file__).resolve().parents[1] / "data" / "snapshots" / "magma_volcanoes_20261213.meta.json"


def test_snapshot_file_and_provenance_valid_69_items() -> None:
    assert SNAPSHOT_PATH.exists()
    assert PROVENANCE_PATH.exists()

    raw = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    meta = json.loads(PROVENANCE_PATH.read_text(encoding="utf-8"))

    assert raw["source_mode"] == "live"
    assert raw["source"] == "magma_open_api_v2"
    assert raw["fetched_at"] == "2026-12-13T12:19:53.118920Z"
    assert raw["count"] == 69
    assert len(raw["items"]) == 69
    assert meta["record_count"] == 69
    assert meta["original_fetched_at"] == "2026-12-13T12:19:53.118920Z"

    jatim = [it for it in raw["items"] if "jawa timur" in (it.get("ga_prov_gapi") or "").lower()]
    assert len(jatim) == 7
    assert any(it["ga_code"] == "SMR" and it["ga_nama_gapi"] == "Semeru" for it in jatim)


def test_live_failure_with_snapshot_fallback_enabled_returns_snapshot() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"message": "Forbidden"})

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    svc = MagmaVolcanoService(client=client, fallback_mode="snapshot", snapshot_path=SNAPSHOT_PATH)
    res = asyncio.run(svc.get_volcano_list())

    assert res.source_mode == "snapshot"
    assert res.source == "magma_snapshot"
    assert res.original_source == "magma_open_api_v2"
    assert res.fetched_at == datetime(2026, 12, 13, 12, 19, 53, 118920, tzinfo=timezone.utc)
    assert res.served_at is not None
    assert res.is_stale is True
    assert res.count == 69
    assert len(res.items) == 69
    jatim = [it for it in res.items if "jawa timur" in (it.ga_prov_gapi or "").lower()]
    assert len(jatim) == 7


def test_live_failure_without_fallback_raises_error_no_silent_fallback() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"message": "Forbidden"})

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    svc = MagmaVolcanoService(client=client, fallback_mode="none", snapshot_path=SNAPSHOT_PATH)
    with pytest.raises(MagmaAuthError):
        asyncio.run(svc.get_volcano_list())


def test_corrupted_or_missing_snapshot_raises_clear_error(tmp_path: Path) -> None:
    client = MagmaClient(mode="snapshot")

    missing_svc = MagmaVolcanoService(client=client, snapshot_path=tmp_path / "missing.json")
    with pytest.raises(MagmaInvalidResponseError):
        asyncio.run(missing_svc.get_volcano_list())

    bad_file = tmp_path / "corrupt.json"
    bad_file.write_text("{not valid json", encoding="utf-8")
    corrupt_svc = MagmaVolcanoService(client=client, snapshot_path=bad_file)
    with pytest.raises(MagmaInvalidResponseError):
        asyncio.run(corrupt_svc.get_volcano_list())


def test_plume_impact_runs_end_to_end_with_offline_snapshot() -> None:
    magma_snap_client = MagmaClient(mode="snapshot")
    volcano_svc = MagmaVolcanoService(client=magma_snap_client, snapshot_path=SNAPSHOT_PATH)
    weather_svc = WeatherService(mode="mock")
    plume_svc = PlumeService(volcano_svc=volcano_svc, weather_svc=weather_svc)
    impact_svc = PlumeImpactService(plume_svc=plume_svc)

    res = asyncio.run(
        impact_svc.analyze(
            PlumeImpactRequest(
                volcano_code="SMR",
                eruption_column_height_m_agl=4000.0,
                corridor_half_width_m=5000.0,
                include_districts=False,
            )
        )
    )

    assert res.plume.volcano.code == "SMR"
    assert res.plume.volcano.source_mode == "snapshot"
    assert res.plume.weather_metadata.weather_source_mode == "mock"
    assert res.geometry.corridor_generated is True
    assert res.gis_analysis.status == "completed"
    assert len(res.gis_analysis.results) == 3


def test_volcanoes_endpoint_snapshot_mode_via_testclient(monkeypatch: pytest.MonkeyPatch) -> None:
    import backend.api.volcanoes as volcanoes_api
    from backend.services.magma import volcano as volcano_mod

    snap_client = MagmaClient(mode="snapshot")
    snap_svc = MagmaVolcanoService(client=snap_client, snapshot_path=SNAPSHOT_PATH)
    monkeypatch.setattr(volcano_mod, "volcano_service", snap_svc)
    monkeypatch.setattr(volcanoes_api, "volcano_service", snap_svc)

    client = TestClient(app)
    res = client.get("/api/volcanoes")
    assert res.status_code == 200
    body = res.json()
    assert body["source_mode"] == "snapshot"
    assert body["source"] == "magma_snapshot"
    assert body["original_source"] == "magma_open_api_v2"
    assert body["fetched_at"] == "2026-12-13T12:19:53.118920Z"
    assert body["is_stale"] is True
    assert body["count"] == 69
