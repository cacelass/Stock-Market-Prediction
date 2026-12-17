"""Signal Ledger forward auditado (D11: track-record forward).

Cada señal se firma ANTES del cierre en un JSONL append-only con hash por
registro encadenado al anterior, para que el track-record forward sea auditable
en vez de una promesa: señales pre-cierre firmadas + resoluciones que se añaden
sin reescribir el pasado.

Esquema de hash
---------------
- JSON canónico: ``json.dumps(payload, sort_keys=True, separators=(",", ":"),
  ensure_ascii=False, allow_nan=False)``.
- ``record_hash = sha256(canonical_json(registro sin record_hash))``. Como
  ``prev_hash`` viaja dentro del registro, el hash de cada línea cubre también
  el enlace con la anterior.
- ``prev_hash`` = ``record_hash`` de la línea anterior; génesis = 64 ceros.

Qué prueba y qué no
-------------------
Prueba: la cadena de hashes da evidencia de manipulación del fichero. Si una
línea se edita, se borra o se reordena, :meth:`SignalLedger.verify` lo detecta.
``model_hash`` y ``data_hash`` ligan cada señal a los artefactos (modelo y datos)
que la produjeron, así que una señal se puede reproducir sabiendo cuáles eran.

No prueba: que los inputs sean ciertos ni que la estrategia sea buena. El ledger
no sabe si ``data_hash`` corresponde de verdad al dataset, si la probabilidad
está calibrada o si el modelo generaliza; solo prueba que lo registrado no se
cambió después. La verdad de los inputs se comprueba recalculando esos hashes
contra los artefactos reales. Tampoco demuestra el sello temporal: la
disciplina pre-cierre la comprueba :func:`is_pre_close` en el momento de firmar,
y sin un anclaje externo del último hash (publicarlo) alguien que reescriba el
fichero entero y recalcule la cadena no sería detectado. La cadena protege
contra ediciones accidentales o parciales, no contra un atacante con el fichero
completo.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

GENESIS_HASH = "0" * 64
SIGNAL = "signal"
RESOLUTION = "resolution"
MARKET_TZ = "America/New_York"
MARKET_CLOSE = "16:00"


def canonical_json(payload: dict[str, Any]) -> str:
    """JSON canónico: claves ordenadas, sin espacios, UTF-8 y sin NaN/Infinity."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def compute_record_hash(record: dict[str, Any]) -> str:
    """SHA-256 del registro canónico, excluyendo el propio ``record_hash``."""
    body = {key: value for key, value in record.items() if key != "record_hash"}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def _as_utc(value: str | datetime) -> datetime:
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _timestamp_text(value: str | datetime) -> str:
    """ISO UTC normalizado (microsegundos) para que el orden lexicográfico sea cronológico."""
    return _as_utc(value).isoformat(timespec="microseconds")


def _trade_date_text(value: str | date | datetime) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return date.fromisoformat(value).isoformat()


def _deadline_time(deadline: str) -> time:
    try:
        hour_text, minute_text = deadline.split(":", 1)
        return time(int(hour_text), int(minute_text))
    except ValueError as exc:
        raise ValueError(f"deadline inválido: {deadline!r} (formato HH:MM)") from exc


def _calendar_trading_day(day: date) -> bool | None:
    """Día de trading según ``inversion/utils/market_calendar.py``, si existe.

    Devuelve ``None`` cuando el calendario no está disponible: este módulo
    funciona standalone y solo compone con el calendario si está instalado.
    """
    try:
        from inversion.utils.market_calendar import is_trading_day
    except ImportError:
        return None
    return bool(is_trading_day(day))


def is_pre_close(ts_utc: str | datetime, market_tz: str = MARKET_TZ, deadline: str = MARKET_CLOSE) -> bool:
    """True si ``ts_utc`` cae estrictamente antes del cierre en ``market_tz``.

    ``ts_utc`` puede ser ISO 8601 o ``datetime``; si no lleva zona se asume UTC.
    La comparación es a hora local del mercado (``zoneinfo``, con DST), así que
    las 16:00 locales exactas ya NO son pre-cierre.

    Solo comprueba hora y minuto: el día de trading NO se duplica aquí. Si
    ``inversion/utils/market_calendar.py`` está disponible se compone con su
    ``is_trading_day`` (import perezoso); si no, devuelve solo la comparación
    horaria y el llamante decide el calendario.
    """
    local = _as_utc(ts_utc).astimezone(ZoneInfo(market_tz))
    if local.time() >= _deadline_time(deadline):
        return False
    trading_day = _calendar_trading_day(local.date())
    return trading_day is not False


