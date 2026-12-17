"""Cliente HTTP único para las APIs externas, con caché, presupuesto y offline.

Motivación
----------
En desarrollo (tests, experimentos, `make scan` repetido) no se debe gastar
cuota de The Odds API, data-source.org ni Market-API. Antes cada módulo
tenía su propia caché —o ninguna— y no había forma de forzar "no llames".

Modos (`EDGEBET_HTTP_MODE`)
---------------------------
- ``auto`` (default): usa la caché si está fresca; si no, red. Si la red falla
  y hay una entrada vieja, la sirve (degradación explícita, con warning).
- ``offline``: **solo** caché, ignorando TTL. Un fallo de caché lanza
  :class:`OfflineCacheMiss` — nunca llama a la red.
- ``refresh``: red siempre, reescribe la caché.

Otras variables
---------------
- ``EDGEBET_HTTP_TTL``: TTL por defecto en segundos (6 h).
- ``EDGEBET_HTTP_BUDGET``: máximo de peticiones de red **por día**. Al
  agotarse, :class:`HttpBudgetExceeded`; no se llama a la red.
- ``EDGEBET_HTTP_CACHE_DIR``: directorio de caché (default
  ``reports/http_cache``).

Las claves de API se excluyen de la clave de caché y nunca se escriben en
disco. La respuesta se guarda como JSON (status, headers y cuerpo); el
llamador recibe un :class:`CachedResponse` con la misma interfaz que usa de
``requests.Response`` (``status_code``, ``headers``, ``json()``, ``text``,
``raise_for_status()``).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Mapping, cast
from urllib.parse import urlparse

import requests

from inversion.utils import paths
from inversion.utils.persistent_cache import PersistentCache

logger = logging.getLogger(__name__)

# Persistent cache instance (SQLite-backed)
_persistent_cache: PersistentCache | None = None


def _get_persistent_cache() -> PersistentCache:
    global _persistent_cache
    if _persistent_cache is None:
        _cache_dir = cache_dir()
        _persistent_cache = PersistentCache(
            cache_dir=_cache_dir / "persistent",
            db_path=_cache_dir / "persistent_index.sqlite",
            raw_dir=_cache_dir / "persistent_raw",
        )
    return _persistent_cache

DEFAULT_TTL_SEC = 6 * 3600
_SECRET_PARAM_NAMES = frozenset(
    {"apikey", "api_key", "key", "token", "access_token", "x-auth-token"}
)
_SECRET_QUERY_RE = re.compile(r"(apiKey|apikey|api_key|token|key)=([^&\s]+)", re.IGNORECASE)

_STATS: dict[str, Any] = {"network": 0, "cache_hits": 0, "stale_hits": 0}
#: Pares (fecha, límite) ya avisados al 80% — el aviso se emite una vez al día.
_BUDGET_WARNED: set[tuple[str, int]] = set()


class HttpCacheError(RuntimeError):
    """Error base de la capa HTTP."""


class OfflineCacheMiss(HttpCacheError):
    """Modo offline y la petición no está en caché."""


class HttpBudgetExceeded(HttpCacheError):
    """Se agotó el presupuesto diario de peticiones de red."""


@dataclass(frozen=True)
class CachedResponse:
    """Respuesta HTTP mínima, servida desde red o caché."""

    url: str
    status_code: int
    headers: dict[str, str]
    body: Any
    from_cache: bool = False
    stale: bool = False

    def json(self) -> Any:
        return self.body

    @property
    def text(self) -> str:
        if isinstance(self.body, str):
            return self.body
        return json.dumps(self.body, ensure_ascii=False)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(
                f"{self.status_code} error for url: {_redact_url(self.url)}",
                response=None,
            )


# ── Configuración ────────────────────────────────────────────────────────────


def _mode() -> str:
    mode = os.environ.get("EDGEBET_HTTP_MODE", "auto").strip().lower()
    if os.environ.get("EDGEBET_OFFLINE", "0") in ("1", "true", "yes"):
        return "offline"
    return mode if mode in {"auto", "offline", "refresh", "record"} else "auto"


def _ttl(override: int | None = None) -> int:
    if override is not None:
        return int(override)
    raw = os.environ.get("EDGEBET_HTTP_TTL")
    if raw:
        try:
            return max(0, int(float(raw)))
        except ValueError:
            logger.warning("EDGEBET_HTTP_TTL inválido (%r); usando %ss", raw, DEFAULT_TTL_SEC)
    return DEFAULT_TTL_SEC


def _budget() -> int | None:
    raw = os.environ.get("EDGEBET_HTTP_BUDGET")
    if not raw:
        return None
    try:
        return max(0, int(float(raw)))
    except ValueError:
        logger.warning("EDGEBET_HTTP_BUDGET inválido (%r); sin presupuesto", raw)
        return None


def cache_dir() -> Path:
    """Directorio de caché, resuelto en cada llamada para que los tests lo parcheen."""
    raw = os.environ.get("EDGEBET_HTTP_CACHE_DIR")
    base = Path(raw) if raw else Path(paths.REPORTS_DIR) / "http_cache"
    return base


# ── Clave y persistencia ─────────────────────────────────────────────────────


def _sanitize_params(params: Mapping[str, Any] | None) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    for key, value in (params or {}).items():
        if str(key).lower() in _SECRET_PARAM_NAMES:
            clean[str(key)] = "***"
        else:
            clean[str(key)] = value
    return clean


def _redact_url(url: str) -> str:
    return _SECRET_QUERY_RE.sub(lambda m: f"{m.group(1)}=***REDACTED***", url)


def _cache_key(url: str, params: Mapping[str, Any] | None) -> str:
    payload = json.dumps(
        {"url": _redact_url(url), "params": _sanitize_params(params)},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _cache_path(url: str, params: Mapping[str, Any] | None) -> Path:
    host = (urlparse(url).hostname or "unknown").replace(":", "_")
    return cache_dir() / host / f"{_cache_key(url, params)}.json"


def _read_cache(path: Path) -> dict[str, Any] | None:
    try:
        return cast(dict[str, Any] | None, json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def _write_cache(path: Path, entry: dict[str, Any]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
    except (OSError, TypeError, ValueError) as exc:
        # La caché es una optimización: nunca romper la llamada por escribirla.
        logger.warning("No se pudo escribir la caché HTTP (%s): %s", path, exc)


def _age_sec(path: Path) -> float:
    try:
        return time.time() - path.stat().st_mtime
    except OSError:
        return float("inf")


def _response_from_entry(entry: dict[str, Any], *, cache: bool, stale: bool) -> CachedResponse:
    return CachedResponse(
        url=str(entry.get("url", "")),
        status_code=int(entry.get("status", 200)),
        headers={str(k): str(v) for k, v in (entry.get("headers") or {}).items()},
        body=entry.get("body"),
        from_cache=cache,
        stale=stale,
    )


# ── Presupuesto y métricas ───────────────────────────────────────────────────


def _usage_path() -> Path:
    return cache_dir() / f"_usage_{date.today().isoformat()}.json"


def _read_usage() -> dict[str, Any]:
    try:
        data = json.loads(_usage_path().read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {"date": date.today().isoformat(), "network": 0, "hosts": {}, "last_remaining": None}


def _write_usage(usage: dict[str, Any]) -> None:
    try:
        _usage_path().parent.mkdir(parents=True, exist_ok=True)
        _usage_path().write_text(json.dumps(usage, ensure_ascii=False), encoding="utf-8")
    except (OSError, TypeError, ValueError):
        pass


def _check_budget(host: str) -> None:
    limit = _budget()
    if limit is None:
        return
    usage = _read_usage()
    used = int(usage.get("network", 0))
    # Aviso al 80%: una sola vez por día y límite, no en cada petición.
    warn_at = max(1, int(limit * 0.8 + 0.999))
    warn_key = (date.today().isoformat(), limit)
    if used >= warn_at and warn_key not in _BUDGET_WARNED:
        _BUDGET_WARNED.add(warn_key)
        pct = int(100 * used / limit) if limit else 100
        logger.warning(
            "Presupuesto HTTP al %d%%: %d/%d peticiones usadas hoy. "
            "Quedan %d; usa EDGEBET_HTTP_MODE=offline o sube EDGEBET_HTTP_BUDGET.",
            pct, used, limit, max(0, limit - used),
        )
    if used >= limit:
        raise HttpBudgetExceeded(
            f"Presupuesto diario agotado: {used}/{limit} peticiones. "
            "Usa EDGEBET_HTTP_MODE=offline o sube EDGEBET_HTTP_BUDGET."
        )


def _record_request(host: str, headers: Mapping[str, str] | None) -> None:
    usage = _read_usage()
    usage["network"] = int(usage.get("network", 0)) + 1
    hosts = usage.setdefault("hosts", {})
    hosts[host] = int(hosts.get(host, 0)) + 1
    remaining = None if headers is None else headers.get("x-requests-remaining")
    if isinstance(remaining, (str, int, float)):
        usage["last_remaining"] = remaining
    _write_usage(usage)
    _STATS["network"] += 1


def stats() -> dict[str, Any]:
    """Contadores del proceso + uso diario persistido."""
    usage = _read_usage()
    return {**_STATS, "budget": _budget(), "today": usage, "mode": _mode()}


def reset_stats() -> None:
    """Solo para tests: reinicia los contadores del proceso."""
    for key in _STATS:
        _STATS[key] = 0
    _BUDGET_WARNED.clear()
    global _persistent_cache
    _persistent_cache = None


# ── API pública ──────────────────────────────────────────────────────────────


def get_json(
    url: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    timeout: float = 15,
    ttl: int | None = None,
    force_refresh: bool = False,
) -> CachedResponse:
    """GET con caché en disco, presupuesto y modo offline.

    Devuelve siempre :class:`CachedResponse`. En modo ``offline`` nunca toca
    la red: si no hay entrada, lanza :class:`OfflineCacheMiss`.
    """
    mode = _mode()
    host = urlparse(url).hostname or "unknown"
    path = _cache_path(url, params)

    # File-based cache (primary, for backward compat)
    entry = _read_cache(path)
    host = urlparse(url).hostname or "unknown"

    if mode == "offline":
        if entry is None:
            # Try persistent cache as fallback
            _pc = _get_persistent_cache()
            _pc_entry = _pc.get(host, urlparse(url).path or "/", dict(params or {}), mode="replay")
            if _pc_entry is not None:
                _STATS["cache_hits"] += 1
                return _response_from_entry(_pc_entry, cache=True, stale=False)
            raise OfflineCacheMiss(
                f"Sin caché para {_redact_url(url)} (modo offline). "
                "Ejecuta una vez en modo auto para grabarla."
            )
        _STATS["cache_hits"] += 1
        return _response_from_entry(entry, cache=True, stale=False)

    max_age = _ttl(ttl)
    fresh = entry is not None and _age_sec(path) <= max_age
    if fresh and not force_refresh and mode not in ("refresh", "record"):
        _STATS["cache_hits"] += 1
        # Also store in persistent cache for future use
        assert entry is not None
        _pc = _get_persistent_cache()
        _pc.put(host, urlparse(url).path or "/", dict(params or {}), entry, ttl_seconds=max_age)
        return _response_from_entry(entry, cache=True, stale=False)

    _check_budget(host)
    try:
        raw = requests.get(url, params=dict(params or {}), headers=dict(headers or {}), timeout=timeout)
    except Exception:
        _pc = _get_persistent_cache()
        _pc_stale = _pc.get(host, urlparse(url).path or "/", dict(params or {}), mode="replay")
        if _pc_stale is not None:
            logger.warning("Red caída; sirviendo caché persistente para %s", _redact_url(url))
            _STATS["stale_hits"] += 1
            return _response_from_entry(_pc_stale, cache=True, stale=True)
        if entry is not None:
            logger.warning(
                "Red caída para %s; se sirve caché de hace %.0f min",
                _redact_url(url), _age_sec(path) / 60,
            )
            _STATS["stale_hits"] += 1
            return _response_from_entry(entry, cache=True, stale=True)
        raise

    try:
        body: Any = raw.json()
    except ValueError:
        body = raw.text

    try:
        raw_headers = {str(k).lower(): str(v) for k, v in raw.headers.items()}
    except (AttributeError, TypeError):
        raw_headers = {}

    entry = {
        "url": _redact_url(url),
        "status": int(raw.status_code),
        "headers": raw_headers,
        "body": body,
        "cached_at": time.time(),
    }
    # No se cachean errores: un 5xx transitorio no debe quedar congelado 6 h.
    if 200 <= int(raw.status_code) < 300:
        _write_cache(path, entry)
        # Also store in persistent cache (SQLite + raw JSON)
        try:
            _pc = _get_persistent_cache()
            _pc.put(host, urlparse(url).path or "/", dict(params or {}), entry,
                    http_status=int(raw.status_code), ttl_seconds=_ttl(ttl))
        except Exception:
            pass
    _record_request(host, raw.headers)
    return _response_from_entry(entry, cache=False, stale=False)
