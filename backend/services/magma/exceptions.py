class MagmaAPIError(Exception):
    """Base exception untuk seluruh error komunikasi MAGMA API."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class MagmaConfigError(MagmaAPIError):
    """Konfigurasi MAGMA (base_url, app_id, secret_key) belum lengkap."""


class MagmaTimeoutError(MagmaAPIError):
    """Request ke MAGMA API melewati batas waktu (timeout)."""


class MagmaConnectionError(MagmaAPIError):
    """Gagal terhubung ke server MAGMA API."""


class MagmaAuthError(MagmaAPIError):
    """Autentikasi atau otorisasi ditolak oleh MAGMA API (HTTP 401/403)."""


class MagmaRateLimitError(MagmaAPIError):
    """Melebihi batas akses MAGMA API (HTTP 429)."""

    def __init__(
        self,
        message: str,
        status_code: int = 429,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message, status_code=status_code)
        self.retry_after = retry_after


class MagmaServerError(MagmaAPIError):
    """Kesalahan internal pada server MAGMA API (HTTP 5xx)."""


class MagmaInvalidResponseError(MagmaAPIError):
    """Respons dari MAGMA API bukan JSON valid atau tidak sesuai format."""
