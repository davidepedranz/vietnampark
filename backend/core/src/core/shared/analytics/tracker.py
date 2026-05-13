import logging
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from core.shared.analytics.events import FrontendEvent, ServerAnalyticsEvent
from core.shared.db.repository import Repository
from core.shared.models.event import Event

_LOGGER = logging.getLogger("analytics")

# stdlib LogRecord attributes plus our pipeline fields. extra={} cannot
# overwrite a LogRecord attribute (stdlib raises KeyError on collision), and
# we additionally guard the keys our processor chain adds so a poisoned
# client payload cannot shadow them on the log line.
_RESERVED_LOG_KEYS = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "message",
        "asctime",
        "service",
        "logger",
        "level",
        "timestamp",
        "username",
        "event",
        "source",
    }
)


class EventSource(StrEnum):
    CLIENT = "client"
    SERVER = "server"


class AnalyticsTracker:
    """
    Single funnel for both backend-emitted and frontend-ingested analytics.
    """

    def __init__(self, repository: Repository) -> None:
        self._repository = repository

    async def track_client_event(self, event: FrontendEvent) -> None:
        await self._emit(EventSource.CLIENT, event)

    async def track_server_event(self, event: ServerAnalyticsEvent) -> None:
        await self._emit(EventSource.SERVER, event)

    async def _emit(
        self,
        source: EventSource,
        event: ServerAnalyticsEvent | FrontendEvent,
    ) -> None:
        payload = event.model_dump(mode="json", exclude={"type"})

        record = Event(
            timestamp=datetime.now(UTC),
            source=source.value,
            type=event.type,
            payload=payload,
        )
        await self._repository.insert_event(record)

        _LOGGER.info(event.type, extra={"source": source.value, **_safe(payload)})


def _safe(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Rename payload keys that collide with stdlib LogRecord attributes or our
    pipeline fields.

    Only enough safety to keep a poisoned client payload from crashing the
    ingestion endpoint - exhaustiveness is out of scope for a teaching demo.
    """
    return {f"_{k}" if k in _RESERVED_LOG_KEYS else k: v for k, v in payload.items()}
