import uvicorn

from plate_recognizer.settings import PlateRecognizerSettings


def main() -> None:
    """
    Process entry point: build the app and serve it with uvicorn.
    """

    settings = PlateRecognizerSettings()

    uvicorn.run(
        app="plate_recognizer.app:create_app",
        host=settings.plate_recognizer_host,
        port=settings.plate_recognizer_port,
        log_config=None,
        access_log=False,
        reload=True,
        factory=True,
    )


if __name__ == "__main__":
    main()
