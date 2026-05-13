from dataclasses import dataclass


@dataclass
class WorkerDemoConfig:
    fail_runs: bool = False


@dataclass
class PlateRecognizerClientDemoConfig:
    pass


@dataclass
class DemoConfig:
    worker: WorkerDemoConfig
    plate_recognizer: PlateRecognizerClientDemoConfig
