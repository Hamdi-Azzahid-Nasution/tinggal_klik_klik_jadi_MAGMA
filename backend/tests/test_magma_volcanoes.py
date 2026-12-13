import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.magma.client import MagmaClient
from backend.services.magma.exceptions import (
    MagmaAuthError,
    MagmaConfigError,
    MagmaConnectionError,
    MagmaInvalidResponseError,
    MagmaRateLimitError,
    MagmaServerError,
    MagmaTimeoutError,
)
from backend.services.magma.volcano import MagmaVolcanoService


def _future_exp() -> str:
    return (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%d 00:00:00")


def test_volcano_endpoints_mock_mode() -> None:
    client = TestClient(app)

    r_list = client.get("/api/volcanoes")
    assert r_list.status_code == 200
    body_list = r_list.json()
    assert body_list["source_mode"] == "mock"
    assert body_list["count"] == len(body_list["items"])
    assert any(v["ga_code"] == "SMR" for v in body_list["items"])

    r_status = client.get("/api/volcanoes/status")
    assert r_status.status_code == 200
    body_status = r_status.json()
    assert body_status["source_mode"] == "mock"
    assert len(body_status["latest"]) == 4

    r_date = client.get("/api/volcanoes/status-date")
    assert r_date.status_code == 200
    body_date = r_date.json()
    assert body_date["source_mode"] == "mock"
    assert len(body_date["latest"]) == 4


def test_live_volcano_list_direct_array_nullable_and_levels() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/login/stakeholder":
            return httpx.Response(
                200,
                json={"token": "tok_live", "type": "Bearer", "days_remaining": 30, "expired_at": _future_exp()},
            )
        if request.url.path == "/api/v2/volcano/list":
            assert request.headers["Authorization"] == "Bearer tok_live"
            return httpx.Response(
                200,
                json=[
                    {
                        "ga_code": "DIE",
                        "smithsonian_id": 263200,
                        "ga_nama_gapi": "Dieng",
                        "ga_kab_gapi": None,
                        "ga_prov_gapi": "Jawa Tengah",
                        "ga_koter_gapi": None,
                        "ga_elev_gapi": 2565,
                        "ga_lon_gapi": 109.92,
                        "ga_lat_gapi": -7.2,
                        "ga_status": 1,
                        "has_vona": False,
                        "url": "https://vsi.esdm.go.id/data/api/v2/volcano/var/DIE",
                        "since": None,
                    },
                    {
                        "ga_code": "SMR",
                        "smithsonian_id": None,
                        "ga_nama_gapi": "Semeru",
                        "ga_kab_gapi": "Lumajang",
                        "ga_prov_gapi": "Jawa Timur",
                        "ga_koter_gapi": "Lumajang",
                        "ga_elev_gapi": 3676,
                        "ga_lon_gapi": 112.92,
                        "ga_lat_gapi": -8.108,
                        "ga_status": 4,
                        "has_vona": True,
                        "url": None,
                        "since": {"date": "2026-07-15", "timezone_type": 7, "timezone": "Asia/Jakarta"},
                    },
                ],
            )
        return httpx.Response(404)

    magma = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    svc = MagmaVolcanoService(client=magma)
    res = asyncio.run(svc.get_volcano_list())

    assert res.source_mode == "live"
    assert res.count == 2
    assert res.items[0].ga_kab_gapi is None
    assert res.items[0].ga_status == 1
    assert res.items[1].ga_status == 4


def test_live_volcano_status_and_status_date() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/login/stakeholder":
            return httpx.Response(
                200,
                json={"token": "tok_live", "type": "Bearer", "days_remaining": 30, "expired_at": _future_exp()},
            )
        if request.url.path == "/api/v2/volcano/list/status":
            return httpx.Response(
                200,
                json={
                    "url": "https://vsi.esdm.go.id",
                    "latest": [{"level": 3, "status": "Level III (Siaga)", "jumlah": 1, "daftar_gunungapi": ["Semeru"]}],
                },
            )
        if request.url.path == "/api/v2/volcano/list/status-date":
            return httpx.Response(
                200,
                json={
                    "url": "https://vsi.esdm.go.id",
                    "latest": [
                        {
                            "level": 3,
                            "status": "Level III (Siaga)",
                            "jumlah": 1,
                            "daftar_gunungapi": [{"name": "Semeru", "date": "2026-07-15"}],
                        }
                    ],
                },
            )
        return httpx.Response(404)

    magma = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    svc = MagmaVolcanoService(client=magma)

    s1 = asyncio.run(svc.get_volcano_status())
    assert s1.source_mode == "live"
    assert s1.latest[0].daftar_gunungapi == ["Semeru"]

    s2 = asyncio.run(svc.get_volcano_status_date())
    assert s2.source_mode == "live"
    assert s2.latest[0].daftar_gunungapi[0].date == "2026-07-15"


@pytest.mark.parametrize("status_code", [401, 403])
def test_live_volcano_auth_errors_no_fallback(status_code: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/login/stakeholder":
            return httpx.Response(
                200,
                json={"token": "tok_live", "type": "Bearer", "days_remaining": 30, "expired_at": _future_exp()},
            )
        return httpx.Response(status_code, json={"message": "Unauthorized"})

    magma = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    svc = MagmaVolcanoService(client=magma)
    with pytest.raises(MagmaAuthError):
        asyncio.run(svc.get_volcano_list())


def test_live_volcano_429_retry_after() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/login/stakeholder":
            return httpx.Response(
                200,
                json={"token": "tok_live", "type": "Bearer", "days_remaining": 30, "expired_at": _future_exp()},
            )
        return httpx.Response(429, headers={"Retry-After": "90"})

    magma = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    svc = MagmaVolcanoService(client=magma)
    with pytest.raises(MagmaRateLimitError) as exc_info:
        asyncio.run(svc.get_volcano_list())
    assert exc_info.value.retry_after == 90


def test_live_volcano_5xx_timeout_connection_invalid_json_and_schema_error() -> None:
    def make_svc(volcano_handler) -> MagmaVolcanoService:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/login/stakeholder":
                return httpx.Response(
                    200,
                    json={"token": "tok_live", "type": "Bearer", "days_remaining": 30, "expired_at": _future_exp()},
                )
            return volcano_handler(request)

        return MagmaVolcanoService(
            client=MagmaClient(
                mode="live",
                base_url="https://magma.example.com",
                app_id="app",
                secret_key="sec",
                transport=httpx.MockTransport(handler),
            )
        )

    with pytest.raises(MagmaServerError):
        asyncio.run(make_svc(lambda _: httpx.Response(503)).get_volcano_list())

    def raise_timeout(_):
        raise httpx.ReadTimeout("timeout")

    with pytest.raises(MagmaTimeoutError):
        asyncio.run(make_svc(raise_timeout).get_volcano_list())

    def raise_conn(_):
        raise httpx.ConnectError("conn err")

    with pytest.raises(MagmaConnectionError):
        asyncio.run(make_svc(raise_conn).get_volcano_list())

    with pytest.raises(MagmaInvalidResponseError):
        asyncio.run(make_svc(lambda _: httpx.Response(200, text="not-json")).get_volcano_list())

    with pytest.raises(MagmaInvalidResponseError):
        asyncio.run(make_svc(lambda _: httpx.Response(200, json=[{"ga_code": "SMR"}])).get_volcano_list())


def test_live_unconfigured_no_fallback_to_mock() -> None:
    magma = MagmaClient(mode="live", base_url="", app_id="", secret_key="")
    svc = MagmaVolcanoService(client=magma)
    with pytest.raises(MagmaConfigError):
        asyncio.run(svc.get_volcano_list())
