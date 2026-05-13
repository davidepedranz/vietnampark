from enum import StrEnum
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class RunMode(StrEnum):
    """
    How the process is being run.

    Mirrors `core.shared.settings.RunMode`. The compose default (`LECTURE`) needs nothing
    special; `DEV` and `EXERCISE` mean plate-recognizer runs on the host, where Promtail's
    docker_sd scrape cannot see stdout - we use this flag to opt the in-process Loki push
    handler in.
    """

    LECTURE = "lecture"
    DEV = "dev"
    EXERCISE = "exercise"


class PlateRecognizerSettings(BaseSettings):
    """
    Runtime settings loaded from environment variables.

    Each field is read from VIETNAM_PARK_<UPPER_NAME> (and from a local .env file when present).
    Fields with defaults can be omitted, and unknown variables are ignored.
    """

    model_config = SettingsConfigDict(
        env_prefix="VIETNAM_PARK_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    plate_recognizer_host: str = "0.0.0.0"
    plate_recognizer_port: int = 8004
    plate_recognizer_config_path: Path = Path("/app/config.json")

    # Default matches `mise run lecture` (everything in Docker). `docker/run-host-stack.sh`
    # overrides this to "dev" or "exercise" for host processes so logging knows to ship to Loki
    # directly.
    mode: RunMode = RunMode.LECTURE
    # Where the in-process Loki handler pushes when mode != "lecture". The compose stack
    # publishes Loki on localhost:3100, which is reachable from host-side processes.
    loki_url: str = "http://localhost:3100"
