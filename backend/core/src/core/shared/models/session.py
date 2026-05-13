from datetime import datetime

from core.shared.immutable_model import ImmutableModel


class Session(ImmutableModel):
    token: str
    user_id: int
    created_at: datetime
    expires_at: datetime
