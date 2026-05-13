from core.shared.immutable_model import ImmutableModel


class User(ImmutableModel):
    id: int
    username: str
    plate: str | None = None
