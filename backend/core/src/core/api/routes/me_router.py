import re
from datetime import date, datetime
from typing import Literal

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response

from core.api.dependencies import ApiDependencies
from core.api.http.auth import make_require_user
from core.api.services.reservations_manager import ReservationDuplicate, ReservationRateLimit
from core.shared.analytics.events import (
    PlateRegisteredEvent,
    PlateRemovedEvent,
    ReservationCancelledEvent,
)
from core.shared.immutable_model import ImmutableModel
from core.shared.models.gate_decision import GateDecision
from core.shared.models.user import User

_PLATE_PATTERN = re.compile(r"^[A-Z]{2}[0-9]{3}[A-Z]{2}$")
_GATE_HISTORY_LIMIT = 200


class MeResponse(ImmutableModel):
    username: str
    plate: str | None
    currently_inside: bool


class SetPlateRequest(ImmutableModel):
    plate: str


class ReservationView(ImmutableModel):
    id: int
    date: date
    created_at: datetime
    expired_at: datetime | None


class ListReservationsResponse(ImmutableModel):
    reservations: tuple[ReservationView, ...]


class CreateReservationRequest(ImmutableModel):
    date: date


class CreateReservationResponse(ImmutableModel):
    reservation: ReservationView


class GateHistoryEntry(ImmutableModel):
    kind: Literal["entry", "exit"]
    plate: str
    decision: GateDecision | None
    timestamp: datetime


class GateHistoryResponse(ImmutableModel):
    entries: tuple[GateHistoryEntry, ...]


def create_me_router(dependencies: ApiDependencies) -> APIRouter:
    """
    Build the router exposing the authenticated user's self-service endpoints: profile,
    plate registration, reservations, and gate history.
    """
    router = APIRouter(tags=["me"])

    require_user = make_require_user(dependencies)

    @router.get("/me")
    async def get_me(user: User = Depends(require_user)) -> MeResponse:
        inside = (
            await dependencies.repository.is_plate_currently_inside(user.plate)
            if user.plate is not None
            else False
        )
        return MeResponse(username=user.username, plate=user.plate, currently_inside=inside)

    @router.put("/me/plate")
    async def set_plate(
        body: SetPlateRequest,
        user: User = Depends(require_user),
    ) -> MeResponse:
        plate = body.plate.strip().upper()

        if not _PLATE_PATTERN.match(plate):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="plate must match Italian format (e.g. AB123CD)",
            )

        try:
            updated = await dependencies.repository.set_user_plate(user.id, plate)
        except asyncpg.UniqueViolationError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="plate already registered to another user",
            ) from exc

        if updated is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")

        await dependencies.tracker.track_server_event(
            PlateRegisteredEvent(user_id=user.id, plate=plate)
        )

        inside = await dependencies.repository.is_plate_currently_inside(plate)
        return MeResponse(username=updated.username, plate=updated.plate, currently_inside=inside)

    @router.delete("/me/plate")
    async def remove_plate(user: User = Depends(require_user)) -> MeResponse:
        updated = await dependencies.repository.set_user_plate(user.id, None)
        if updated is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")

        await dependencies.tracker.track_server_event(PlateRemovedEvent(user_id=user.id))

        return MeResponse(username=updated.username, plate=updated.plate, currently_inside=False)

    @router.get("/me/reservations")
    async def list_my_reservations(
        user: User = Depends(require_user),
    ) -> ListReservationsResponse:
        rows = await dependencies.repository.list_user_reservations(user.id)

        return ListReservationsResponse(
            reservations=tuple(
                ReservationView(
                    id=r.id,
                    date=r.date,
                    created_at=r.created_at,
                    expired_at=r.expired_at,
                )
                for r in rows
            )
        )

    @router.post("/me/reservations")
    async def create_reservation(
        body: CreateReservationRequest,
        user: User = Depends(require_user),
    ) -> CreateReservationResponse:
        result = await dependencies.reservations.attempt(user_id=user.id, day=body.date)

        if isinstance(result, ReservationRateLimit):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"monthly cap of {dependencies.settings.monthly_reservation_limit} "
                    "reservations reached"
                ),
            )

        if isinstance(result, ReservationDuplicate):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="you already have an active reservation on that date",
            )

        return CreateReservationResponse(
            reservation=ReservationView(
                id=result.reservation.id,
                date=result.reservation.date,
                created_at=result.reservation.created_at,
                expired_at=result.reservation.expired_at,
            )
        )

    @router.delete("/me/reservations/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_reservation(
        reservation_id: int,
        user: User = Depends(require_user),
    ) -> Response:
        deleted = await dependencies.repository.delete_reservation_if_unused(
            user_id=user.id, reservation_id=reservation_id
        )
        if deleted is None:
            existing = await dependencies.repository.get_user_reservation(
                user_id=user.id, reservation_id=reservation_id
            )
            if existing is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="reservation not found",
                )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="reservation already used or expired",
            )
        await dependencies.tracker.track_server_event(
            ReservationCancelledEvent(user_id=user.id, reservation_id=deleted.id)
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/me/gate-history")
    async def gate_history(user: User = Depends(require_user)) -> GateHistoryResponse:
        if user.plate is None:
            return GateHistoryResponse(entries=())
        rows = await dependencies.repository.list_gate_history_for_plate(
            user.plate, limit=_GATE_HISTORY_LIMIT
        )
        entries = tuple(
            GateHistoryEntry(
                kind=row["kind"],
                plate=row["plate"],
                decision=(GateDecision(row["decision"]) if row["decision"] is not None else None),
                timestamp=row["timestamp"],
            )
            for row in rows
        )
        return GateHistoryResponse(entries=entries)

    return router
