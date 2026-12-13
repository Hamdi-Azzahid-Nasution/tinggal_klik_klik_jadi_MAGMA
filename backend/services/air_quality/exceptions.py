class AirQualityAPIError(Exception):
    """Base exception untuk error komunikasi Open-Meteo Air Quality API."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class AirQualityTimeoutError(AirQualityAPIError):
    """Request ke Open-Meteo Air Quality melewati batas waktu."""


class AirQualityConnectionError(AirQualityAPIError):
    """Gagal terhubung ke Open-Meteo Air Quality API."""


class AirQualityRateLimitError(AirQualityAPIError):
    """Melebihi batas akses Open-Meteo Air Quality API (HTTP 429)."""

    def __init__(
        self,
        message: str,
        status_code: int = 429,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message, status_code=status_code)
        self.retry_after = retry_after


class AirQualityServerError(AirQualityAPIError):
    """Kesalahan internal pada server Open-Meteo Air Quality (HTTP 5xx)."""


class AirQualityInvalidResponseError(AirQualityAPIError):
    """Respons dari Open-Meteo Air Quality bukan JSON valid atau struktur tidak sesuai."""
