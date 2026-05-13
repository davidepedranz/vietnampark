import logging
import time

from fastapi import APIRouter, HTTPException, UploadFile, status

from plate_recognizer.dependencies import PlateRecognizerDependencies
from plate_recognizer.helpers.immutable_model import ImmutableModel

_LOGGER = logging.getLogger(__name__)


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
            duration_ms = (time.perf_counter() - started) * 1000.0
            _LOGGER.info(
                "recognize_request",
                extra={
                    "plate": None,
                    "confidence": 0.0,
                    "outcome": "error",
                    "duration_ms": round(duration_ms, 2),
                },
            )
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE) from exc

        duration_ms = (time.perf_counter() - started) * 1000.0
        outcome = "ok" if result.plate is not None else "no_match"
        _LOGGER.info(
            "recognize_request",
            extra={
                "plate": result.plate,
                "confidence": round(result.confidence, 4),
                "outcome": outcome,
                "duration_ms": round(duration_ms, 2),
            },
        )

        return RecognizeResponse(plate=result.plate)

    return router
