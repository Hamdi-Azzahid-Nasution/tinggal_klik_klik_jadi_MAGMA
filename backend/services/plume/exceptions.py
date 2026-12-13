class PlumeCalculationError(Exception):
    """Base exception untuk error perhitungan model plume."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class PlumeValidationError(PlumeCalculationError):
    """Input parameter plume atau nilai angin tidak valid."""


class PlumeDataUnavailableError(PlumeCalculationError):
    """Data angin, pressure level, atau slot forecast tidak tersedia/tidak lengkap."""


class PlumeVolcanoNotFoundError(PlumeCalculationError):
    """Kode gunung berapi tidak ditemukan pada sumber data."""


class PlumeGeometryError(PlumeCalculationError):
    """Kesalahan saat membangun geometri GeoJSON plume."""
