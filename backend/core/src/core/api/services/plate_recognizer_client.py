import time

import httpx
from prometheus_client import Counter, Histogram

from core.shared.immutable_model import ImmutableModel

_PLATE_RECOGNIZER_REQUESTS = Counter(
    name="vietnam_park_plate_recognizer_requests_total",
    documentation="Outbound plate-recognizer requests by outcome",
    labelnames=("outcome",),
)

_PLATE_RECOGNIZER_REQUEST_DURATION = Histogram(
    name="vietnam_park_plate_recognizer_request_duration_seconds",
    documentation="Outbound plate-recognizer request duration in seconds",
)


class PlateRecognizerConfigUpdate(ImmutableModel):
    latency_ms: int | None = None
    error_rate: float | None = None


class PlateRecognizerConfigSnapshot(ImmutableModel):
    latency_ms: int
    error_rate: float


class PlateRecognizerClient:
    """
    Async HTTP client for the plate-recognizer service.

    Wraps `/recognize` and the demo knobs (`/demo/config`) behind a typed surface and records
    a prometheus counter (by outcome) and a latency histogram so cascading-failure demos can
    be read off the dashboards.
    """

    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout_seconds)

    async def recognize(self, image_bytes: bytes) -> str | None:
        start = time.perf_counter()
        outcome = "error"
        try:
            response = await self._client.post(
                "/recognize",
                files={"image": ("image.png", image_bytes, "image/png")},
            )
            response.raise_for_status()
            data = response.json()
            outcome = "success"
            return data.get("plate")
        except httpx.TimeoutException:
            outcome = "timeout"
            raise
        except httpx.HTTPError:
            outcome = "error"
            raise
        finally:
            elapsed = time.perf_counter() - start
            _PLATE_RECOGNIZER_REQUESTS.labels(outcome=outcome).inc()
            _PLATE_RECOGNIZER_REQUEST_DURATION.observe(elapsed)

    async def get_demo_config(self) -> PlateRecognizerConfigSnapshot:
        response = await self._client.get("/demo/config")
        response.raise_for_status()
        return PlateRecognizerConfigSnapshot.model_validate(response.json())

    async def set_demo_config(self, config: PlateRecognizerConfigUpdate) -> None:
        response = await self._client.post(
            "/demo/config",
            json=config.model_dump(mode="json", exclude_none=True),
        )
        response.raise_for_status()

    async def aclose(self) -> None:
        await self._client.aclose()
