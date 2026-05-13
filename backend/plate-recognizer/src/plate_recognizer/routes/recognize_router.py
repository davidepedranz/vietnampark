from fastapi import APIRouter, HTTPException, UploadFile, status

from plate_recognizer.dependencies import PlateRecognizerDependencies
from plate_recognizer.helpers.immutable_model import ImmutableModel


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

        try:
            result = await dependencies.plate_lookup.lookup(image_bytes)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE) from exc

        return RecognizeResponse(plate=result.plate)

    return router
