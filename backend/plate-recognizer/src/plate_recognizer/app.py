from fastapi import FastAPI
from prometheus_client import make_asgi_app

from plate_recognizer.dependencies import PlateRecognizerDependencies
from plate_recognizer.routes.demo_router import create_demo_router
from plate_recognizer.routes.recognize_router import create_recognize_router
from plate_recognizer.settings import PlateRecognizerSettings


def create_app(settings: PlateRecognizerSettings) -> FastAPI:
    """
    Build a simple FastAPI application to simulate a professional automated license plates recognizer.
    """

    dependencies = PlateRecognizerDependencies.from_config(settings)

    app = FastAPI(title="Plate Recognizer")

    app.include_router(create_recognize_router(dependencies))
    app.include_router(create_demo_router(dependencies))

    # Expose Prometheus metrics. Mounted as an ASGI sub-app so the
    # prometheus_client default registry is scraped without us needing a
    # custom route handler.
    app.mount("/metrics", make_asgi_app())

    return app
