from core.shared.immutable_model import ImmutableModel


class WorkerConfigBody(ImmutableModel):
    fail_runs: bool


class WorkerConfigResponse(ImmutableModel):
    fail_runs: bool


class WorkerRunBody(ImmutableModel):
    expired_count: int
    duration_ms: float
    success: bool
