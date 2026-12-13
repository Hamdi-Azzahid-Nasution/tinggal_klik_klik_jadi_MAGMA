from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any


@dataclass
class WeatherCacheEntry:
    data: Any
    cached_at: datetime
    expires_at: datetime


class WeatherCache:
    """In-memory TTL cache untuk data cuaca Open-Meteo per koordinat/gunung."""

    def __init__(self, ttl_seconds: int = 600) -> None:
        self.ttl_seconds = ttl_seconds
        self._store: dict[str, WeatherCacheEntry] = {}

    def get(self, key: str) -> tuple[Any, bool] | None:
        """Mengembalikan (data, is_stale) jika ada di cache, atau None jika belum ada."""
        entry = self._store.get(key)
        if not entry:
            return None
        now = datetime.now(timezone.utc)
        is_stale = now >= entry.expires_at
        return entry.data, is_stale

    def set(self, key: str, data: Any) -> datetime:
        now = datetime.now(timezone.utc)
        self._store[key] = WeatherCacheEntry(
            data=data,
            cached_at=now,
            expires_at=now + timedelta(seconds=self.ttl_seconds),
        )
        return now

    def clear(self) -> None:
        self._store.clear()
