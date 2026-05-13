from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Literal

import asyncpg
from prometheus_client import Counter

from core.shared.analytics.events import (
    ReservationCreatedEvent,
    ReservationRejectedEvent,
)
from core.shared.analytics.tracker import AnalyticsTracker
from core.shared.db.repository import Repository
from core.shared.models.reservation import Reservation
from core.shared.settings import Settings

_RESERVATIONS_TOTAL = Counter(
    name="vietnam_park_reservations_total",
    documentation="Reservation outcomes (success, rate_limit, duplicate)",
    labelnames=("outcome",),
)


@dataclass(frozen=True)
class ReservationSuccess:
    reservation: Reservation
    outcome: Literal["success"] = "success"


@dataclass(frozen=True)
class ReservationRateLimit:
    outcome: Literal["rate_limit"] = "rate_limit"


@dataclass(frozen=True)
class ReservationDuplicate:
    outcome: Literal["duplicate"] = "duplicate"


ReservationResult = ReservationSuccess | ReservationRateLimit | ReservationDuplicate


class ReservationsManager:
    """
    Owns reservation creation: atomic insert, monthly-cap accounting, metrics and analytics.
    """

    def __init__(
        self,
        *,
        repository: Repository,
        tracker: AnalyticsTracker,
        settings: Settings,
    ) -> None:
        self._repository = repository
        self._tracker = tracker
        self._settings = settings

    async def attempt(self, *, user_id: int, day: date) -> ReservationResult:
        """
        Try to book `day` for `user_id` and return the outcome.

        Funnels through the repository's atomic insert so the monthly cap is enforced under
        concurrent attempts. Each terminal state (`success`, `rate_limit`, `duplicate`)
        increments the prometheus counter and emits the matching analytics event.
        """
        candidate = Reservation(user_id=user_id, date=day, created_at=datetime.now(UTC))
        try:
            reservation = await self._repository.try_create_reservation(
                candidate,
                monthly_limit=self._settings.monthly_reservation_limit,
            )
        except asyncpg.UniqueViolationError:
            _RESERVATIONS_TOTAL.labels(outcome="duplicate").inc()

            event = ReservationRejectedEvent(user_id=user_id, date=day, reason="duplicate")
            await self._tracker.track_server_event(event)

            return ReservationDuplicate()

        if reservation is None:
            _RESERVATIONS_TOTAL.labels(outcome="rate_limit").inc()

            event = ReservationRejectedEvent(user_id=user_id, date=day, reason="rate_limit")
            await self._tracker.track_server_event(event)

            return ReservationRateLimit()

        _RESERVATIONS_TOTAL.labels(outcome="success").inc()
        await self._tracker.track_server_event(ReservationCreatedEvent(user_id=user_id, date=day))

        return ReservationSuccess(reservation=reservation)
