from datetime import datetime

from core.shared.immutable_model import ImmutableModel
from core.shared.models.gate_decision import GateDecision


class GateEntryAttempt(ImmutableModel):
    id: int = 0
    plate: str | None
    decision: GateDecision
    timestamp: datetime
