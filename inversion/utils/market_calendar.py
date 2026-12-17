"""Calendario de mercado NYSE (aproximación basada en reglas).

Implementa los festivos oficiales de la Bolsa de Nueva York con reglas
deterministas, sin dependencias nuevas (solo stdlib):

  - New Year's Day (1 ene)         - Martin Luther King (3er lunes de enero)
  - Washington's Birthday         - Good Friday (Viernes Santo, calculado)
    (3er lunes de febrero)         - Memorial Day (último lunes de mayo)
  - Juneteenth (19 jun, desde 2022, primer año en que la NYSE cerró)
  - Independence Day (4 jul)      - Labor Day (1er lunes de septiembre)
  - Thanksgiving (4º jueves nov)   - Christmas (25 dic)

Regla de observancia de la NYSE: un festivo en sábado se observa el viernes
anterior y uno en domingo el lunes siguiente. Dos casos particulares:

  - **New Year's Day es la excepción**: si el 1 de enero cae en sábado la
    NYSE NO cierra el viernes anterior (31 dic es día de trading, p. ej.
    31-dic-2021); si cae en domingo sí se observa el lunes 2.
  - **Juneteenth** solo cuenta desde 2022, así que en 2022 (19 jun, domingo)
    se observó el lunes 20-jun; en 2021 (sábado) el viernes 18-jun fue día de
    trading normal.

Qué NO se modela (limitación deliberada, es una aproximación rule-based):
  - Cierres extraordinarios y días de luto: 11-14 sep 2001 (9/11), huracán
    Sandy (29-30 oct 2012), luto por Reagan/Ford/Bush/Carter, etc.
  - Medias sesiones (early close a las 13:00 ET): Nochebuena, 3 de julio,
    Black Friday (SÍ es día de trading, solo media sesión), etc.
  - Cambios históricos de reglas anteriores a 1998 (p. ej. MLK no era
    festivo de la NYSE hasta 1998).

Con esas limitaciones, las reglas son fiables en el rango ~2010-2035; fuera
de ahí se mantienen matemáticamente válidas pero el histórico deja de estar
verificado.

Uso:
    >>> from datetime import date
    >>> from inversion.utils.market_calendar import is_trading_day, next_trading_day
    >>> is_trading_day(date(2024, 7, 4))   # Independence Day
    False
    >>> next_trading_day(date(2024, 7, 3))
    datetime.date(2024, 7, 5)
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import lru_cache


def _as_date(day: date | datetime) -> date:
    """Normaliza datetime/pd.Timestamp a date (los festivos son fechas)."""
    return day.date() if isinstance(day, datetime) else day


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """n-ésimo `weekday` (0=lunes) del mes (n=1 el primero)."""
    first = date(year, month, 1)
    first += timedelta(days=(weekday - first.weekday()) % 7)
    return first + timedelta(weeks=n - 1)


def _last_weekday(year: int, month: int, weekday: int) -> date:
    """Último `weekday` (0=lunes) del mes."""
    nxt = date(year + (month // 12), (month % 12) + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _easter_sunday(year: int) -> date:
    """Domingo de Pascua del calendario gregoriano.

    Algoritmo gregoriano anónimo (también atribuido a Meeus-Jones-Butcher):
    solo aritmética entera, sin tablas ni dependencias.
    """
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month, day = divmod(h + ell - 7 * m + 114, 31)
    return date(year, month, day + 1)


@lru_cache(maxsize=None)
def _holidays(year: int) -> frozenset[date]:
    """Festivos observados en `year` (frozenset para poder cachear sin mutar)."""
    days: set[date] = set()

    def observe(day: date, *, saturday: bool = True) -> None:
        """Añade la fecha observada por la NYSE (sáb->vie, dom->lun)."""
        if day.weekday() == 5:  # sábado
            if saturday:
                days.add(day - timedelta(days=1))
        elif day.weekday() == 6:  # domingo
            days.add(day + timedelta(days=1))
        else:
            days.add(day)

    # New Year's Day: si cae en sábado NO se observa el viernes anterior.
    observe(date(year, 1, 1), saturday=False)
    days.add(_nth_weekday(year, 1, 0, 3))  # MLK
    days.add(_nth_weekday(year, 2, 0, 3))  # Washington's Birthday
    days.add(_easter_sunday(year) - timedelta(days=2))  # Good Friday
    days.add(_last_weekday(year, 5, 0))  # Memorial Day
    if year >= 2022:  # primer año en que la NYSE cerró por Juneteenth
        observe(date(year, 6, 19))
    observe(date(year, 7, 4))  # Independence Day
    days.add(_nth_weekday(year, 9, 0, 1))  # Labor Day
    days.add(_nth_weekday(year, 11, 3, 4))  # Thanksgiving
    observe(date(year, 12, 25))  # Christmas
    return frozenset(days)


def nyse_holidays(year: int) -> set[date]:
    """Festivos de la NYSE observados en `year` (fechas de cierre completo)."""
    return set(_holidays(year))


def is_trading_day(day: date | datetime) -> bool:
    """True si `day` es un día de sesión NYSE (laborable y no festivo)."""
    d = _as_date(day)
    return d.weekday() < 5 and d not in _holidays(d.year)


def next_trading_day(day: date | datetime) -> date:
    """Primer día de trading ESTRICTAMENTE posterior a `day`."""
    d = _as_date(day) + timedelta(days=1)
    while not is_trading_day(d):
        d += timedelta(days=1)
    return d


def trading_days(start: date | datetime, end: date | datetime) -> list[date]:
    """Días de trading NYSE en el rango cerrado [start, end] (vacío si end < start)."""
    start, end = _as_date(start), _as_date(end)
    days: list[date] = []
    current = start
    while current <= end:
        if is_trading_day(current):
            days.append(current)
        current += timedelta(days=1)
    return days
