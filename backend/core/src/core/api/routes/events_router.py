from fastapi import APIRouter, status
from fastapi.responses import Response

from core.api.dependencies import ApiDependencies
from core.shared.analytics.events import FrontendEvent


def create_events_router(dependencies: ApiDependencies) -> APIRouter:
    """
    Build the router that ingests typed frontend analytics events into the shared funnel.

    The discriminated union enforces shape at the route boundary; the tracker persists one
    row in `events` and emits one log line on the `analytics` logger. Identity fields (e.g.
    `user_id`) live on server-side events only and are not accepted from the client.
    """
    router = APIRouter(tags=["events"])

    @router.post("/events", status_code=status.HTTP_204_NO_CONTENT)
    async def ingest_event(event: FrontendEvent) -> Response:
        await dependencies.tracker.track_client_event(event)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
