class WeatherAPIError(Exception):
    """Base exception untuk error komunikasi Open-Meteo Weather API."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class WeatherTimeoutError(WeatherAPIError):
    """Request ke Open-Meteo melewati batas waktu."""


class WeatherConnectionError(WeatherAPIError):
    """Gagal terhubung ke Open-Meteo API."""


class WeatherRateLimitError(WeatherAPIError):
    """Melebihi batas akses Open-Meteo API (HTTP 429)."""

    def __init__(
        self,
        message: str,
        status_code: int = 429,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message, status_code=status_code)
        self.retry_after = retry_after


class WeatherServerError(WeatherAPIError):
    """Kesalahan internal pada server Open-Meteo (HTTP 5xx)."""


class WeatherInvalidResponseError(WeatherAPIError):
    """Respons dari Open-Meteo bukan JSON valid atau struktur tidak sesuai."""
