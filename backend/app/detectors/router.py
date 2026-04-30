"""Pick the best-fit detector(s) for a given mime/file."""
from __future__ import annotations

import asyncio

from .base import DetectionOutcome, Detector
from .text_heuristic import HeuristicTextDetector

_TEXT_MIMES = {
    "text/plain",
    "text/markdown",
    "text/x-markdown",
    "application/json",
    "text/csv",
    "text/html",
    "application/xml",
    "text/xml",
}


def _detectors_for(mime_type: str, filename: str) -> list[Detector]:
    mt = (mime_type or "").lower()
    if mt.startswith("text/") or mt in _TEXT_MIMES:
        return [HeuristicTextDetector()]
    if filename.lower().endswith((".txt", ".md", ".csv", ".json")):
        return [HeuristicTextDetector()]
    return []


async def run_detectors(*, file_bytes: bytes, mime_type: str, filename: str) -> list[DetectionOutcome]:
    detectors = _detectors_for(mime_type, filename)
    if not detectors:
        return []
    return list(
        await asyncio.gather(
            *(d.detect(file_bytes=file_bytes, mime_type=mime_type, filename=filename) for d in detectors)
        )
    )


def aggregate(outcomes: list[DetectionOutcome]) -> dict:
    if not outcomes:
        return {
            "verdict": "inconclusive",
            "confidence": 0.0,
            "providers": [],
            "note": "No detector available for this content type",
        }

    score_ai = sum(o.score_ai for o in outcomes) / len(outcomes)
    confidence = sum(o.confidence for o in outcomes) / len(outcomes)
    if score_ai >= 0.7:
        verdict = "likely_ai"
    elif score_ai <= 0.3:
        verdict = "likely_human"
    elif 0.4 <= score_ai <= 0.6:
        verdict = "mixed"
    else:
        verdict = "inconclusive"

    return {
        "verdict": verdict,
        "confidence": round(confidence, 3),
        "score_ai": round(score_ai, 3),
        "providers": [
            {
                "name": o.provider,
                "verdict": o.verdict,
                "confidence": o.confidence,
                "score_ai": o.score_ai,
                "raw": o.raw,
            }
            for o in outcomes
        ],
    }
