from dataclasses import dataclass
from typing import Self

from plate_recognizer.services.demo_config_service import DemoConfigService
from plate_recognizer.services.plate_lookup_service import PlateLookup
from plate_recognizer.settings import PlateRecognizerSettings


@dataclass(frozen=True)
class PlateRecognizerDependencies:
    """
    Process-scoped services shared by the routers.

    Built once at startup by `from_config` and passed into each router factory, which closes
    over it. Centralising construction here keeps the routers free of global state and easy to
    swap in tests.
    """

    demo_config_service: DemoConfigService
    plate_lookup: PlateLookup

    @classmethod
    def from_config(cls, settings: PlateRecognizerSettings) -> Self:
        """
        Build the concrete service instances from the runtime settings.
        """
        demo_config_service = DemoConfigService()
        plate_lookup = PlateLookup(settings.plate_recognizer_config_path, demo_config_service)

        return cls(demo_config_service=demo_config_service, plate_lookup=plate_lookup)
