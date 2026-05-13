import asyncio
import json
import logging
import random
import time
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Literal

import httpx

from core.api.services.reservations_manager import ReservationsManager
from core.shared.db.repository import Repository
from core.shared.immutable_model import ImmutableModel
from core.shared.settings import Settings

_REPO_DIR = Path(__file__).resolve().parents[6]
_PLATE_MANIFEST = _REPO_DIR / "frontend" / "src" / "lib" / "plates.json"
_PLATE_ASSETS = _REPO_DIR / "frontend" / "src" / "assets" / "plates"

# Fraction of gate requests that should send a real, recognizable plate image. The remainder
# falls back to the unknown fixture so we still exercise the deny_unrecognized path.
_RECOGNIZABLE_PLATE_FRACTION = 0.7

# Minimal PNG header used as a last-resort fallback if the plate fixtures cannot be loaded
# (e.g. running outside the repo layout). Hashes to a digest that is not in the recognizer
# config, so the recognizer returns "unrecognized".
_SYNTHETIC_IMAGE = b"\x89PNG\r\n\x1a\n"


def _load_plate_images() -> tuple[list[bytes], list[bytes]]:
    """
    Return (recognizable, unrecognizable) PNG byte-blobs from the frontend fixture set.
    """
    try:
        manifest = json.loads(_PLATE_MANIFEST.read_text(encoding="utf-8"))
    except OSError:
        return ([], [])
    recognizable: list[bytes] = []
    unrecognizable: list[bytes] = []
    for entry in manifest:
        path = _PLATE_ASSETS / entry["filename"]
        try:
            data = path.read_bytes()
        except OSError:
            continue
        (recognizable if entry.get("recognizable") else unrecognizable).append(data)
    return (recognizable, unrecognizable)


_LOGGER = logging.getLogger(__name__)

_LoadOutcome = Literal["success", "rate_limit", "duplicate", "error"]


class LoadTarget(StrEnum):
    stats = "stats"
    availability = "availability"
    reservation = "reservation"
    gate_entry = "gate_entry"
    gate_exit = "gate_exit"


class LoadJobStarted(ImmutableModel):
    target: LoadTarget
    shape: Literal["spike", "burst"]


class LoadRunner:
    """
    Operator-driven traffic generator that runs inside the API process.

    The demo route schedules `run_spike`/`run_burst` as FastAPI background tasks,
    so they fire after the 202 response is sent. Each tick POSTs to the same
    public endpoints a real client would hit, via an httpx AsyncClient bound
    to the local API port. Going through the HTTP layer is what makes the
    requests visible to the RED middleware (`vietnam_park_http_request_duration_seconds`)
    and thus to the slide 23 dashboard.
    """

    def __init__(
        self,
        *,
        reservations: ReservationsManager,
        repository: Repository,
        settings: Settings,
    ) -> None:
        self._reservations = reservations
        self._repository = repository
        self._settings = settings
        self._http = httpx.AsyncClient(
            base_url=f"http://localhost:{settings.api_port}",
            timeout=30.0,
        )
        self._recognizable_images, self._unrecognizable_images = _load_plate_images()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def run_spike(self, *, target: LoadTarget, n: int, concurrency: int) -> None:
        """
        Fire `n` requests against `target` with up to `concurrency` in flight.
        """
        n = max(1, min(n, 1000))
        concurrency = max(1, min(concurrency, 100))
        semaphore = asyncio.Semaphore(concurrency)

        async def one() -> _LoadOutcome:
            async with semaphore:
                return await self._do_one(target)

        started = time.perf_counter()
        outcomes = await asyncio.gather(*(one() for _ in range(n)))
        self._log_summary(
            target=target, shape="spike", outcomes=outcomes, elapsed=time.perf_counter() - started
        )

    async def run_burst(self, *, target: LoadTarget, rps: float, duration_seconds: float) -> None:
        """
        Sustain `rps` requests per second against `target` for `duration_seconds`.
        """
        rps = max(0.1, min(rps, 200.0))
        duration_seconds = max(1.0, min(duration_seconds, 600.0))
        interval = 1.0 / rps
        deadline = time.perf_counter() + duration_seconds
        started = time.perf_counter()
        tasks: list[asyncio.Task[_LoadOutcome]] = []
        while time.perf_counter() < deadline:
            tick = time.perf_counter()
            # Fire and continue; do not await so a slow request does not throttle the rate.
            tasks.append(asyncio.create_task(self._do_one(target)))
            sleep_for = interval - (time.perf_counter() - tick)
            if sleep_for > 0:
                await asyncio.sleep(sleep_for)
        outcomes = await asyncio.gather(*tasks)
        self._log_summary(
            target=target,
            shape="burst",
            outcomes=outcomes,
            elapsed=time.perf_counter() - started,
        )

    async def _do_one(self, target: LoadTarget) -> _LoadOutcome:
        try:
            match target:
                case LoadTarget.stats:
                    response = await self._http.get("/api/stats")
                    return "success" if response.is_success else "error"
                case LoadTarget.availability:
                    response = await self._http.get("/api/availability")
                    return "success" if response.is_success else "error"
                case LoadTarget.reservation:
                    # Reservation requires a bearer session; spinning the login dance per tick
                    # adds noise without changing the teaching point, so this one target stays
                    # in-process. Its metrics will not appear on the RED dashboard.
                    users = await self._repository.list_random_users_with_plate(limit=1)
                    if not users:
                        return "error"
                    user = users[0]
                    day = datetime.now(UTC).date() + timedelta(
                        days=random.randint(0, self._settings.reservation_window_days - 1)
                    )
                    result = await self._reservations.attempt(user_id=user.id, day=day)
                    return result.outcome
                case LoadTarget.gate_entry:
                    response = await self._http.post(
                        "/api/gate/entry",
                        headers={"X-API-Key": self._settings.gate_api_key},
                        files={"image": ("plate.png", self._pick_plate_image(), "image/png")},
                    )
                    return "success" if response.is_success else "error"
                case LoadTarget.gate_exit:
                    response = await self._http.post(
                        "/api/gate/exit",
                        headers={"X-API-Key": self._settings.gate_api_key},
                        files={"image": ("plate.png", self._pick_plate_image(), "image/png")},
                    )
                    return "success" if response.is_success else "error"
        except Exception:
            return "error"

    def _pick_plate_image(self) -> bytes:
        recognizable = self._recognizable_images
        unrecognizable = self._unrecognizable_images
        if not recognizable and not unrecognizable:
            return _SYNTHETIC_IMAGE
        if recognizable and (not unrecognizable or random.random() < _RECOGNIZABLE_PLATE_FRACTION):
            return random.choice(recognizable)
        return random.choice(unrecognizable) if unrecognizable else random.choice(recognizable)

    def _log_summary(
        self,
        *,
        target: LoadTarget,
        shape: str,
        outcomes: list[_LoadOutcome],
        elapsed: float,
    ) -> None:
        counts: dict[_LoadOutcome, int] = {
            "success": 0,
            "rate_limit": 0,
            "duplicate": 0,
            "error": 0,
        }

        for outcome in outcomes:
            counts[outcome] += 1

        _LOGGER.info(
            "load_job_finished",
            extra={
                "target": target.value,
                "shape": shape,
                "total": len(outcomes),
                "elapsed_seconds": round(elapsed, 3),
                **counts,
            },
        )
