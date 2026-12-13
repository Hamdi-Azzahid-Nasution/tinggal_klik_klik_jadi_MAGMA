import asyncio
import logging
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.magma import (
    MagmaAuthError,
    MagmaClient,
    MagmaConfigError,
    MagmaConnectionError,
    MagmaInvalidResponseError,
    MagmaRateLimitError,
    MagmaServerError,
    MagmaTimeoutError,
    parse_magma_expired_at,
)


def test_mock_authentication_succeeds() -> None:
    client = MagmaClient(mode="mock")
    token = asyncio.run(client.authenticate())
    assert token == "mock_token_for_testing"
    assert client.has_valid_token() is True
    status = client.get_status()
    assert status["mode"] == "mock"
    assert status["auth_status"] == "mock_active"


def test_live_authentication_succeeds_with_simulated_response(caplog: pytest.LogCaptureFixture) -> None:
    login_calls = 0
    future_exp = (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%d 00:00:00")

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal login_calls
        if request.url.path == "/api/login/stakeholder":
            login_calls += 1
            assert request.url.params["app_id"] == "real_app_id"
            assert request.url.params["secret_key"] == "real_secret_key"
            return httpx.Response(
                200,
                json={
                    "token": "live_jwt_token_xyz",
                    "type": "Bearer",
                    "days_remaining": 30,
                    "expired_at": future_exp,
                },
            )
        if request.url.path == "/api/v2/volcanoes":
            assert request.headers["Authorization"] == "Bearer live_jwt_token_xyz"
            return httpx.Response(200, json={"data": []})
        return httpx.Response(404)

    caplog.set_level(logging.INFO, logger="backend.services.magma")
    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="real_app_id",
        secret_key="real_secret_key",
        transport=httpx.MockTransport(handler),
    )

    token1 = asyncio.run(client.authenticate())
    token2 = asyncio.run(client.authenticate())
    res = asyncio.run(client.request("GET", "/api/v2/volcanoes"))

    assert token1 == "live_jwt_token_xyz"
    assert token2 == "live_jwt_token_xyz"
    assert res == {"data": []}
    assert login_calls == 1
    assert client.has_valid_token() is True
    assert client.get_status()["auth_status"] == "live_auth_succeeded"

    # Pastikan token dan kredensial tidak muncul pada log
    assert "real_app_id" not in caplog.text
    assert "real_secret_key" not in caplog.text
    assert "live_jwt_token_xyz" not in caplog.text


def test_token_expired_triggers_relogin() -> None:
    login_calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal login_calls
        login_calls += 1
        exp = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d 00:00:00")
        return httpx.Response(
            200,
            json={"token": f"token-{login_calls}", "type": "Bearer", "days_remaining": 1, "expired_at": exp},
        )

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )

    assert asyncio.run(client.authenticate()) == "token-1"
    client.token_manager._expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    assert client.has_valid_token() is False
    assert asyncio.run(client.authenticate()) == "token-2"
    assert login_calls == 2


def test_expiry_based_on_expired_at_utc() -> None:
    dt_date_only = parse_magma_expired_at("2027-01-12")
    assert dt_date_only == datetime(2027, 1, 13, 0, 0, 0, tzinfo=timezone.utc)

    dt_datetime = parse_magma_expired_at("2027-01-12 00:00:00")
    assert dt_datetime == datetime(2027, 1, 12, 0, 0, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("status_code", [401, 403])
def test_auth_errors_401_403_no_retry(status_code: int) -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status_code, json={"message": "Forbidden/Unauthorized"})

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(MagmaAuthError) as exc_info:
        asyncio.run(client.authenticate())
    assert exc_info.value.status_code == status_code
    assert calls == 1
    assert client.get_status()["auth_status"] == "live_auth_failed"


def test_rate_limit_429_and_retry_after() -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429, headers={"Retry-After": "3600"}, json={"message": "Too Many Requests"})

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(MagmaRateLimitError) as exc_info:
        asyncio.run(client.authenticate())
    assert exc_info.value.status_code == 429
    assert exc_info.value.retry_after == 3600
    assert calls == 1


def test_server_error_5xx() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(502, text="Bad Gateway")

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(MagmaServerError) as exc_info:
        asyncio.run(client.authenticate())
    assert exc_info.value.status_code == 502


def test_timeout_error() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(MagmaTimeoutError):
        asyncio.run(client.authenticate())


def test_connection_error() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(MagmaConnectionError):
        asyncio.run(client.authenticate())


def test_invalid_json_and_missing_token() -> None:
    def invalid_json(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>not json</html>")

    c1 = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(invalid_json),
    )
    with pytest.raises(MagmaInvalidResponseError):
        asyncio.run(c1.authenticate())

    def missing_token(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"type": "Bearer", "expired_at": "2027-01-12 00:00:00"})

    c2 = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(missing_token),
    )
    with pytest.raises(MagmaInvalidResponseError):
        asyncio.run(c2.authenticate())


