from dataclasses import dataclass
from typing import Self

from core.api.services.gate_manager import GateManager
from core.api.services.load_runner import LoadRunner
from core.api.services.plate_recognizer_client import PlateRecognizerClient
from core.api.services.reservations_manager import ReservationsManager
from core.api.services.worker_client import WorkerClient
from core.shared.analytics.tracker import AnalyticsTracker
from core.shared.db.postgresql import PostgreSQL
from core.shared.db.repository import Repository
from core.shared.settings import Settings


@dataclass(frozen=True)
class ApiDependencies:
    """
    Process-scoped dependencies for the api FastAPI app.

    Built once in `from_config`, started in `init`, and torn down in
    `shutdown`. Routes receive this object as a closure variable from their
    `create_*_router` factory and access fields directly instead of going
    through FastAPI `Depends`.
    """

    settings: Settings
    postgresql: PostgreSQL
    repository: Repository
    plate_recognizer: PlateRecognizerClient
    worker: WorkerClient
    tracker: AnalyticsTracker
    reservations: ReservationsManager
    gate: GateManager
    load: LoadRunner

    @classmethod
    def from_config(cls, settings: Settings) -> Self:
        postgresql = PostgreSQL(settings.database_url)
        repository = Repository(postgresql)
        plate_recognizer = PlateRecognizerClient(
            base_url=settings.plate_recognizer_url,
            timeout_seconds=settings.plate_recognizer_timeout_seconds,
        )
        worker = WorkerClient(
            base_url=settings.worker_url,
            timeout_seconds=settings.worker_timeout_seconds,
        )
        tracker = AnalyticsTracker(repository)
        reservations = ReservationsManager(
            repository=repository, tracker=tracker, settings=settings
        )
        gate = GateManager(
            repository=repository,
            plate_recognizer=plate_recognizer,
            tracker=tracker,
            settings=settings,
        )
        load = LoadRunner(
            reservations=reservations,
            repository=repository,
            settings=settings,
        )

        return cls(
            settings=settings,
            postgresql=postgresql,
            repository=repository,
            plate_recognizer=plate_recognizer,
            worker=worker,
            tracker=tracker,
            reservations=reservations,
            gate=gate,
            load=load,
        )

    async def init(self) -> None:
        await self.postgresql.start()
        await self.repository.migrate()

    async def shutdown(self) -> None:
        await self.load.aclose()
        await self.plate_recognizer.aclose()
        await self.worker.aclose()
        await self.postgresql.stop()
