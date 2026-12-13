from backend.services.magma.auth import LiveMagmaAuthClient, MockMagmaAuthProvider
from backend.services.magma.client import MagmaClient, magma_client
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
from backend.services.magma.token_manager import MagmaTokenManager, parse_magma_expired_at

__all__ = [
    "MagmaClient",
    "magma_client",
    "LiveMagmaAuthClient",
    "MockMagmaAuthProvider",
    "MagmaTokenManager",
    "parse_magma_expired_at",
    "MagmaAuthResponse",
    "MagmaAPIError",
    "MagmaAuthError",
    "MagmaConfigError",
    "MagmaConnectionError",
    "MagmaInvalidResponseError",
    "MagmaRateLimitError",
    "MagmaServerError",
    "MagmaTimeoutError",
]
