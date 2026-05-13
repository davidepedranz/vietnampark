from datetime import date, datetime

from core.shared.immutable_model import ImmutableModel


class Reservation(ImmutableModel):
    id: int = 0
    user_id: int
    date: date
    created_at: datetime
    expired_at: datetime | None = None