@dataclass
class SignalRecord:
    """Una línea del ledger: señal firmada pre-cierre o resolución de una señal."""

    timestamp_utc: str
    trade_date: str
    ticker: str
    probability: float
    position_target: float
    strategy: str
    model_hash: str
    data_hash: str
    prev_hash: str
    record_hash: str
    meta: dict[str, Any] = field(default_factory=dict)
    record_type: str = SIGNAL
    resolves: str | None = None
    realized_return_5d: float | None = None
    resolved_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SignalRecord:
        return cls(**{key: value for key, value in data.items() if key in cls.__dataclass_fields__})


def _verification_failure(index: int, checked: int, error: str) -> dict[str, Any]:
    return {"valid": False, "n_records": checked, "first_broken_index": index, "error": error}


class SignalLedger:
    """Ledger JSONL append-only de señales forward con cadena de hashes SHA-256."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    # ── escritura ────────────────────────────────────────────────────────
    def append(
        self,
        *,
        trade_date: str | date | datetime,
        ticker: str,
        probability: float,
        position_target: float,
        strategy: str,
        model_hash: str,
        data_hash: str,
        timestamp_utc: str | datetime | None = None,
        meta: dict[str, Any] | None = None,
        force: bool = False,
    ) -> SignalRecord:
        """Firma y añade una señal.

        El orden es append-only y no decreciente por ``(trade_date,
        timestamp_utc)``: un registro anterior al último se rechaza.

        ``force=True`` salta SOLO el rechazo por duplicado
        ``(trade_date, ticker, strategy)`` (por ejemplo, un re-emit intencionado
        con otro sizing); el orden temporal no se salta nunca. ``meta`` debe ser
        serializable a JSON.
        """
        moment: str | datetime = datetime.now(timezone.utc) if timestamp_utc is None else timestamp_utc
        timestamp = _timestamp_text(moment)
        trade_day = _trade_date_text(trade_date)
        with self._locked() as descriptor:
            records = self._read_raw_strict()
            last = records[-1] if records else None
            self._check_order(last, trade_day, timestamp)
            if not force:
                self._check_duplicate(records, trade_day, ticker, strategy)
            payload: dict[str, Any] = {
                "timestamp_utc": timestamp,
                "trade_date": trade_day,
                "ticker": ticker,
                "probability": float(probability),
                "position_target": float(position_target),
                "strategy": strategy,
                "model_hash": model_hash,
                "data_hash": data_hash,
                "meta": dict(meta or {}),
                "record_type": SIGNAL,
                "resolves": None,
                "realized_return_5d": None,
                "resolved_at": None,
            }
            return self._append_locked(descriptor, payload, last)

    def resolve(self, record_key: str, realized_return_5d: float, resolved_at: str | datetime) -> SignalRecord:
        """Añade la resolución de una señal, enlazada a su ``record_hash``.

        No reescribe la línea original: el ledger guarda señal y resultado como
        registros separados, y la resolución lleva ``resolves`` = hash de la
        señal. ``record_key`` es el ``record_hash`` exacto de la señal. El
        ``trade_date`` de la resolución es la fecha UTC de ``resolved_at``, que
        debe ser posterior a la señal y al último registro (append-only).
        """
        resolved = _as_utc(resolved_at)
        timestamp = resolved.isoformat(timespec="microseconds")
        trade_day = resolved.date().isoformat()
        with self._locked() as descriptor:
            records = self._read_raw_strict()
            original = next(
                (record for record in records if record.get("record_type") == SIGNAL and record.get("record_hash") == record_key),
                None,
            )
            if original is None:
                raise ValueError(f"record_key no encontrado entre las señales: {record_key}")
            if timestamp < str(original.get("timestamp_utc", "")):
                raise ValueError("resolved_at es anterior a la señal original")
            last = records[-1] if records else None
            self._check_order(last, trade_day, timestamp)
            payload: dict[str, Any] = {
                "timestamp_utc": timestamp,
                "trade_date": trade_day,
                "ticker": original.get("ticker", ""),
                "probability": original.get("probability", 0.0),
                "position_target": original.get("position_target", 0.0),
                "strategy": original.get("strategy", ""),
                "model_hash": original.get("model_hash", ""),
                "data_hash": original.get("data_hash", ""),
                "meta": {},
                "record_type": RESOLUTION,
                "resolves": record_key,
                "realized_return_5d": float(realized_return_5d),
                "resolved_at": timestamp,
            }
            return self._append_locked(descriptor, payload, last)

    @contextmanager
    def _locked(self) -> Iterator[int]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_APPEND, 0o644)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield descriptor
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            os.close(descriptor)

    def _append_locked(self, descriptor: int, payload: dict[str, Any], last: dict[str, Any] | None) -> SignalRecord:
        record = dict(payload)
        record["prev_hash"] = last["record_hash"] if last is not None else GENESIS_HASH
        record["record_hash"] = compute_record_hash(record)
        encoded = (canonical_json(record) + "\n").encode("utf-8")
        written = 0
        while written < len(encoded):
            written += os.write(descriptor, encoded[written:])
        os.fsync(descriptor)
        return SignalRecord.from_dict(record)

    # ── validación de append ────────────────────────────────────────────
    @staticmethod
    def _check_order(last: dict[str, Any] | None, trade_date: str, timestamp_utc: str) -> None:
        if last is None:
            return
        previous = (str(last.get("trade_date", "")), str(last.get("timestamp_utc", "")))
        if (trade_date, timestamp_utc) < previous:
            raise ValueError(f"append-only: ({trade_date}, {timestamp_utc}) es anterior al último registro {previous}")

    @staticmethod
    def _check_duplicate(records: list[dict[str, Any]], trade_date: str, ticker: str, strategy: str) -> None:
        for record in records:
            if (
                record.get("record_type") == SIGNAL
                and record.get("trade_date") == trade_date
                and record.get("ticker") == ticker
                and record.get("strategy") == strategy
            ):
                raise ValueError(f"duplicado: ya hay una señal ({trade_date}, {ticker}, {strategy}); usa force=True si el re-emit es intencionado")

    # ── lectura ─────────────────────────────────────────────────────────
    def _lines(self) -> list[str]:
        if not self.path.exists():
            return []
        return self.path.read_text(encoding="utf-8").splitlines()

    def _read_raw_strict(self) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        for index, line in enumerate(self._lines()):
            try:
                entry = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"línea {index} corrupta en {self.path}: {exc}") from exc
            if not isinstance(entry, dict) or not isinstance(entry.get("record_hash"), str):
                raise ValueError(f"línea {index} corrupta en {self.path}: falta record_hash")
            records.append(entry)
        return records

    def _read_tolerant(self) -> list[SignalRecord]:
        records: list[SignalRecord] = []
        for line in self._lines():
            try:
                entry = json.loads(line)
                if not isinstance(entry, dict):
                    continue
                records.append(SignalRecord.from_dict(entry))
            except (json.JSONDecodeError, TypeError, ValueError):
                continue
        return records

    def latest(self, ticker: str | None = None, n: int | None = None) -> list[SignalRecord]:
        """Últimas señales (no resoluciones), de la más reciente a la más antigua."""
        records = [record for record in self._read_tolerant() if record.record_type == SIGNAL]
        if ticker is not None:
            records = [record for record in records if record.ticker == ticker]
        if n is not None:
            records = records[-n:] if n > 0 else []
        return list(reversed(records))

    # ── integridad ─────────────────────────────────────────────────────
    def verify(self) -> dict[str, Any]:
        """Recorre el fichero recomputando cada hash y el enlace con el anterior.

        Devuelve ``{valid, n_records, first_broken_index, error}``. ``n_records``
        cuenta los registros verificados correctamente; si la cadena se rompe,
        es también el índice del primer registro roto. Detecta campos editados,
        líneas borradas y líneas reordenadas (el enlace ``prev_hash`` deja de
        cuadrar).
        """
        previous = GENESIS_HASH
        checked = 0
        for index, line in enumerate(self._lines()):
            try:
                entry = json.loads(line)
            except json.JSONDecodeError as exc:
                return _verification_failure(index, checked, f"línea {index} no es JSON válido: {exc}")
            if not isinstance(entry, dict):
                return _verification_failure(index, checked, f"línea {index} no es un objeto JSON")
            record: dict[str, Any] = entry
            stored = record.get("record_hash")
            if record.get("prev_hash") != previous:
                return _verification_failure(index, checked, f"cadena rota en la línea {index}: prev_hash no enlaza con la anterior")
            if not isinstance(stored, str) or compute_record_hash(record) != stored:
                return _verification_failure(index, checked, f"hash inválido en la línea {index}: el registro fue alterado")
            previous = stored
            checked += 1
        return {"valid": True, "n_records": checked, "first_broken_index": None, "error": None}


__all__ = [
    "GENESIS_HASH",
    "MARKET_CLOSE",
    "MARKET_TZ",
    "RESOLUTION",
    "SIGNAL",
    "SignalLedger",
    "SignalRecord",
    "canonical_json",
    "compute_record_hash",
    "is_pre_close",
]