def test_live_unconfigured_no_fallback_to_mock() -> None:
    client = MagmaClient(mode="live", base_url="", app_id="", secret_key="")
    assert client.get_status()["auth_status"] == "live_unconfigured"
    with pytest.raises(MagmaConfigError):
        asyncio.run(client.authenticate())
    assert client.has_valid_token() is False


def test_endpoints_health_swagger_and_magma_status_no_secrets() -> None:
    test_client = TestClient(app)

    health_res = test_client.get("/api/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "ok"

    docs_res = test_client.get("/docs")
    assert docs_res.status_code == 200

    openapi_res = test_client.get("/openapi.json")
    assert openapi_res.status_code == 200

    status_res = test_client.get("/api/magma/status")
    assert status_res.status_code == 200
    body = status_res.json()
    assert body["mode"] == "mock"
    assert body["auth_status"] == "mock_active"
    assert "token" not in body
    assert "secret_key" not in body
    assert "app_id" not in body


def test_concurrent_authentication_triggers_single_login() -> None:
    login_calls = 0
    future_exp = (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%d 00:00:00")

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal login_calls
        if request.url.path == "/api/login/stakeholder":
            login_calls += 1
            return httpx.Response(
                200,
                json={"token": "concurrent_token", "type": "Bearer", "days_remaining": 30, "expired_at": future_exp},
            )
        return httpx.Response(404)

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )

    async def run_concurrent() -> list[str]:
        return await asyncio.gather(
            client.authenticate(),
            client.authenticate(),
            client.authenticate(),
        )

    tokens = asyncio.run(run_concurrent())
    assert tokens == ["concurrent_token", "concurrent_token", "concurrent_token"]
    assert login_calls == 1


def test_parse_magma_expired_at_formats_and_timezone_behavior() -> None:
    assert parse_magma_expired_at("2027-01-12") == datetime(2027, 1, 13, 0, 0, 0, tzinfo=timezone.utc)
    # Naive datetime tanpa timezone saat ini diasumsikan UTC
    assert parse_magma_expired_at("2027-01-12 15:30:00") == datetime(2027, 1, 12, 15, 30, 0, tzinfo=timezone.utc)
    assert parse_magma_expired_at("2027-01-12T15:30:00Z") == datetime(2027, 1, 12, 15, 30, 0, tzinfo=timezone.utc)
    assert parse_magma_expired_at("2027-01-12T15:30:00+07:00") == datetime(2027, 1, 12, 8, 30, 0, tzinfo=timezone.utc)


def test_token_manager_buffer_boundaries_with_frozen_clock() -> None:
    from backend.services.magma.token_manager import MagmaTokenManager

    manager = MagmaTokenManager()
    assert manager.get_token_status() == "missing"

    exp_dt = manager.set_token("tok", "2027-01-12T12:00:00Z")
    assert exp_dt == datetime(2027, 1, 12, 12, 0, 0, tzinfo=timezone.utc)

    # 31 detik sebelum expiry (di luar buffer 30 detik) -> valid
    before_buffer = datetime(2027, 1, 12, 11, 59, 29, tzinfo=timezone.utc)
    assert manager.get_token_status(now=before_buffer) == "valid"
    assert manager.has_valid_token(now=before_buffer) is True
    assert manager.get_token(now=before_buffer) == "tok"

    # Tepat pada batas buffer (30 detik sebelum expiry) -> expired
    at_buffer = datetime(2027, 1, 12, 11, 59, 30, tzinfo=timezone.utc)
    assert manager.get_token_status(now=at_buffer) == "expired"
    assert manager.has_valid_token(now=at_buffer) is False
    assert manager.get_token(now=at_buffer) is None

    # Di dalam buffer (10 detik sebelum expiry) -> expired
    within_buffer = datetime(2027, 1, 12, 11, 59, 50, tzinfo=timezone.utc)
    assert manager.get_token_status(now=within_buffer) == "expired"
    assert manager.has_valid_token(now=within_buffer) is False

    # Setelah waktu expiry -> expired
    after_expiry = datetime(2027, 1, 12, 12, 0, 5, tzinfo=timezone.utc)
    assert manager.get_token_status(now=after_expiry) == "expired"
    assert manager.has_valid_token(now=after_expiry) is False

    # Token ada tetapi expiration tidak tersedia -> unavailable (bukan expired)
    manager._expires_at = None
    assert manager.get_token_status(now=before_buffer) == "unavailable"
    assert manager.has_valid_token(now=before_buffer) is False


def test_magma_status_token_state_consistency(monkeypatch: pytest.MonkeyPatch) -> None:
    import backend.services.magma.token_manager as tm_mod

    frozen_now = datetime(2027, 1, 12, 11, 0, 0, tzinfo=timezone.utc)

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):  # type: ignore[override]
            return frozen_now if tz is None else frozen_now.astimezone(tz)

    monkeypatch.setattr(tm_mod, "datetime", FrozenDatetime)

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "token": "tok_valid",
                "type": "Bearer",
                "days_remaining": 1,
                "expired_at": "2027-01-12T12:00:00Z",
            },
        )

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )

    # 1. Authentication never attempted
    s_init = client.get_status()
    assert s_init["auth_status"] == "live_ready"
    assert s_init["last_auth_status"] == "not_attempted"
    assert s_init["token_status"] == "missing"
    assert s_init["has_valid_token"] is False
    assert s_init["token_expires_at"] is None

    # 2. Last auth succeeded + token valid
    asyncio.run(client.authenticate())
    s_valid = client.get_status()
    assert s_valid["auth_status"] == "live_auth_succeeded"
    assert s_valid["last_auth_status"] == "succeeded"
    assert s_valid["token_status"] == "valid"
    assert s_valid["has_valid_token"] is True
    assert s_valid["token_expires_at"] == datetime(2027, 1, 12, 12, 0, 0, tzinfo=timezone.utc)

    # 3. Last auth succeeded + token expired -> auth_status TIDAK boleh live_auth_succeeded, token_expires_at tetap tampil
    frozen_now = datetime(2027, 1, 12, 12, 5, 0, tzinfo=timezone.utc)
    s_expired = client.get_status()
    assert s_expired["auth_status"] == "live_token_expired"
    assert s_expired["last_auth_status"] == "succeeded"
    assert s_expired["token_status"] == "expired"
    assert s_expired["has_valid_token"] is False
    assert s_expired["token_expires_at"] == datetime(2027, 1, 12, 12, 0, 0, tzinfo=timezone.utc)

    # 4. Last auth succeeded + token missing
    client.token_manager.clear()
    s_missing = client.get_status()
    assert s_missing["auth_status"] == "live_ready"
    assert s_missing["last_auth_status"] == "succeeded"
    assert s_missing["token_status"] == "missing"
    assert s_missing["has_valid_token"] is False
    assert s_missing["token_expires_at"] is None

    # 5. clear_token resets session auth status
    frozen_now = datetime(2027, 1, 12, 11, 0, 0, tzinfo=timezone.utc)
    asyncio.run(client.authenticate())
    assert client.get_status()["last_auth_status"] == "succeeded"
    client.clear_token()
    s_cleared = client.get_status()
    assert s_cleared["auth_status"] == "live_ready"
    assert s_cleared["last_auth_status"] == "not_attempted"
    assert s_cleared["token_status"] == "missing"
    assert s_cleared["has_valid_token"] is False
    assert s_cleared["token_expires_at"] is None


