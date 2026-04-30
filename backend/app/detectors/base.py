from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class DetectionOutcome:
    provider: str
    verdict: str  # likely_human | likely_ai | mixed | inconclusive
    confidence: float
    score_ai: float
    raw: dict


class Detector(ABC):
    name: str

    @abstractmethod
    async def detect(self, *, file_bytes: bytes, mime_type: str, filename: str) -> DetectionOutcome:
        ...
