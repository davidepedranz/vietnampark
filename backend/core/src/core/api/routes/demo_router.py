import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, status
from fastapi.responses import Response

from core.api.dependencies import ApiDependencies
from core.api.http.auth import make_require_admin
from core.api.services.load_runner import LoadJobStarted, LoadTarget
from core.api.services.plate_recognizer_client import PlateRecognizerConfigUpdate
from core.api.services.worker_client import WorkerConfigUpdate
from core.shared.db.seed import BIG_SCALE, NORMAL_SCALE, seed as seed_database
from core.shared.immutable_model import ImmutableModel
from core.shared.models.session import Session
from core.shared.models.user import User

_LOGGER = logging.getLogger(__name__)


class DemoStatusRequest(ImmutableModel):
    plates: tuple[str, ...] = ()


class DemoStatusEntry(ImmutableModel):
    plate: str
    registered: bool
    username: str | None
    currently_inside: bool


class DemoStatusResponse(ImmutableModel):
    plates: tuple[DemoStatusEntry, ...]


class PlateRecognizerConfigRequest(ImmutableModel):
    latency_ms: int | None = None
    error_rate: float | None = None


class PlateRecognizerConfigResponse(ImmutableModel):
    latency_ms: int
    error_rate: float


class WorkerConfigRequest(ImmutableModel):
    fail_runs: bool


class WorkerConfigResponse(ImmutableModel):
    fail_runs: bool


class LoadSpikeRequest(ImmutableModel):
    target: LoadTarget
    n: int = 200
    concurrency: int = 20


class LoadBurstRequest(ImmutableModel):
    target: LoadTarget
    rps: float = 20.0
    duration_seconds: float = 30.0


class LoadStartedResponse(ImmutableModel):
    job: LoadJobStarted


class WorkerRunResponse(ImmutableModel):
    expired_count: int
    duration_ms: float
    success: bool


def create_demo_router(dependencies: ApiDependencies) -> APIRouter:
    """
    Build the admin-only router that powers the backoffice controls: plate lookups, plate-
    recognizer and worker demo knobs, synthetic traffic generation, reset, and seed.
    """
    require_admin = make_require_admin(dependencies)
    router = APIRouter(
        tags=["demo"],
        dependencies=[Depends(require_admin)],
    )

    @router.get("/demo/status")
    async def get_status(query: Annotated[DemoStatusRequest, Query()]) -> DemoStatusResponse:
        normalized = [p.strip().upper() for p in query.plates if p and p.strip()]

        users = await dependencies.repository.get_users_by_plates(normalized)
        inside = await dependencies.repository.list_currently_inside_plates_among(normalized)

        return DemoStatusResponse(
            plates=tuple(
                DemoStatusEntry(
                    plate=plate,
                    registered=plate in users,
                    username=users[plate].username if plate in users else None,
                    currently_inside=plate in inside,
                )
                for plate in normalized
            )
        )

    @router.get("/demo/config/plate-recognizer")
    async def get_plate_recognizer_config() -> PlateRecognizerConfigResponse:
        snapshot = await dependencies.plate_recognizer.get_demo_config()

        return PlateRecognizerConfigResponse(
            latency_ms=snapshot.latency_ms,
            error_rate=snapshot.error_rate,
        )

    @router.post("/demo/config/plate-recognizer", status_code=status.HTTP_204_NO_CONTENT)
    async def set_plate_recognizer_config(body: PlateRecognizerConfigRequest) -> Response:
        config = PlateRecognizerConfigUpdate(latency_ms=body.latency_ms, error_rate=body.error_rate)
        await dependencies.plate_recognizer.set_demo_config(config)

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/demo/config/worker")
    async def get_worker_config() -> WorkerConfigResponse:
        snapshot = await dependencies.worker.get_demo_config()
        return WorkerConfigResponse(fail_runs=snapshot.fail_runs)

    @router.post("/demo/config/worker", status_code=status.HTTP_204_NO_CONTENT)
    async def set_worker_config(body: WorkerConfigRequest) -> Response:
        await dependencies.worker.set_demo_config(WorkerConfigUpdate(fail_runs=body.fail_runs))
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.post("/demo/crash")
    async def crash() -> Response:
        """
        Deliberately raise an unhandled exception so Sentry's FastAPI integration
        captures it.

        Used by the backoffice to demo backend-side error reporting alongside the
        frontend crash card. The matching log line goes out with a
        `sentry_event_id` so operators can pivot from Loki to the Sentry event.
        """
        raise RuntimeError(
            "Backend crash triggered from the backoffice. This is the planted demo error."
        )

    @router.post("/demo/worker/run")
    async def trigger_worker_run() -> WorkerRunResponse:
        result = await dependencies.worker.trigger_run()
        return WorkerRunResponse(
            expired_count=result.expired_count,
            duration_ms=result.duration_ms,
            success=result.success,
        )

    @router.post("/demo/load/spike", status_code=status.HTTP_202_ACCEPTED)
    async def start_load_spike(
        body: LoadSpikeRequest, background_tasks: BackgroundTasks
    ) -> LoadStartedResponse:
        background_tasks.add_task(
            dependencies.load.run_spike,
            target=body.target,
            n=body.n,
            concurrency=body.concurrency,
        )
        return LoadStartedResponse(job=LoadJobStarted(target=body.target, shape="spike"))

    @router.post("/demo/load/burst", status_code=status.HTTP_202_ACCEPTED)
    async def start_load_burst(
        body: LoadBurstRequest, background_tasks: BackgroundTasks
    ) -> LoadStartedResponse:
        background_tasks.add_task(
            dependencies.load.run_burst,
            target=body.target,
            rps=body.rps,
            duration_seconds=body.duration_seconds,
        )
        return LoadStartedResponse(job=LoadJobStarted(target=body.target, shape="burst"))

    @router.post("/demo/reset", status_code=status.HTTP_204_NO_CONTENT)
    async def reset() -> Response:
        _LOGGER.info("demo_reset", extra={"at": datetime.now(UTC).isoformat()})

        await dependencies.repository.reset_all()
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.post("/demo/seed", status_code=status.HTTP_204_NO_CONTENT)
    async def seed(
        admin: Annotated[User, Depends(require_admin)],
        scale: Annotated[str, Query()] = "normal",
        authorization: Annotated[str | None, Header()] = None,
    ) -> Response:
        seed_scale = BIG_SCALE if scale == "big" else NORMAL_SCALE

        _LOGGER.info(
            "demo_seed",
            extra={"at": datetime.now(UTC).isoformat(), "scale": seed_scale.name},
        )

        # require_admin already validated the header shape.
        assert authorization is not None
        token = authorization.split(None, 1)[1].strip()

        await asyncio.shield(
            seed_database(
                postgresql=dependencies.postgresql,
                repository=dependencies.repository,
                settings=dependencies.settings,
                scale=seed_scale,
            )
        )

        # Seed wipes users + sessions, including the caller's. Re-create the
        # admin row and rebind the same bearer token so the response leaves
        # the client logged in instead of stranding them at the login overlay.
        restored = await dependencies.repository.create_user(admin.username)
        now = datetime.now(UTC)
        await dependencies.repository.create_session(
            Session(
                token=token,
                user_id=restored.id,
                created_at=now,
                expires_at=now + timedelta(minutes=dependencies.settings.session_lifetime_minutes),
            )
        )

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
