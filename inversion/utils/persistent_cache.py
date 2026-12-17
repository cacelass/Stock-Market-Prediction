"""Persistent API cache with SQLite index and raw response storage.

Implements the architecture described in the EdgeBet audit:
- Raw responses stored immutably as JSON
- SQLite index for metadata, TTL, and quota tracking
- Three modes: LIVE, CACHED, REPLAY
- Monthly quota management per provider
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

DEFAULT_CACHE_DIR = Path("data/cache")
DEFAULT_DB_PATH = DEFAULT_CACHE_DIR / "cache_index.sqlite"
DEFAULT_RAW_DIR = Path("data/raw")


class PersistentCache:
    """Centralized persistent API cache with SQLite index."""

    def __init__(self, cache_dir: Path = DEFAULT_CACHE_DIR, db_path: Path = DEFAULT_DB_PATH, raw_dir: Path | None = None) -> None:
        self.cache_dir = cache_dir
        self.db_path = db_path
        self.raw_dir = raw_dir or (cache_dir.parent / "raw" if cache_dir.name == "cache" else DEFAULT_RAW_DIR)
        self._ensure_dirs()
        self._init_db()

    def _ensure_dirs(self) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.raw_dir.mkdir(parents=True, exist_ok=True)

    def _init_db(self) -> None:
        conn = sqlite3.connect(str(self.db_path))
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cache_entries (
                cache_key TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                params_hash TEXT NOT NULL,
                raw_path TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL,
                ttl_seconds INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                http_status INTEGER,
                content_hash TEXT NOT NULL,
                calls_consumed INTEGER DEFAULT 1,
                is_error INTEGER DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS quota_usage (
                provider TEXT NOT NULL,
                month TEXT NOT NULL,
                calls_used INTEGER DEFAULT 0,
                calls_limit INTEGER DEFAULT 500,
                PRIMARY KEY (provider, month)
            )
        """)
        conn.commit()
        conn.close()

    def _cache_key(self, provider: str, endpoint: str, params: dict[str, Any]) -> str:
        """Deterministic cache key from provider + endpoint + params."""
        canonical = json.dumps({"provider": provider, "endpoint": endpoint, "params": params}, sort_keys=True)
        return hashlib.sha256(canonical.encode()).hexdigest()[:32]

    def _params_hash(self, params: dict[str, Any]) -> str:
        return hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]

    def get(self, provider: str, endpoint: str, params: dict[str, Any], mode: str = "cached") -> Optional[dict[str, Any]]:
        """Get cached response. Returns None if not found or expired (in cached mode)."""
        if mode == "replay":
            # REPLAY: only use cache, never call API
            return self._get_from_cache(provider, endpoint, params, ignore_ttl=True)
        if mode == "cached":
            return self._get_from_cache(provider, endpoint, params, ignore_ttl=False)
        # LIVE: check cache first
        cached = self._get_from_cache(provider, endpoint, params, ignore_ttl=False)
        if cached is not None:
            return cached
        return None

    def _get_from_cache(self, provider: str, endpoint: str, params: dict[str, Any], ignore_ttl: bool = False) -> Optional[dict[str, Any]]:
        """Look up cache entry. Returns raw response dict or None."""
        cache_key = self._cache_key(provider, endpoint, params)
        conn = sqlite3.connect(str(self.db_path))
        row = conn.execute(
            "SELECT raw_path, expires_at, is_error FROM cache_entries WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        conn.close()

        if row is None:
            return None

        raw_path, expires_at, is_error = row
        if is_error:
            return None  # Don't return error responses as valid data

        if not ignore_ttl:
            if datetime.now(timezone.utc) > datetime.fromisoformat(expires_at):
                return None  # Expired

        try:
            raw_file = Path(raw_path)
            if raw_file.exists():
                data: dict[str, Any] = json.loads(raw_file.read_text())
                return data
        except Exception as e:
            logger.warning("Failed to read cache file %s: %s", raw_path, e)
        return None

    def put(self, provider: str, endpoint: str, params: dict[str, Any], response: dict[str, Any],
            http_status: int = 200, ttl_seconds: int = 3600, is_error: bool = False) -> str:
        """Store a response in the cache. Returns cache_key."""
        cache_key = self._cache_key(provider, endpoint, params)
        params_hash = self._params_hash(params)

        # Store raw response
        raw_dir = self.raw_dir / provider / endpoint.replace("/", "_")
        raw_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        raw_path = raw_dir / f"{timestamp}_{cache_key[:8]}.json"
        raw_path.write_text(json.dumps(response, ensure_ascii=False, indent=2))

        # Compute content hash
        content_hash = hashlib.sha256(json.dumps(response, sort_keys=True).encode()).hexdigest()[:16]

        # Calculate expiry
        expires_at = datetime.now(timezone.utc).timestamp() + ttl_seconds
        expires_at_iso = datetime.fromtimestamp(expires_at, tz=timezone.utc).isoformat()

        # Store in index
        conn = sqlite3.connect(str(self.db_path))
        conn.execute("""
            INSERT OR REPLACE INTO cache_entries
            (cache_key, provider, endpoint, params_hash, raw_path, timestamp_utc,
             ttl_seconds, expires_at, http_status, content_hash, calls_consumed, is_error)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            cache_key, provider, endpoint, params_hash, str(raw_path),
            datetime.now(timezone.utc).isoformat(), ttl_seconds, expires_at_iso,
            http_status, content_hash, 1, 1 if is_error else 0,
        ))
        conn.commit()
        conn.close()

        # Update quota
        if not is_error:
            self._increment_quota(provider)

        return cache_key

    def _increment_quota(self, provider: str) -> None:
        """Increment monthly quota usage."""
        month = datetime.now(timezone.utc).strftime("%Y-%m")
        conn = sqlite3.connect(str(self.db_path))
        conn.execute("""
            INSERT INTO quota_usage (provider, month, calls_used, calls_limit)
            VALUES (?, ?, 1, 500)
            ON CONFLICT(provider, month) DO UPDATE SET calls_used = calls_used + 1
        """, (provider, month))
        conn.commit()
        conn.close()

    def quota_status(self, provider: str) -> dict[str, Any]:
        """Get quota usage for current month."""
        month = datetime.now(timezone.utc).strftime("%Y-%m")
        conn = sqlite3.connect(str(self.db_path))
        row = conn.execute(
            "SELECT calls_used, calls_limit FROM quota_usage WHERE provider = ? AND month = ?",
            (provider, month),
        ).fetchone()
        conn.close()
        if row:
            return {"provider": provider, "month": month, "used": row[0], "limit": row[1], "remaining": row[1] - row[0]}
        return {"provider": provider, "month": month, "used": 0, "limit": 500, "remaining": 500}

    def stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        conn = sqlite3.connect(str(self.db_path))
        total = conn.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
        errors = conn.execute("SELECT COUNT(*) FROM cache_entries WHERE is_error = 1").fetchone()[0]
        providers = conn.execute("SELECT DISTINCT provider FROM cache_entries").fetchall()
        conn.close()
        return {
            "total_entries": total,
            "error_entries": errors,
            "valid_entries": total - errors,
            "providers": [p[0] for p in providers],
        }
