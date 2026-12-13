import logging
from typing import Any, Literal

import httpx

from backend.config import settings
from backend.services.magma.auth import LiveMagmaAuthClient, MockMagmaAuthProvider, _parse_retry_after
from backend.services.magma.exceptions import (
    MagmaAPIError,
    MagmaAuthError,
    MagmaConfigError,
    MagmaConnectionError,
    MagmaInvalidResponseError,
    MagmaRateLimitError,
    MagmaServerError,
    MagmaTimeoutError,
)
from backend.services.magma.token_manager import MagmaTokenManager

logger = logging.getLogger("backend.services.magma")


class MagmaClient:
    """Koordinator komunikasi MAGMA API (mode mock/live, token manager, dan Bearer request)."""

    def __init__(
        self,
        mode: Literal["live", "mock", "snapshot"] | None = None,
        base_url: str | None = None,
        app_id: str | None = None,
        secret_key: str | None = None,
        timeout: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.mode: Literal["live", "mock", "snapshot"] = mode if mode is not None else settings.magma_mode
        self.base_url = (base_url if base_url is not None else settings.magma_base_url).rstrip("/")
        self._app_id = app_id if app_id is not None else settings.magma_app_id
        self._secret_key = secret_key if secret_key is not None else settings.magma_secret_key
        self.timeout = timeout if timeout is not None else settings.magma_timeout
        self._transport = transport

        self.token_manager = MagmaTokenManager()
        self._mock_provider = MockMagmaAuthProvider()
        self._live_auth_client = LiveMagmaAuthClient(
            base_url=self.base_url,
            app_id=self._app_id,
            secret_key=self._secret_key,
            timeout=self.timeout,
            transport=self._transport,
        )
        self._last_auth_status: str = "not_attempted"

    @property
    def is_configured(self) -> bool:
        return self._live_auth_client.is_configured

    def has_valid_token(self) -> bool:
        return self.token_manager.has_valid_token()

    def clear_token(self) -> None:
        self.token_manager.clear()
        self._last_auth_status = "not_attempted"

    def get_status(self) -> dict[str, Any]:
        """Status integrasi MAGMA tanpa membocorkan kredensial atau token."""
        token_status = self.token_manager.get_token_status()
        valid_token = token_status == "valid"

        if self.mode == "mock":
            auth_status = "mock_active"
            detail = "Mock mode aktif (tidak terhubung ke API PVMBG)"
        elif self.mode == "snapshot":
            auth_status = "snapshot_active"
            detail = "Offline snapshot mode aktif (tidak terhubung ke API PVMBG)"
        elif not self.is_configured:
            auth_status = "live_unconfigured"
            detail = "Live mode belum dikonfigurasi (MAGMA_BASE_URL, MAGMA_APP_ID, atau MAGMA_SECRET_KEY belum diisi)"
        elif self._last_auth_status == "failed":
            auth_status = "live_auth_failed"
            detail = "Live authentication gagal"
        elif valid_token:
            auth_status = "live_auth_succeeded"
            detail = "Live authentication berhasil dan token aktif"
        elif token_status == "expired":
            auth_status = "live_token_expired"
            detail = "Autentikasi terakhir berhasil, tetapi token sudah kedaluwarsa"
        elif token_status == "unavailable":
            auth_status = "live_token_unavailable"
            detail = "Status validitas token tidak dapat dievaluasi karena waktu kedaluwarsa tidak tersedia"
        else:
            auth_status = "live_ready"
            detail = "Live mode siap diuji (belum ada token aktif di memory)"

        return {
            "mode": self.mode,
            "configured": self.is_configured,
            "base_url_configured": bool(self.base_url),
            "auth_status": auth_status,
            "last_auth_status": self._last_auth_status,
            "token_status": token_status,
            "has_valid_token": valid_token,
            "token_expires_at": self.token_manager.expires_at,
            "status_detail": detail,
        }

    async def authenticate(self) -> str:
        """Mendapatkan token dari cache memory atau melakukan login sesuai mode aktif."""
        cached = self.token_manager.get_token()
        if cached:
            return cached

        async with self.token_manager.lock:
            cached = self.token_manager.get_token()
            if cached:
                return cached

            if self.mode == "mock":
                auth_res = await self._mock_provider.authenticate()
                self.token_manager.set_token(auth_res.token, auth_res.expired_at, auth_res.type)
                self._last_auth_status = "succeeded"
                return auth_res.token

            # Mode live: tidak pernah fallback otomatis ke mock
            try:
                auth_res = await self._live_auth_client.authenticate()
                expires_at_dt = self.token_manager.set_token(auth_res.token, auth_res.expired_at, auth_res.type)
                if not self.token_manager.has_valid_token():
                    self.token_manager.clear()
                    self._last_auth_status = "failed"
                    logger.warning(
                        "Live MAGMA authentication returned an already-expired or within-buffer token (expires_at=%s)",
                        expires_at_dt.isoformat(),
                    )
                    raise MagmaInvalidResponseError(
                        "MAGMA authentication returned an expired token",
                        status_code=200,
                    )
                self._last_auth_status = "succeeded"
                logger.info("Live MAGMA authentication succeeded; token cached in memory")
                return auth_res.token
            except MagmaConfigError:
                self._last_auth_status = "unconfigured"
                raise
            except MagmaAPIError:
                self._last_auth_status = "failed"
                raise

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """Melakukan request terautentikasi dengan Bearer token ke endpoint MAGMA API."""
        token = await self.authenticate()
        if self.mode == "mock":
            return {"mode": "mock", "path": path, "authenticated": True}

        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.timeout),
                transport=self._transport,
            ) as client:
                response = await client.request(
                    method,
                    path,
                    params=params,
                    headers={"Authorization": f"Bearer {token}"},
                )
        except httpx.TimeoutException as exc:
            raise MagmaTimeoutError("MAGMA API request timed out") from exc
        except httpx.RequestError as exc:
            raise MagmaConnectionError("MAGMA API connection error") from exc

        if response.status_code in (401, 403):
            self.token_manager.clear()
            self._last_auth_status = "failed"
            raise MagmaAuthError(f"MAGMA API authorization failed (HTTP {response.status_code})", status_code=response.status_code)
        if response.status_code == 429:
            retry_after = _parse_retry_after(response.headers.get("Retry-After"))
            raise MagmaRateLimitError(
                "MAGMA API rate limit exceeded (HTTP 429)",
                status_code=429,
                retry_after=retry_after,
            )
        if 500 <= response.status_code < 600:
            raise MagmaServerError(f"MAGMA API server error (HTTP {response.status_code})", status_code=response.status_code)
        if response.status_code >= 400:
            raise MagmaAPIError(f"MAGMA API error (HTTP {response.status_code})", status_code=response.status_code)

        try:
            return response.json()
        except ValueError as exc:
            raise MagmaInvalidResponseError("MAGMA API returned invalid JSON", status_code=response.status_code) from exc


magma_client = MagmaClient()
