import asyncio
import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path

from plate_recognizer.services.demo_config_service import DemoConfigService


@dataclass(frozen=True)
class PlateLookupResult:
    """
    Outcome of a successful lookup.

    `plate` is the detection itself (None if the image didn't match anything we know).
    `confidence` never leaves this service - it's emitted in logs/metrics as observability
    metadata so the dashboards have a distribution to plot, but the recognize endpoint
    only returns the plate. The decision to trust a detection lives entirely here.
    """

    plate: str | None
    confidence: float


class PlateLookup:
    """
    Fake plate recognizer that mimics a real ML-based vendor.

    Recognizes a fixed set of mocked license plates and simulates the latency and occasional
    failures of a real Automatic License Plate Recognition vendor via DemoConfigService.
    """

    def __init__(self, config_path: Path, demo_config: DemoConfigService) -> None:
        """
        Load the {sha256 digest -> plate record} mapping into memory.
        """
        self._plates: dict[str, str | None] = json.loads(config_path.read_text(encoding="utf-8"))
        self._demo_config = demo_config

    async def lookup(self, image_bytes: bytes) -> PlateLookupResult:
        """
        Recognize the plate for an uploaded image.
        """

        # simulate a slow machine-learning system
        if self._demo_config.latency_ms > 0:
            await asyncio.sleep(self._demo_config.latency_ms / 1000.0)

        # simulate a fallible dependency
        if self._demo_config.error_rate > 0:
            if random.random() < self._demo_config.error_rate:
                raise RuntimeError("injected_failure")

        digest = hashlib.sha256(image_bytes).hexdigest()

        if digest not in self._plates:
            return PlateLookupResult(plate=None, confidence=0.0)

        return PlateLookupResult(
            plate=self._plates[digest],
            confidence=_synthetic_confidence(),
        )


def _synthetic_confidence() -> float:
    """Bimodal mix of two Gaussians, rounded to 2dp so histograms have a clean shape."""
    value = (
        random.gauss(mu=2.0, sigma=0.8)
        if random.random() < 0.5
        else random.gauss(mu=7.0, sigma=0.5)
    )
    return round(value, 2)
