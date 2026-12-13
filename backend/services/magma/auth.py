import logging
from datetime import datetime, timedelta, timezone

import httpx
from pydantic import ValidationError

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
from backend.services.magma.schemas import MagmaAuthResponse

logger = logging.getLogger("backend.services.magma")


def _parse_retry_after(header_val: str | None) -> int | None:
    if not header_val:
        return None
    try:
        return max(0, int(header_val.strip()))
    except ValueError:
        return None


class MockMagmaAuthProvider:
    """Provider autentikasi simulasi untuk mode mock (tanpa menghubungi API PVMBG)."""

    async def authenticate(self) -> MagmaAuthResponse:
        logger.info("Using mock MAGMA authentication provider")
        exp = (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%d 00:00:00")
        return MagmaAuthResponse(
            token="mock_token_for_testing",
            type="Bearer",
            days_remaining=30,
            expired_at=exp,
        )


class LiveMagmaAuthClient:
    """Client autentikasi live ke POST /api/login/stakeholder menggunakan httpx."""

    def __init__(
        self,
        base_url: str,
        app_id: str,
        secret_key: str,
        timeout: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._app_id = app_id
        self._secret_key = secret_key
        self.timeout = timeout
        self._transport = transport

    @property
    def is_configured(self) -> bool:
        return bool(self.base_url and self._app_id and self._secret_key)

    async def authenticate(self) -> MagmaAuthResponse:
        if not self.is_configured:
            raise MagmaConfigError(
                "Live MAGMA credentials are not configured (MAGMA_BASE_URL, MAGMA_APP_ID, MAGMA_SECRET_KEY)."
            )

        logger.info("Sending authentication request to MAGMA stakeholder endpoint")
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.timeout),
                transport=self._transport,
            ) as client:
                response = await client.post(
                    "/api/login/stakeholder",
                    params={
                        "app_id": self._app_id,
                        "secret_key": self._secret_key,
                    },
                )
        except httpx.TimeoutException as exc:
            logger.warning("MAGMA authentication request timed out")
            raise MagmaTimeoutError("MAGMA authentication request timed out") from exc
        except httpx.ConnectError as exc:
            logger.warning("Failed to connect to MAGMA API during authentication")
            raise MagmaConnectionError("Failed to connect to MAGMA API") from exc
        except httpx.RequestError as exc:
            logger.warning("MAGMA authentication network error")
            raise MagmaConnectionError("MAGMA authentication network error") from exc

        status = response.status_code
        if status in (401, 403):
            logger.warning("MAGMA authentication rejected with HTTP %s", status)
            raise MagmaAuthError(f"MAGMA authentication failed (HTTP {status})", status_code=status)
        if status == 429:
            retry_after = _parse_retry_after(response.headers.get("Retry-After"))
            logger.warning("MAGMA authentication rate limited (HTTP 429, retry_after=%s)", retry_after)
            raise MagmaRateLimitError(
                "MAGMA authentication rate limit exceeded (HTTP 429)",
                status_code=429,
                retry_after=retry_after,
            )
        if 500 <= status < 600:
            logger.error("MAGMA server error during authentication (HTTP %s)", status)
            raise MagmaServerError(f"MAGMA server error (HTTP {status})", status_code=status)
        if status != 200:
            logger.error("Unexpected HTTP status %s from MAGMA authentication", status)
            raise MagmaAPIError(f"MAGMA authentication error (HTTP {status})", status_code=status)

        try:
            raw_json = response.json()
        except ValueError as exc:
            logger.error("MAGMA authentication returned invalid JSON")
            raise MagmaInvalidResponseError("MAGMA authentication returned invalid JSON", status_code=200) from exc

        try:
            return MagmaAuthResponse.model_validate(raw_json)
        except ValidationError as exc:
            logger.error("MAGMA authentication response missing required fields")
            raise MagmaInvalidResponseError("MAGMA authentication response missing required fields", status_code=200) from exc
