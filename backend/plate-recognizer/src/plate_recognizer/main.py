import uvicorn

from plate_recognizer.app import create_app
from plate_recognizer.settings import PlateRecognizerSettings
from plate_recognizer.shared.logging import configure_logging


def main() -> None:
    """
    Process entry point: build the app and serve it with uvicorn.
    """

    settings = PlateRecognizerSettings()
    configure_logging(
        service="plate-recognizer",
        mode=settings.mode,
        loki_url=settings.loki_url,
    )

    uvicorn.run(
        create_app(settings),
        host=settings.plate_recognizer_host,
        port=settings.plate_recognizer_port,
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":
    main()
