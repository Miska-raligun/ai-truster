"""Lightweight, dependency-free text detector.

This is intentionally a heuristic, not an ML model. It exists so the auto_detect
flow has a working detector out-of-the-box and is replaced by ``text_gptzero.py``
when ``GPTZERO_API_KEY`` is set. Verdicts are deterministic given the same
input — handy for tests, useless for serious use.

Heuristic combines:
  - average sentence length variance (low variance ~ AI)
  - lexical diversity (TTR)
  - punctuation entropy
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .base import DetectionOutcome, Detector

_SENTENCE_RE = re.compile(r"[.!?]+\s+")
_TOKEN_RE = re.compile(r"\b\w+\b", re.UNICODE)


def _safe_decode(b: bytes) -> str:
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


def _score(text: str) -> tuple[float, dict]:
    sentences = [s.strip() for s in _SENTENCE_RE.split(text) if s.strip()]
    tokens = [t.lower() for t in _TOKEN_RE.findall(text)]

    if len(tokens) < 25 or len(sentences) < 2:
        return 0.5, {"reason": "input_too_short", "tokens": len(tokens), "sentences": len(sentences)}

    lengths = [len(_TOKEN_RE.findall(s)) for s in sentences]
    mean_len = sum(lengths) / len(lengths)
    variance = sum((l - mean_len) ** 2 for l in lengths) / len(lengths)
    cv = math.sqrt(variance) / mean_len if mean_len else 0.0

    ttr = len(set(tokens)) / len(tokens)

    punct = Counter(ch for ch in text if ch in ",;:—()-\"'")
    total_punct = sum(punct.values()) or 1
    entropy = -sum((c / total_punct) * math.log2(c / total_punct) for c in punct.values())

    # Crude composite. Higher = more AI-like.
    ai_score = 0.5 * (1 - min(cv, 1.0)) + 0.3 * (1 - min(ttr * 1.4, 1.0)) + 0.2 * (1 - min(entropy / 3.0, 1.0))
    ai_score = max(0.0, min(1.0, ai_score))
    return ai_score, {
        "sentence_length_cv": round(cv, 3),
        "type_token_ratio": round(ttr, 3),
        "punct_entropy": round(entropy, 3),
        "tokens": len(tokens),
        "sentences": len(sentences),
    }


def _verdict(ai_score: float) -> str:
    if ai_score >= 0.7:
        return "likely_ai"
    if ai_score <= 0.3:
        return "likely_human"
    return "inconclusive"


class HeuristicTextDetector(Detector):
    name = "ai-truster/text-heuristic@1"

    async def detect(self, *, file_bytes: bytes, mime_type: str, filename: str) -> DetectionOutcome:
        text = _safe_decode(file_bytes)
        ai_score, features = _score(text)
        verdict = _verdict(ai_score)
        confidence = abs(ai_score - 0.5) * 2
        return DetectionOutcome(
            provider=self.name,
            verdict=verdict,
            confidence=round(confidence, 3),
            score_ai=round(ai_score, 3),
            raw={"features": features, "score_ai": round(ai_score, 3)},
        )
