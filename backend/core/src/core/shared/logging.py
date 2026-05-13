import json
import logging
import queue
import sys
import threading
import time
import urllib.request
from urllib.error import URLError

import sentry_sdk
import structlog
from structlog.contextvars import merge_contextvars

from core.shared.settings import RunMode


def configure_logging(
    *,
    service: str,
    level: str = "INFO",
    mode: RunMode = RunMode.LECTURE,
    loki_url: str | None = None,
) -> None:
    """
    Wire stdlib logging to a structlog-rendered logfmt stream on stdout.

    Call once per process at startup. After this runs, every `logging.getLogger`
    in the process - ours, uvicorn, asyncpg, httpx - flows through the same
    formatter and lands on stdout as one logfmt line per record.

    In `dev` and `exercise` modes the backend runs on the host. Promtail in the
    compose stack discovers logs via the Docker socket, so host-side stdout
    is invisible to it and Loki dashboards stay empty. To close that gap we
    additionally attach an in-process handler that pushes the same logfmt
    lines to Loki's HTTP API. In `lecture` mode this is unnecessary (and
    counter-productive: it would duplicate every line) so we skip it.
    """
    log_level = getattr(logging, level.upper(), logging.INFO)

    pre_chain = [
        structlog.stdlib.ExtraAdder(),
        merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _constant("service", service),
        _capture_sentry_event_id,
        structlog.processors.format_exc_info,
    ]

    # LogfmtRenderer emits standard `key=value key="quoted value"` output that
    # Loki's logfmt parser handles natively. KeyValueRenderer (structlog's
    # default) wraps every string in single quotes via repr(), which forces
    # ugly LogQL like `username="'mario.rossi'"` - not what we want to teach.
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=pre_chain,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.LogfmtRenderer(
                key_order=["timestamp", "level", "service", "logger", "event"],
                drop_missing=True,
            ),
        ],
    )

    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)
    handlers: list[logging.Handler] = [stdout_handler]

    if mode in {RunMode.DEV, RunMode.EXERCISE} and loki_url:
        # Same formatter -> same line body Promtail would have shipped, so
        # LogQL queries (`{service="api"} | logfmt | level="error"`) match
        # across run modes.
        loki_handler = LokiHandler(url=loki_url, service=service)
        loki_handler.setFormatter(formatter)
        handlers.append(loki_handler)

    root = logging.getLogger()
    root.handlers = handlers
    root.setLevel(log_level)


def _constant(key: str, value: str):
    def processor(_logger, _method_name, event_dict):
        event_dict[key] = value
        return event_dict

    return processor


def _capture_sentry_event_id(_logger, _method_name, event_dict):
    # Sentry's logging integration does not see our logfmt stdout pipeline, so
    # the log line and the Sentry event would otherwise live in parallel
    # universes. When the caller attached exc_info, capture the exception here
    # and pin the resulting event id on the log line - operators jump from a
    # Loki line to the matching Sentry event via this field.
    exc_info = event_dict.get("exc_info")
    if not exc_info or not sentry_sdk.get_client().is_active():
        return event_dict
    event_id = sentry_sdk.capture_exception(exc_info if exc_info is not True else None)
    if event_id:
        event_dict["sentry_event_id"] = event_id
    return event_dict


class LokiHandler(logging.Handler):
    """
    Push formatted log records to Loki's HTTP push API in a background thread.

    Only used when the backend runs outside the compose stack (host modes),
    where Promtail's docker_sd discovery cannot reach our stdout. We mirror
    Promtail's labeling: a single `service` stream label, with everything
    else (`level`, `logger`, ...) left inside the logfmt line for LogQL
    parsers to pull out. That keeps dashboards and alert rules identical
    across run modes.

    The handler enqueues records and ships them from a daemon thread so a
    slow or down Loki never blocks the application. Overflow and network
    errors are swallowed: stdout is the source of truth, Loki is best-effort.
    """

    # Sentinel queue size: large enough to absorb a burst, small enough that
    # an actually-broken Loki shows up as dropped lines rather than RAM growth.
    _QUEUE_MAX = 10_000

    def __init__(
        self,
        *,
        url: str,
        service: str,
        batch_max: int = 100,
        flush_interval: float = 1.0,
    ) -> None:
        super().__init__()
        self._endpoint = url.rstrip("/") + "/loki/api/v1/push"
        self._service = service
        self._batch_max = batch_max
        self._flush_interval = flush_interval
        self._queue: queue.Queue[tuple[int, str] | None] = queue.Queue(maxsize=self._QUEUE_MAX)
        self._thread = threading.Thread(target=self._run, name="loki-shipper", daemon=True)
        self._thread.start()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            line = self.format(record)
            # Loki expects a nanosecond epoch as a string.
            ts_ns = int(record.created * 1_000_000_000)
            self._queue.put_nowait((ts_ns, line))
        except queue.Full:
            # Drop on overflow rather than block the caller; the line is
            # still on stdout via the sibling StreamHandler.
            pass
        except Exception:
            self.handleError(record)

    def _run(self) -> None:
        pending: list[tuple[int, str]] = []
        last_flush = time.monotonic()
        while True:
            timeout = max(0.0, self._flush_interval - (time.monotonic() - last_flush))
            try:
                item = self._queue.get(timeout=timeout)
            except queue.Empty:
                item = None
            if item is not None:
                pending.append(item)
            full = len(pending) >= self._batch_max
            stale = pending and time.monotonic() - last_flush >= self._flush_interval
            if full or stale:
                self._flush(pending)
                pending = []
                last_flush = time.monotonic()

    def _flush(self, batch: list[tuple[int, str]]) -> None:
        body = {
            "streams": [
                {
                    "stream": {"service": self._service},
                    "values": [[str(ts_ns), line] for ts_ns, line in batch],
                }
            ]
        }
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(  # noqa: S310 - fixed-scheme http push to local Loki
            self._endpoint,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=2.0):  # noqa: S310
                pass
        except URLError, TimeoutError, OSError:
            # Best-effort: if Loki is down, slow, or unreachable, drop the
            # batch rather than back the queue up. Stdout still has the copy.
            pass
