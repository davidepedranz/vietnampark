from datetime import datetime

from core.shared.immutable_model import ImmutableModel


class GateExit(ImmutableModel):
    id: int = 0
    plate: str
    timestamp: datetime
