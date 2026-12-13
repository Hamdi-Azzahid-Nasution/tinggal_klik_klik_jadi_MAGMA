import pytest

from backend.services.air_quality.service import air_quality_service
from backend.services.magma.client import magma_client
from backend.services.weather.service import weather_service


@pytest.fixture(autouse=True)
def isolate_service_modes():
    """Pastikan test yang memakai singleton app tidak bergantung pada .env developer."""
    orig_magma_mode = magma_client.mode
    orig_weather_mode = weather_service.mode
    orig_aq_mode = air_quality_service.mode

    magma_client.mode = "mock"
    magma_client.clear_token()
    weather_service.mode = "mock"
    weather_service._cache.clear()
    air_quality_service.mode = "mock"
    air_quality_service._cache.clear()

    try:
        yield
    finally:
        magma_client.mode = orig_magma_mode
        magma_client.clear_token()
        weather_service.mode = orig_weather_mode
        weather_service._cache.clear()
        air_quality_service.mode = orig_aq_mode
        air_quality_service._cache.clear()
