import uvicorn

from core.api.app import create_app
from core.shared.settings import Settings


def api_main() -> None:
    """
    Process entry point: build the app and serve it with uvicorn.
    """
    settings = Settings()
    uvicorn.run(
        create_app(),
        host=settings.api_host,
        port=settings.api_port,
        log_config=None,
        access_log=False,
    )
