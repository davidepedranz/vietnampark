from fastapi import APIRouter, Response, status
from pydantic import Field

from plate_recognizer.dependencies import PlateRecognizerDependencies
from plate_recognizer.helpers.immutable_model import ImmutableModel


class DemoConfigRequest(ImmutableModel):
    latency_ms: int | None = Field(default=None, ge=0, le=60_000)
    error_rate: float | None = Field(default=None, ge=0.0, le=1.0)


class DemoConfigResponse(ImmutableModel):
    latency_ms: int
    error_rate: float


def create_demo_router(dependencies: PlateRecognizerDependencies) -> APIRouter:
    """
    Build the router that lets the operator read and tweak the demo knobs (artificial latency
    and error rate) of the recognizer at runtime, so they can show the system under stress
    during the lecture.
    """
    router = APIRouter(prefix="/demo")

    @router.get("/config")
    async def get_demo_config() -> DemoConfigResponse:
        return DemoConfigResponse(
            latency_ms=dependencies.demo_config_service.latency_ms,
            error_rate=dependencies.demo_config_service.error_rate,
        )

    @router.post("/config", status_code=status.HTTP_204_NO_CONTENT)
    async def set_demo_config(body: DemoConfigRequest) -> Response:
        dependencies.demo_config_service.update(
            latency_ms=body.latency_ms,
            error_rate=body.error_rate,
        )

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
