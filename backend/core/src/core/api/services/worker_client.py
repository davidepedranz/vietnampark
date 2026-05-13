import httpx

from core.shared.immutable_model import ImmutableModel


class WorkerConfigUpdate(ImmutableModel):
    fail_runs: bool


class WorkerConfigSnapshot(ImmutableModel):
    fail_runs: bool


class WorkerRunResult(ImmutableModel):
    expired_count: int
    duration_ms: float
    success: bool


class WorkerClient:
    """
    Async HTTP client for the worker admin endpoints.

    The api proxies through this client so the operator can read or tweak the worker's demo
    knobs and trigger an expiration run on demand from the backoffice.
    """

    def __init__(self, base_url: str, timeout_seconds: float = 5.0) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout_seconds)

    async def get_demo_config(self) -> WorkerConfigSnapshot:
        response = await self._client.get("/demo/config")
        response.raise_for_status()
        return WorkerConfigSnapshot.model_validate(response.json())

    async def set_demo_config(self, config: WorkerConfigUpdate) -> None:
        response = await self._client.post("/demo/config", json=config.model_dump(mode="json"))
        response.raise_for_status()

    async def trigger_run(self) -> WorkerRunResult:
        response = await self._client.post("/demo/run")
        response.raise_for_status()
        return WorkerRunResult.model_validate(response.json())

    async def aclose(self) -> None:
        await self._client.aclose()
