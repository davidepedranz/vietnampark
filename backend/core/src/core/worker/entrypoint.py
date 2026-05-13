import uvicorn

from core.shared.settings import Settings
from core.worker.app import create_worker_app


def worker_main() -> None:
    settings = Settings()
    uvicorn.run(
        create_worker_app(),
        host=settings.worker_host,
        port=settings.worker_port,
        log_config=None,
        access_log=False,
    )
