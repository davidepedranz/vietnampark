import logging
import time

from fastapi import APIRouter, HTTPException, UploadFile, status
from prometheus_client import Counter, Histogram

from plate_recognizer.dependencies import PlateRecognizerDependencies
from plate_recognizer.helpers.immutable_model import ImmutableModel

_LOGGER = logging.getLogger(__name__)

_RECOGNIZE_REQUESTS = Counter(
    name="plate_recognizer_requests_total",
    documentation="Total /recognize requests served, by outcome.",
    labelnames=("outcome",),
)

_RECOGNIZE_REQUEST_DURATION = Histogram(
    name="plate_recognizer_request_duration_seconds",
    documentation="Latency of /recognize requests in seconds.",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)


class RecognizeResponse(ImmutableModel):
    plate: str | None


def create_recognize_router(dependencies: PlateRecognizerDependencies) -> APIRouter:
    """
    Build the router that exposes POST /recognize endpoint.
    """

    router = APIRouter()

    @router.post("/recognize")
    async def recognize(image: UploadFile) -> RecognizeResponse:
        image_bytes = await image.read()
        started = time.perf_counter()

        try:
            result = await dependencies.plate_lookup.lookup(image_bytes)
        except Exception as exc:
            elapsed = time.perf_counter() - started
            _RECOGNIZE_REQUESTS.labels(outcome="error").inc()
            _RECOGNIZE_REQUEST_DURATION.observe(elapsed)
            _LOGGER.info(
                "recognize_request",
                extra={
                    "plate": None,
                    "confidence": 0.0,
                    "outcome": "error",
                    "duration_ms": round(elapsed * 1000.0, 2),
                },
            )
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE) from exc

        elapsed = time.perf_counter() - started
        outcome = "ok" if result.plate is not None else "no_match"
        _RECOGNIZE_REQUESTS.labels(outcome=outcome).inc()
        _RECOGNIZE_REQUEST_DURATION.observe(elapsed)
        _LOGGER.info(
            "recognize_request",
            extra={
                "plate": result.plate,
                "confidence": round(result.confidence, 4),
                "outcome": outcome,
                "duration_ms": round(elapsed * 1000.0, 2),
            },
        )

        return RecognizeResponse(plate=result.plate)

    return router
