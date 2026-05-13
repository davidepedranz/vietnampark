import time
from dataclasses import dataclass
from datetime import UTC, datetime

from prometheus_client import Gauge

from core.shared.analytics.events import ExpirationRunEvent
from core.shared.analytics.tracker import AnalyticsTracker
from core.shared.db.repository import Repository
from core.shared.demo_config import WorkerDemoConfig

# A stalled worker shows up as a stale gauge and that is the silent-failure
# teaching moment (features.md section 11). Alert: time() - this_gauge > 300.
_EXPIRATION_LAST_SUCCESS = Gauge(
    name="vietnam_park_expiration_last_success_timestamp_seconds",
    documentation="Unix timestamp of the last successful expiration run.",
)


@dataclass(frozen=True)
class ExpirationResult:
    expired_count: int
    duration_ms: float
    success: bool


async def run_expiration(
    *,
    repository: Repository,
    demo_config: WorkerDemoConfig,
    tracker: AnalyticsTracker,
) -> ExpirationResult:
    """
    Run one expiration pass. Raises on failure (planted or otherwise).

    The loop catches and continues so the gauge stays stale - that is the
    silent-failure demo. /demo/run also catches and returns success=False
    so the lecturer can show the failure in the response too.
    """
    today = datetime.now(UTC).date()
    start = time.perf_counter()
    try:
        if demo_config.fail_runs:
            raise RuntimeError("expiration: fail_runs injected")
        expired = await repository.expire_stale_reservations(today)
    except Exception:
        duration_ms = (time.perf_counter() - start) * 1000
        await tracker.track_server_event(
            ExpirationRunEvent(
                expired_count=0,
                duration_ms=duration_ms,
                success=False,
            )
        )
        raise

    duration_ms = (time.perf_counter() - start) * 1000
    _EXPIRATION_LAST_SUCCESS.set_to_current_time()
    await tracker.track_server_event(
        ExpirationRunEvent(
            expired_count=expired,
            duration_ms=duration_ms,
            success=True,
        )
    )
    return ExpirationResult(
        expired_count=expired,
        duration_ms=duration_ms,
        success=True,
    )
