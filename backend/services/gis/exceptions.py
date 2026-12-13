class GISError(Exception):
    """Base exception untuk error pada GIS adapter."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class GISDependencyError(GISError):
    """Dependency Python GIS atau modul script/analisis_dampak_bandara.py tidak tersedia."""


class GISDatasetNotFoundError(GISError):
    """Dataset spasial yang dibutuhkan tidak ditemukan."""


class GISValidationError(GISError):
    """Input GeoJSON atau koordinat tidak valid."""


class GISExecutionError(GISError):
    """Kesalahan saat mengeksekusi analisis spasial."""
