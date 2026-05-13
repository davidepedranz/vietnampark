import asyncio
import logging

from core.shared.analytics.tracker import AnalyticsTracker
from core.shared.db.repository import Repository
from core.shared.demo_config import WorkerDemoConfig
from core.worker.expiration import run_expiration

_LOGGER = logging.getLogger(__name__)


async def expiration_loop(
    *,
    repository: Repository,
    demo_config: WorkerDemoConfig,
    interval_seconds: float,
) -> None:
    tracker = AnalyticsTracker(repository)
    while True:
        try:
            await run_expiration(repository=repository, demo_config=demo_config, tracker=tracker)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.warning("expiration_run_failed", exc_info=True)
        await asyncio.sleep(interval_seconds)
