from datetime import datetime
from pydantic import BaseModel, Field


class MagmaStatusResponse(BaseModel):
    """Status koneksi dan konfigurasi MAGMA API tanpa informasi sensitif."""

    mode: str = Field(..., description="Mode integrasi MAGMA: 'mock' atau 'live'.")
    configured: bool = Field(..., description="Apakah base_url, app_id, dan secret_key sudah diisi.")
    base_url_configured: bool = Field(..., description="Apakah MAGMA_BASE_URL sudah diisi.")
    auth_status: str = Field(
        ...,
        description=(
            "Status ringkas: mock_active | live_unconfigured | live_ready | "
            "live_auth_succeeded | live_token_expired | live_token_unavailable | live_auth_failed."
        ),
    )
    last_auth_status: str = Field(
        ...,
        description="Riwayat autentikasi terakhir: not_attempted | succeeded | failed | unconfigured.",
    )
    token_status: str = Field(
        ...,
        description="Status token saat ini di memory: valid | expired | missing | unavailable.",
    )
    has_valid_token: bool = Field(..., description="Apakah token di memory masih valid.")
    token_expires_at: datetime | None = Field(
        default=None,
        description="Waktu kedaluwarsa token tersimpan (ISO-8601 UTC), tetap ditampilkan jika token expired.",
    )
    status_detail: str = Field(..., description="Penjelasan status konfigurasi/autentikasi saat ini.")
