import contextlib
import logging
from collections.abc import AsyncIterator

import sentry_sdk
from fastapi import FastAPI
from prometheus_client import make_asgi_app

from core.api.dependencies import ApiDependencies
from core.api.http.metrics import register_metrics_middleware
from core.api.routes.auth_router import create_auth_router
from core.api.routes.demo_router import create_demo_router
from core.api.routes.events_router import create_events_router
from core.api.routes.gate_router import create_gate_router
from core.api.routes.me_router import create_me_router
from core.api.routes.public_router import create_public_router
from core.shared.logging import configure_logging
from core.shared.settings import Settings

_LOGGER = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """
    Build the FastAPI application that serves the VietnamPark public API.

    Configures logging and optional Sentry, builds the shared `ApiDependencies`, attaches the
    metrics middleware and Prometheus mount, and wires every router under the `/api` prefix.
    """
    settings = Settings()

    configure_logging(
        service="api",
        level=settings.log_level,
        mode=settings.mode,
        loki_url=settings.loki_url,
    )
    if settings.sentry_dsn:
        sentry_sdk.init(dsn=settings.sentry_dsn, traces_sample_rate=0.0)

    dependencies = ApiDependencies.from_config(settings)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await dependencies.init()
        _LOGGER.info("api_started", extra={"port": settings.api_port})
        try:
            yield
        finally:
            await dependencies.shutdown()
            _LOGGER.info("api_stopped")

    app = FastAPI(title="VietnamPark API", lifespan=lifespan)
    register_metrics_middleware(app)

    for create_router in (
        create_public_router,
        create_auth_router,
        create_me_router,
        create_gate_router,
        create_events_router,
        create_demo_router,
    ):
        app.include_router(create_router(dependencies), prefix="/api")

    app.mount("/metrics", make_asgi_app())

    return app
