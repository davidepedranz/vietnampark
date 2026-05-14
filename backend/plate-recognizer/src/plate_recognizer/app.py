from fastapi import FastAPI

from plate_recognizer.dependencies import PlateRecognizerDependencies
from plate_recognizer.routes.demo_router import create_demo_router
from plate_recognizer.routes.recognize_router import create_recognize_router
from plate_recognizer.settings import PlateRecognizerSettings
from plate_recognizer.shared.logging import configure_logging


def create_app() -> FastAPI:
    """
    Build a simple FastAPI application to simulate a professional automated license plates recognizer.
    """

    settings = PlateRecognizerSettings()
    configure_logging(
        service="plate-recognizer",
        mode=settings.mode,
        loki_url=settings.loki_url,
    )

    dependencies = PlateRecognizerDependencies.from_config(settings)

    app = FastAPI(title="Plate Recognizer")

    app.include_router(create_recognize_router(dependencies))
    app.include_router(create_demo_router(dependencies))

    return app