def test_magma_status_endpoint_shows_expired_token_details(monkeypatch: pytest.MonkeyPatch) -> None:
    import backend.api.magma as magma_api_mod

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
    )
    client.token_manager.set_token("tok_old", "2020-01-01T00:00:00Z")
    client._last_auth_status = "succeeded"
    monkeypatch.setattr(magma_api_mod, "magma_client", client)

    test_client = TestClient(app)
    res = test_client.get("/api/magma/status")
    assert res.status_code == 200
    body = res.json()
    assert body["auth_status"] == "live_token_expired"
    assert body["last_auth_status"] == "succeeded"
    assert body["token_status"] == "expired"
    assert body["has_valid_token"] is False
    assert body["token_expires_at"] == "2020-01-01T00:00:00Z"
    assert "token" not in body


def test_expired_login_response_rejected_and_not_used_for_request(monkeypatch: pytest.MonkeyPatch) -> None:
    import backend.services.magma.token_manager as tm_mod

    frozen_now = datetime(2027, 1, 12, 12, 0, 0, tzinfo=timezone.utc)

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):  # type: ignore[override]
            return frozen_now if tz is None else frozen_now.astimezone(tz)

    monkeypatch.setattr(tm_mod, "datetime", FrozenDatetime)

    login_calls = 0
    data_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal login_calls, data_calls
        if request.url.path == "/api/login/stakeholder":
            login_calls += 1
            # Sudah melewati buffer (hanya sisa 15 detik)
            return httpx.Response(
                200,
                json={
                    "token": "already_expired_tok",
                    "type": "Bearer",
                    "days_remaining": 0,
                    "expired_at": "2027-01-12T12:00:15Z",
                },
            )
        data_calls += 1
        return httpx.Response(200, json=[])

    client = MagmaClient(
        mode="live",
        base_url="https://magma.example.com",
        app_id="app",
        secret_key="sec",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(MagmaInvalidResponseError):
        asyncio.run(client.request("GET", "/api/v2/volcano/list"))

    assert login_calls == 1
    assert data_calls == 0
    assert client.has_valid_token() is False
    status = client.get_status()
    assert status["auth_status"] == "live_auth_failed"
    assert status["last_auth_status"] == "failed"
    assert status["token_status"] == "missing"
