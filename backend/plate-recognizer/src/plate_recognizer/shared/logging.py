"""
Minimal structlog setup for the plate-recognizer service.

Provided pre-configured, not part of the observability exercise: the exercise targets
api/worker logs and dashboards, and re-wiring this service every time someone runs
`mise run exercise` (where it is the only host-side process) would be busy work.
"""

import json
import logging
import queue
import sys
import threading
import time
import urllib.request
from urllib.error import URLError

import structlog

from plate_recognizer.settings import RunMode


def configure_logging(*, service: str, mode: RunMode, loki_url: str | None = None) -> None:
    """
    Wire stdlib logging to a logfmt stream on stdout, plus a direct Loki push in host modes.

    In `lecture` mode Promtail scrapes container stdout, so stdout alone is enough. On the host
    (`dev`, `exercise`) Promtail cannot see us, so we additionally push to Loki ourselves.
    """

    formatter = structlog.stdlib.ProcessorFormatter(
        # Reproduce stdlib logging's defaults as logfmt fields: timestamp, level, logger name,
        # `event` (the message), `extra=` kwargs, and traceback when exc_info= is set. The
        # `service` label is attached upstream (Promtail in lecture mode, LokiHandler otherwise).
        foreign_pre_chain=[
            structlog.stdlib.ExtraAdder(),
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.format_exc_info,
        ],
        # remove_processors_meta strips the `_record` / `_from_structlog` keys that
        # ProcessorFormatter injects, so they don't leak into the rendered line.
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.LogfmtRenderer(),
        ],
    )

    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)

    handlers: list[logging.Handler] = [stdout_handler]

    if mode in {RunMode.DEV, RunMode.EXERCISE} and loki_url:
        loki_handler = LokiHandler(url=loki_url, service=service)
        loki_handler.setFormatter(formatter)
        handlers.append(loki_handler)

    root = logging.getLogger()
    root.handlers = handlers
    root.setLevel(logging.INFO)


class LokiHandler(logging.Handler):
    """
    Push formatted log records to Loki's HTTP push API from a daemon thread.

    Mirrors Promtail's labeling (one `service` stream label, everything else stays in the
    logfmt body) so LogQL queries work the same across run modes. Best-effort: overflow and
    network errors are dropped on the floor, stdout is the source of truth.
    """

    # Bounded so a broken Loki shows up as dropped lines, not RAM growth.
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
            # Drop rather than block the caller; stdout still has the line.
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
            # Drop the batch rather than back the queue up if Loki is unreachable.
            pass
