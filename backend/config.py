from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Konfigurasi aplikasi backend yang dibaca dari environment atau file .env."""

    app_name: str = "Volcanic Ash Prediction API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    debug: bool = True
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # MAGMA API configuration
    magma_mode: Literal["live", "mock", "snapshot"] = "mock"
    magma_fallback_mode: Literal["none", "snapshot"] = "none"
    magma_snapshot_path: str = str(BASE_DIR / "data" / "snapshots" / "magma_volcanoes_20261213.json")
    magma_base_url: str = ""
    magma_app_id: str = ""
    magma_secret_key: str = ""
    magma_timeout: float = 30.0
    magma_max_retries: int = 2

    # Open-Meteo Weather API configuration
    weather_mode: Literal["live", "mock"] = "mock"
    weather_base_url: str = "https://api.open-meteo.com/v1/forecast"
    weather_timeout: float = 15.0
    weather_cache_ttl: int = 600
    weather_max_retries: int = 2

    # Open-Meteo Air Quality API configuration
    air_quality_mode: Literal["live", "mock"] = "mock"
    air_quality_base_url: str = "https://air-quality-api.open-meteo.com/v1/air-quality"
    air_quality_timeout: float = 15.0
    air_quality_cache_ttl: int = 600
    air_quality_max_retries: int = 2

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
