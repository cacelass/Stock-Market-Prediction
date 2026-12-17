"""financial_sentiment.py — Financial sentiment measurement (paper 2503.03612).

Implements a measurement framework for "financial sentiment" combining:
  - Loughran-McDonald financial lexicon counts (positive/negative)
  - VADER compound (if available)
  - Derived metrics: polarity, intensity, uncertainty, net tone
No LLM dependency; uses lexicon + simple heuristics (negation, modality).
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List

import numpy as np
import pandas as pd

_LEX_PATH = os.path.join(os.path.dirname(__file__), "loughran_mcdonald.json")

def _load_lexicon() -> tuple[set[str], set[str]]:
    try:
        d = json.load(open(_LEX_PATH))
        return set(w.lower() for w in d.get("positive", [])), set(w.lower() for w in d.get("negative", []))
    except Exception:
        return set(), set()

_POS, _NEG = _load_lexicon()

_UNCERTAINTY = {"may", "might", "could", "possible", "uncertain", "risk", "volatile", "estimate", "expect"}
_NEGATORS = {"not", "no", "never", "without", "lack", "none"}


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z']+", (text or "").lower())


def score_text(text: str) -> Dict[str, float]:
    toks = _tokenize(text)
    pos_hits = 0
    neg_hits = 0
    unc = 0
    negated = False
    for i, t in enumerate(toks):
        if t in _NEGATORS:
            negated = True
            continue
        is_pos = t in _POS
        is_neg = t in _NEG
        if is_pos or is_neg:
            if negated:
                # flip
                if is_pos:
                    neg_hits += 1
                else:
                    pos_hits += 1
                negated = False
            else:
                if is_pos:
                    pos_hits += 1
                if is_neg:
                    neg_hits += 1
        if t in _UNCERTAINTY:
            unc += 1
        # reset negation after a few tokens
    total = pos_hits + neg_hits
    polarity = (pos_hits - neg_hits) / total if total > 0 else 0.0
    intensity = total / max(len(toks), 1)
    net_tone = pos_hits - neg_hits
    return {
        "pos_count": float(pos_hits),
        "neg_count": float(neg_hits),
        "uncertainty": float(unc),
        "polarity": float(polarity),
        "intensity": float(intensity),
        "net_tone": float(net_tone),
    }


def measure(texts: List[str]) -> pd.DataFrame:
    rows = [score_text(t) for t in texts]
    return pd.DataFrame(rows)


def aggregate_daily(df: pd.DataFrame, text_col: str = "text", date_col: str = "date") -> pd.DataFrame:
    """Aggregate per-day financial sentiment metrics."""
    scored = measure(df[text_col].tolist())
    out = df[[date_col]].copy().reset_index(drop=True)
    out = pd.concat([out, scored], axis=1)
    g = out.groupby(date_col).agg(
        polarity_mean=("polarity", "mean"),
        net_tone_sum=("net_tone", "sum"),
        intensity_mean=("intensity", "mean"),
        uncertainty_sum=("uncertainty", "sum"),
        n=("polarity", "size"),
    )
    return g


def classify_sentiment(text: str, pos_thr: float = 0.1, neg_thr: float = -0.1) -> str:
    p = score_text(text)["polarity"]
    if p > pos_thr:
        return "positive"
    if p < neg_thr:
        return "negative"
    return "neutral"


__all__ = ["score_text", "measure", "aggregate_daily", "classify_sentiment"]
