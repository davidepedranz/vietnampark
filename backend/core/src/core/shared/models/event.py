from datetime import datetime
from typing import Any

from core.shared.immutable_model import ImmutableModel


class Event(ImmutableModel):
    id: int = 0
    timestamp: datetime
    source: str
    type: str
    payload: dict[str, Any]
