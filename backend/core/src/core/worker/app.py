import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

import sentry_sdk
from fastapi import FastAPI, Request, status
from fastapi.responses import Response
from prometheus_client import make_asgi_app

from core.shared.analytics.tracker import AnalyticsTracker
from core.shared.db.postgresql import PostgreSQL
from core.shared.db.repository import Repository
from core.shared.demo_config import WorkerDemoConfig
from core.shared.logging import configure_logging
from core.shared.settings import Settings
from core.worker.cars_inside import cars_inside_refresher
from core.worker.expiration import run_expiration
from core.worker.loop import expiration_loop
from core.worker.schemas import WorkerConfigBody, WorkerConfigResponse, WorkerRunBody

_LOGGER = logging.getLogger(__name__)


def create_worker_app() -> FastAPI:
    settings = Settings()
    configure_logging(
        service="worker",
        level=settings.log_level,
        mode=settings.mode,
        loki_url=settings.loki_url,
    )
    if settings.sentry_dsn:
        sentry_sdk.init(dsn=settings.sentry_dsn, traces_sample_rate=0.0)

    postgresql = PostgreSQL(settings.database_url)
    repository = Repository(postgresql)
    demo_config = WorkerDemoConfig()

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await postgresql.start()
        _LOGGER.info("worker_started", extra={"port": settings.worker_port})
        expiration_task = asyncio.create_task(
            expiration_loop(
                repository=repository,
                demo_config=demo_config,
                interval_seconds=settings.worker_interval_seconds,
            )
        )
        cars_inside_task = asyncio.create_task(cars_inside_refresher(repository))
        try:
            yield
        finally:
            for task in (expiration_task, cars_inside_task):
                task.cancel()
            for task in (expiration_task, cars_inside_task):
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            await postgresql.stop()
            _LOGGER.info("worker_stopped")

    app = FastAPI(title="VietnamPark Worker Admin", lifespan=lifespan)
    app.state.demo_config = demo_config
    app.state.repository = repository

    _register_routes(app)
    app.mount("/metrics", make_asgi_app())
    return app


def _register_routes(app: FastAPI) -> None:
    @app.get("/demo/config")
    async def get_demo_config(request: Request) -> WorkerConfigResponse:
        demo_config: WorkerDemoConfig = request.app.state.demo_config
        return WorkerConfigResponse(fail_runs=demo_config.fail_runs)

    @app.post("/demo/config", status_code=status.HTTP_204_NO_CONTENT)
    async def set_demo_config(body: WorkerConfigBody, request: Request) -> Response:
        demo_config: WorkerDemoConfig = request.app.state.demo_config
        demo_config.fail_runs = body.fail_runs
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post("/demo/run")
    async def trigger_run(request: Request) -> WorkerRunBody:
        repository: Repository = request.app.state.repository
        demo_config: WorkerDemoConfig = request.app.state.demo_config
        tracker = AnalyticsTracker(repository)
        try:
            result = await run_expiration(
                repository=repository,
                demo_config=demo_config,
                tracker=tracker,
            )
            return WorkerRunBody(
                expired_count=result.expired_count,
                duration_ms=result.duration_ms,
                success=result.success,
            )
        except Exception:
            return WorkerRunBody(expired_count=0, duration_ms=0.0, success=False)
