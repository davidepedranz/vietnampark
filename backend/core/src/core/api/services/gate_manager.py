from datetime import UTC, datetime

from core.api.services.plate_recognizer_client import PlateRecognizerClient
from core.shared.analytics.events import GateEntryDecisionEvent, GateExitRecordedEvent
from core.shared.analytics.tracker import AnalyticsTracker
from core.shared.db.repository import Repository
from core.shared.models.gate_decision import GateDecision
from core.shared.models.gate_entry_attempt import GateEntryAttempt
from core.shared.models.gate_exit import GateExit
from core.shared.settings import Settings


class GateManager:
    """
    Orchestrates the gate flow: recognize the plate, decide entry, persist the attempt, emit
    the analytics event.
    """

    def __init__(
        self,
        *,
        repository: Repository,
        plate_recognizer: PlateRecognizerClient,
        tracker: AnalyticsTracker,
        settings: Settings,
    ) -> None:
        self._repository = repository
        self._plate_recognizer = plate_recognizer
        self._tracker = tracker
        self._settings = settings

    async def process_entry(self, image_bytes: bytes) -> GateDecision:
        """
        Run the entry decision flow from features.md section 6 and persist the outcome.
        """
        try:
            plate = await self._plate_recognizer.recognize(image_bytes)
        except Exception:
            # Vendor outage cascades into a dedicated deny variant so the gate stays closed without
            # conflating "recognizer down" with "plate unreadable" in the audit log. The cascading
            # failure metric (counter labelled outcome=error/timeout) already records the upstream
            # error.
            return await self._record_entry(plate=None, recognizer_error=True)

        return await self._record_entry(plate=plate, recognizer_error=False)

    async def process_exit(self, image_bytes: bytes) -> None:
        """
        Record an exit when the recognizer comes back with a plate; silently skip on failure.
        """
        plate: str | None = None
        try:
            plate = await self._plate_recognizer.recognize(image_bytes)
        except Exception:
            plate = None

        await self._record_exit(plate)

    async def _record_entry(self, *, plate: str | None, recognizer_error: bool) -> GateDecision:
        if recognizer_error:
            decision = GateDecision.DENY_RECOGNIZER_ERROR
            user_id: int | None = None
        else:
            decision = await self._decide_entry(plate)
            user = await self._repository.get_user_by_plate(plate) if plate is not None else None
            user_id = user.id if user is not None else None

        attempt = GateEntryAttempt(plate=plate, decision=decision, timestamp=datetime.now(UTC))
        await self._repository.insert_gate_entry_attempt(attempt)
        await self._tracker.track_server_event(
            GateEntryDecisionEvent(decision=decision, plate=plate, user_id=user_id)
        )
        return decision

    async def _record_exit(self, plate: str | None) -> None:
        if plate is not None:
            gate_exit = GateExit(plate=plate, timestamp=datetime.now(UTC))
            await self._repository.insert_gate_exit(gate_exit)

        await self._tracker.track_server_event(
            GateExitRecordedEvent(plate=plate, recognized=plate is not None)
        )

    async def _decide_entry(self, plate: str | None) -> GateDecision:
        if plate is None:
            return GateDecision.DENY_UNRECOGNIZED
        if await self._repository.is_plate_currently_inside(plate):
            return GateDecision.DENY_ALREADY_INSIDE
        today = datetime.now(UTC).date()
        if await self._repository.active_reservation_for_plate_on(plate, today):
            return GateDecision.ALLOW_RESERVATION
        if await self._repository.count_currently_inside() < self._settings.capacity:
            return GateDecision.ALLOW_WALKUP
        return GateDecision.DENY_FULL
