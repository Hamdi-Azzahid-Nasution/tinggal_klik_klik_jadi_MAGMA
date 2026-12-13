import asyncio
from datetime import datetime, timedelta, timezone
from typing import Literal

TOKEN_EXPIRY_BUFFER_SECONDS = 30

TokenStatus = Literal["valid", "expired", "missing", "unavailable"]


def parse_magma_expired_at(raw_expired_at: str) -> datetime:
    """Parse expired_at dari MAGMA ke timezone-aware datetime UTC.

    Sesuai kontrak MAGMA Open API v2:
    - Format umum: 'YYYY-MM-DD HH:MM:SS' atau ISO-8601.
    - Jika hanya tanggal ('YYYY-MM-DD'), token berakhir pada pukul 00:00 UTC
      setelah tanggal tersebut berakhir (hari berikutnya 00:00:00 UTC).
    - Catatan: Timestamp datetime tanpa informasi timezone (naive) saat ini
      diasumsikan berada dalam UTC.
    """
    value = raw_expired_at.strip()
    if len(value) == 10 and value[4] == "-" and value[7] == "-":
        dt = datetime.fromisoformat(value).replace(tzinfo=timezone.utc) + timedelta(days=1)
        return dt

    normalized = value.replace("Z", "+00:00").replace(" ", "T")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class MagmaTokenManager:
    """Mengelola penyimpanan token sementara di memory backend."""

    def __init__(self) -> None:
        self._token: str | None = None
        self._token_type: str = "Bearer"
        self._expires_at: datetime | None = None
        self._lock = asyncio.Lock()

    @property
    def lock(self) -> asyncio.Lock:
        return self._lock

    @property
    def expires_at(self) -> datetime | None:
        return self._expires_at

    def get_token_status(self, now: datetime | None = None) -> TokenStatus:
        """Evaluasi status token di memory secara eksplisit.

        - 'missing': tidak ada token tersimpan.
        - 'unavailable': token ada, tetapi waktu kedaluwarsa tidak tersedia.
        - 'expired': token ada dengan expiration yang sudah melewati/tepat pada batas buffer.
        - 'valid': token ada dan masih berlaku di luar buffer kedaluwarsa.
        """
        if not self._token:
            return "missing"
        if self._expires_at is None:
            return "unavailable"
        current_now = now if now is not None else datetime.now(timezone.utc)
        if current_now.tzinfo is None:
            current_now = current_now.replace(tzinfo=timezone.utc)
        if current_now < (self._expires_at - timedelta(seconds=TOKEN_EXPIRY_BUFFER_SECONDS)):
            return "valid"
        return "expired"

    def has_valid_token(self, now: datetime | None = None) -> bool:
        return self.get_token_status(now=now) == "valid"

    def get_token(self, now: datetime | None = None) -> str | None:
        if self.has_valid_token(now=now):
            return self._token
        return None

    def set_token(self, token: str, expired_at: str, token_type: str = "Bearer") -> datetime:
        expires_at_dt = parse_magma_expired_at(expired_at)
        self._token = token
        self._token_type = token_type or "Bearer"
        self._expires_at = expires_at_dt
        return expires_at_dt

    def clear(self) -> None:
        self._token = None
        self._token_type = "Bearer"
        self._expires_at = None
