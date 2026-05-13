import asyncio
import logging

from prometheus_client import Gauge

from core.shared.db.repository import Repository

_CARS_INSIDE_REFRESH_SECONDS = 10.0
_LOGGER = logging.getLogger(__name__)

_CARS_INSIDE = Gauge(
    name="vietnam_park_cars_inside",
    documentation="Cars currently inside the lot (refreshed periodically)",
)


async def cars_inside_refresher(repository: Repository) -> None:
    while True:
        try:
            count = await repository.count_currently_inside()
            _CARS_INSIDE.set(count)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.warning("cars_inside_refresh_failed", exc_info=True)
        await asyncio.sleep(_CARS_INSIDE_REFRESH_SECONDS)
