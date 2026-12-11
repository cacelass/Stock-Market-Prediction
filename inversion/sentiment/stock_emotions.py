"""stock_emotions.py — Investor emotion classification (StockEmotions, paper 2301.09279).

Lightweight, dependency-free implementation of the StockEmotions idea: map a
piece of financial text to one of twelve fine-grained investor emotions using
curated keyword lexicons. The original paper trains DistilBERT on 10k StockTwits
comments; here we provide a deterministic, lexicon-based surrogate that can run
without heavy ML dependencies and still exposes the same surface (emotion
labels, per-emotion scores, confidence) used to augment the VADER sentiment
feature.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Iterable, List, Dict, Tuple
import re

if TYPE_CHECKING:
    import pandas as pd

# Twelve fine-grained investor emotions (StockEmotions-inspired).
EMOTIONS: List[str] = [
    "optimism",
    "excitement",
    "euphoria",
    "anxiety",
    "fear",
    "panic",
    "capitulation",
    "depression",
    "hope",
    "relief",
    "confidence",
    "neutral",
]

# Keyword lexicons per emotion (lowercased). Multi-word phrases allowed.
_LEXICONS: Dict[str, List[str]] = {
    "optimism": ["optimistic", "bullish", "upside", "rally", "growth", "positive", "opportunity", "gains"],
    "excitement": ["excited", "moon", "rocket", "surge", "breakout", "soar", "skyrocket", "pump"],
    "euphoria": ["euphoric", "all-time high", "ath", "unstoppable", "to the moon", "mania", "fomo"],
    "anxiety": ["anxious", "worried", "nervous", "uncertain", "volatile", "jittery", "uneasy"],
    "fear": ["fear", "scared", "afraid", "dread", "crash", "plunge", "collapse", "risk"],
    "panic": ["panic", "sell off", "selloff", "bloodbath", "capitulate", "liquidate", "freefall"],
    "capitulation": ["capitulation", "give up", "throw in the towel", "surrender", "bottom"],
    "depression": ["depressed", "bearish", "doom", "gloom", "recession", "losses", "bleak", "pessimistic"],
    "hope": ["hope", "hopeful", "recovery", "rebound", "turnaround", "bottoming"],
    "relief": ["relief", "relieved", "stabilize", "calm", "cooled", "eased"],
    "confidence": ["confident", "strong", "solid", "robust", "resilient", "conviction"],
    "neutral": ["neutral", "flat", "sideways", "unchanged", "mixed"],
}


def _tokenize(text: str) -> List[str]:
    text = (text or "").lower()
    # keep multi-word phrases by replacing spaces in phrases handled separately
    return re.findall(r"[a-z0-9'\-]+", text)


def _count_emotions(text: str) -> Dict[str, int]:
    low = (text or "").lower()
    toks = _tokenize(text)
    counts = {e: 0 for e in EMOTIONS}
    # phrase matching
    for emo, words in _LEXICONS.items():
        for w in words:
            if " " in w:
                if w in low:
                    counts[emo] += 1
            else:
                counts[emo] += toks.count(w)
    return counts


@dataclass
class EmotionResult:
    emotion: str
    confidence: float
    scores: Dict[str, int] = field(default_factory=dict)


def classify(text: str) -> EmotionResult:
    """Classify a single text into one of the 12 emotions."""
    counts = _count_emotions(text)
    total = sum(counts.values())
    if total == 0:
        return EmotionResult(emotion="neutral", confidence=0.0, scores=counts)
    # pick max; tie-break by EMOTIONS order
    best = max(EMOTIONS, key=lambda e: (counts[e], -EMOTIONS.index(e)))
    conf = counts[best] / total
    return EmotionResult(emotion=best, confidence=float(conf), scores=counts)


def classify_batch(texts: Iterable[str]) -> List[EmotionResult]:
    return [classify(t) for t in texts]


def emotion_features(texts: Iterable[str]) -> "pd.DataFrame":
    """Return a DataFrame with one column per emotion (counts) for each text."""
    import pandas as pd
    rows = [_count_emotions(t) for t in texts]
    return pd.DataFrame(rows, columns=EMOTIONS)


def score_text(text: str) -> Tuple[str, float]:
    r = classify(text)
    return r.emotion, r.confidence


__all__ = ["EMOTIONS", "classify", "classify_batch", "emotion_features", "score_text", "EmotionResult"]
