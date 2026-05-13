from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from core.shared.immutable_model import ImmutableModel
from core.shared.models.gate_decision import GateDecision


class ReservationCreatedEvent(ImmutableModel):
    type: Literal["reservation_created"] = "reservation_created"

    user_id: int
    date: date


class ReservationRejectedEvent(ImmutableModel):
    type: Literal["reservation_rejected"] = "reservation_rejected"

    user_id: int
    date: date
    reason: Literal["rate_limit", "duplicate"]


class ReservationCancelledEvent(ImmutableModel):
    type: Literal["reservation_cancelled"] = "reservation_cancelled"

    user_id: int
    reservation_id: int


class GateEntryDecisionEvent(ImmutableModel):
    type: Literal["gate_entry_decision"] = "gate_entry_decision"

    decision: GateDecision
    plate: str | None = None
    user_id: int | None = None


class GateExitRecordedEvent(ImmutableModel):
    type: Literal["gate_exit_recorded"] = "gate_exit_recorded"

    plate: str | None = None
    recognized: bool


class ExpirationRunEvent(ImmutableModel):
    type: Literal["expiration_run"] = "expiration_run"

    expired_count: int
    duration_ms: float
    success: bool


class PlateRegisteredEvent(ImmutableModel):
    type: Literal["plate_registered"] = "plate_registered"

    user_id: int
    plate: str


class PlateRemovedEvent(ImmutableModel):
    type: Literal["plate_removed"] = "plate_removed"

    user_id: int


ServerAnalyticsEvent = Annotated[
    ReservationCreatedEvent
    | ReservationRejectedEvent
    | ReservationCancelledEvent
    | GateEntryDecisionEvent
    | GateExitRecordedEvent
    | ExpirationRunEvent
    | PlateRegisteredEvent
    | PlateRemovedEvent,
    Field(discriminator="type"),
]


class PageViewEvent(ImmutableModel):
    type: Literal["page_view"] = "page_view"
    path: str
    referrer: str | None = None


class ReservationAttemptEvent(ImmutableModel):
    type: Literal["reservation_attempt"] = "reservation_attempt"
    date: date
    outcome: Literal["success", "rate_limited", "duplicate"]


class SimulateEntryEvent(ImmutableModel):
    type: Literal["simulate_entry"] = "simulate_entry"
    plate: str | None = None
    decision: GateDecision


class ErrorEvent(ImmutableModel):
    type: Literal["error"] = "error"
    message: str
    stack: str | None = None
    url: str


FrontendEvent = Annotated[
    PageViewEvent | ReservationAttemptEvent | SimulateEntryEvent | ErrorEvent,
    Field(discriminator="type"),
]
