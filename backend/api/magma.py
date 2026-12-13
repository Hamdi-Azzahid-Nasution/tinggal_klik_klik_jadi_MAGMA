from fastapi import APIRouter

from backend.schemas.magma import MagmaStatusResponse
from backend.services.magma import magma_client

router = APIRouter(prefix="/magma", tags=["MAGMA"])


@router.get(
    "/status",
    response_model=MagmaStatusResponse,
    summary="MAGMA Connection Status",
    description="Memeriksa status konfigurasi dan token MAGMA API tanpa menampilkan kredensial.",
)
def get_magma_status() -> MagmaStatusResponse:
    return MagmaStatusResponse(**magma_client.get_status())
