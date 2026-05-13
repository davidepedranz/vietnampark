import time

from fastapi import FastAPI, Request, Response
from prometheus_client import Histogram
from starlette.middleware.base import RequestResponseEndpoint

_HTTP_REQUEST_DURATION = Histogram(
    name="vietnam_park_http_request_duration_seconds",
    documentation="HTTP request duration in seconds",
    labelnames=("method", "path", "status"),
)


def register_metrics_middleware(app: FastAPI) -> None:
    """
    Attach a middleware that observes HTTP request duration in a Prometheus histogram
    labelled by method, route template, and status code.
    """

    @app.middleware("http")
    async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            elapsed = time.perf_counter() - start
            _HTTP_REQUEST_DURATION.labels(
                method=request.method,
                path=_route_template(request),
                status=str(status_code),
            ).observe(elapsed)


def _route_template(request: Request) -> str:
    """
    Path label for the latency histogram. Prefer the parameterized
    route template (e.g. /api/me/reservations/{reservation_id}) so the
    histogram has bounded cardinality; fall back to the concrete URL
    path for requests that did not match a route (404s).
    """
    route = request.scope.get("route")
    template = getattr(route, "path", None)
    if isinstance(template, str):
        return template
    return request.url.path
