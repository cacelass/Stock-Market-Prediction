"""Regresion: kelly_market importa MAX_STAKE_PCT y MIN_STAKE_PCT de kelly.

El bug era un ImportError al importar inversion.risk.kelly_market porque
kelly.py habia perdido ambas constantes (definidas desde 5c653c4 con
MAX_STAKE_PCT=0.03 y MIN_STAKE_PCT=0.005).
"""

import pytest

from inversion.risk import kelly_market
from inversion.risk.kelly import MAX_STAKE_PCT, MIN_STAKE_PCT
from inversion.risk.kelly_market import SignalMC, kelly_multi_stake


def test_kelly_market_imports_and_constants_match_documented_defaults():
    assert kelly_market.MAX_STAKE_PCT == 0.03
    assert kelly_market.MIN_STAKE_PCT == 0.005
    assert MAX_STAKE_PCT == 0.03
    assert MIN_STAKE_PCT == 0.005


def test_kelly_multi_stake_smoke_uses_default_caps():
    sig = SignalMC(market="ou_over_25", asset_id="m1", p=0.55, odds=2.1)
    stakes = kelly_multi_stake([sig], None, bankroll=1000.0)
    assert len(stakes) == 1
    assert 0.0 < stakes[0] <= MAX_STAKE_PCT
    assert stakes[0] == pytest.approx(MIN_STAKE_PCT)
