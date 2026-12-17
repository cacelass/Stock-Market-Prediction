from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from inversion.utils.market_calendar import (
    is_trading_day,
    next_trading_day,
    nyse_holidays,
    trading_days,
)

# --- Festivos concretos conocidos ---


@pytest.mark.parametrize(
    ("holiday", "neighbor"),
    [
        (date(2024, 7, 4), date(2024, 7, 5)),  # Independence Day (jueves)
        (date(2024, 1, 15), date(2024, 1, 16)),  # MLK (3er lunes enero)
        (date(2024, 2, 19), date(2024, 2, 20)),  # Washington's Birthday
        (date(2024, 5, 27), date(2024, 5, 28)),  # Memorial Day
        (date(2024, 6, 19), date(2024, 6, 20)),  # Juneteenth (desde 2022)
        (date(2024, 9, 2), date(2024, 9, 3)),  # Labor Day
        (date(2024, 11, 28), date(2024, 11, 29)),  # Thanksgiving
        (date(2024, 12, 25), date(2024, 12, 26)),  # Christmas
    ],
)
def test_known_holidays_are_not_trading_days(holiday, neighbor):
    assert not is_trading_day(holiday)
    assert is_trading_day(neighbor)


@pytest.mark.parametrize(
    ("year", "good_friday"),
    [
        (2011, date(2011, 4, 22)),
        (2019, date(2019, 4, 19)),
        (2024, date(2024, 3, 29)),
        (2025, date(2025, 4, 18)),
        (2026, date(2026, 4, 3)),
    ],
)
def test_good_friday_from_easter_algorithm(year, good_friday):
    assert good_friday in nyse_holidays(year)
    assert not is_trading_day(good_friday)
    assert is_trading_day(good_friday - timedelta(days=1))  # jueves santo sí cotiza


def test_weekends_are_not_trading_days():
    # 2024-01-13 sábado, 2024-01-14 domingo
    assert not is_trading_day(date(2024, 1, 13))
    assert not is_trading_day(date(2024, 1, 14))
    assert is_trading_day(date(2024, 1, 12))  # viernes


# --- Observancia sábado/domingo ---


def test_christmas_saturday_observed_friday():
    # 25-dic-2021 sábado -> NYSE cierra el viernes 24.
    assert date(2021, 12, 24) in nyse_holidays(2021)
    assert not is_trading_day(date(2021, 12, 24))
    assert is_trading_day(date(2021, 12, 23))


def test_july_fourth_weekend_observance():
    # 2020 sábado -> viernes 3; 2021 domingo -> lunes 5.
    assert not is_trading_day(date(2020, 7, 3))
    assert not is_trading_day(date(2021, 7, 5))
    assert is_trading_day(date(2021, 7, 6))


def test_new_years_day_saturday_is_not_observed_on_friday():
    # Excepción NYSE: 1-ene-2022 sábado -> 31-dic-2021 (viernes) SÍ cotiza.
    assert is_trading_day(date(2021, 12, 31))
    assert is_trading_day(date(2022, 1, 3))


def test_new_years_day_sunday_observed_monday():
    # 1-ene-2023 domingo -> lunes 2 cerrado.
    assert date(2023, 1, 2) in nyse_holidays(2023)
    assert not is_trading_day(date(2023, 1, 2))
    assert is_trading_day(date(2023, 1, 3))


def test_juneteenth_only_since_2022():
    # 19-jun-2021 sábado: aún no era festivo NYSE -> viernes 18 cotiza.
    assert is_trading_day(date(2021, 6, 18))
    assert date(2021, 6, 19) not in nyse_holidays(2021)
    # 2022: domingo 19 -> lunes 20 cerrado (primer año observado).
    assert not is_trading_day(date(2022, 6, 20))
    # 2027: sábado -> viernes 18 observado.
    assert not is_trading_day(date(2027, 6, 18))


def test_black_friday_is_a_trading_day():
    # Media sesión (13:00 ET) pero SÍ es día de trading; las medias
    # sesiones no se modelan.
    assert is_trading_day(date(2024, 11, 29))
    assert is_trading_day(date(2024, 12, 24))  # Nochebuena: early close, pero cotiza


# --- next_trading_day / trading_days ---


def test_next_trading_day_plain_weekend():
    assert next_trading_day(date(2024, 1, 12)) == date(2024, 1, 16)  # vie -> martes (MLK lunes 15)


def test_next_trading_day_skips_holiday():
    assert next_trading_day(date(2024, 7, 3)) == date(2024, 7, 5)  # jueves 4 festivo


def test_next_trading_day_across_holiday_weekend():
    # Viernes 1-jul-2022 post-close: sáb/dom + lunes 4-jul festivo -> martes 5.
    assert date(2022, 7, 4) in nyse_holidays(2022)
    assert next_trading_day(date(2022, 7, 1)) == date(2022, 7, 5)


def test_next_trading_day_across_christmas_weekend():
    # Jueves 23-dic-2021 -> viernes 24 observado, sáb/dom, lunes 27.
    assert next_trading_day(date(2021, 12, 23)) == date(2021, 12, 27)


def test_trading_days_range_excludes_holiday_and_weekend():
    days = trading_days(date(2024, 7, 1), date(2024, 7, 8))
    assert days == [
        date(2024, 7, 1),
        date(2024, 7, 2),
        date(2024, 7, 3),
        date(2024, 7, 5),
        date(2024, 7, 8),
    ]


def test_trading_days_empty_when_end_before_start():
    assert trading_days(date(2024, 7, 8), date(2024, 7, 1)) == []


@pytest.mark.parametrize("year", range(2010, 2036))
def test_trading_days_per_year_sanity(year):
    # ~252 sesiones al año. La aproximación no modela cierres extraordinarios
    # (Sandy 2012, luto 2025...) así que se tolera ±10.
    n = len(trading_days(date(year, 1, 1), date(year, 12, 31)))
    assert abs(n - 252) <= 10, (year, n)


def test_holidays_per_year_are_plausible():
    # Entre 9 y 10 festivos completos por año (Juneteenth desde 2022; 2022
    # tuvo 9 porque el 1-ene cayó en sábado y no se observa el viernes previo).
    assert len(nyse_holidays(2021)) == 9
    assert len(nyse_holidays(2022)) == 9
    assert len(nyse_holidays(2023)) == 10
    assert len(nyse_holidays(2024)) == 10


def test_accepts_datetime_and_timestamp_like_dates():
    # datetime/pd.Timestamp se normalizan a date (mismo resultado que date).
    assert not is_trading_day(datetime(2024, 7, 4, 12, 0))
    assert not is_trading_day(pd.Timestamp("2024-07-04"))
    assert next_trading_day(pd.Timestamp("2024-07-03")) == date(2024, 7, 5)
