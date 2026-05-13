from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter

from core.api.dependencies import ApiDependencies
from core.shared.immutable_model import ImmutableModel


class StatsResponse(ImmutableModel):
    taken: int
    free: int
    reserved_today: int
    capacity: int


class AvailabilityDay(ImmutableModel):
    date: date
    free: int
    reserved: int


class AvailabilityResponse(ImmutableModel):
    days: tuple[AvailabilityDay, ...]


def create_public_router(dependencies: ApiDependencies) -> APIRouter:
    """
    Build the unauthenticated router that exposes lot stats and the upcoming-day
    availability table shown on the home page.
    """
    router = APIRouter(tags=["public"])

    @router.get("/stats")
    async def get_stats() -> StatsResponse:
        today = datetime.now(UTC).date()

        taken = await dependencies.repository.count_currently_inside()
        reserved_today = await dependencies.repository.count_unused_reservations_for_date(today)
        free = max(dependencies.settings.capacity - taken - reserved_today, 0)

        return StatsResponse(
            taken=taken,
            free=free,
            reserved_today=reserved_today,
            capacity=dependencies.settings.capacity,
        )

    @router.get("/availability")
    async def get_availability() -> AvailabilityResponse:
        today = datetime.now(UTC).date()
        end = today + timedelta(days=dependencies.settings.reservation_window_days - 1)

        per_day = await dependencies.repository.reservations_per_day(today, end)

        days = tuple(
            AvailabilityDay(
                date=today + timedelta(days=offset),
                reserved=per_day.get(today + timedelta(days=offset), 0),
                free=max(
                    dependencies.settings.capacity - per_day.get(today + timedelta(days=offset), 0),
                    0,
                ),
            )
            for offset in range(dependencies.settings.reservation_window_days)
        )

        return AvailabilityResponse(days=days)

    return router
