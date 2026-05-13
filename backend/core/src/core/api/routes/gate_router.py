from fastapi import APIRouter, Depends, UploadFile, status
from fastapi.responses import Response

from core.api.dependencies import ApiDependencies
from core.api.http.auth import make_require_api_key
from core.shared.immutable_model import ImmutableModel
from core.shared.models.gate_decision import GateDecision


class GateEntryResponse(ImmutableModel):
    decision: GateDecision


def create_gate_router(dependencies: ApiDependencies) -> APIRouter:
    """
    Build the router that the gate hardware calls into with an uploaded image, gated by an
    `X-API-Key` header so unauthenticated cameras cannot post entries.
    """

    require_gate_api_key = make_require_api_key(dependencies)
    router = APIRouter(
        tags=["gate"],
        dependencies=[Depends(require_gate_api_key)],
    )

    @router.post("/gate/entry")
    async def gate_entry(image: UploadFile) -> GateEntryResponse:
        image_bytes = await image.read()
        decision = await dependencies.gate.process_entry(image_bytes)
        return GateEntryResponse(decision=decision)

    @router.post("/gate/exit", status_code=status.HTTP_204_NO_CONTENT)
    async def gate_exit(image: UploadFile) -> Response:
        image_bytes = await image.read()
        await dependencies.gate.process_exit(image_bytes)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
