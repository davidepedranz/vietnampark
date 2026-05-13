from enum import StrEnum

from pydantic_settings import BaseSettings, SettingsConfigDict


class RunMode(StrEnum):
    """
    How the process is being run.

    The docker-compose default (`LECTURE`) needs nothing special; `DEV` and `EXERCISE` run at
    least some of the backend on the host, where Promtail's docker_sd scrape can't see stdout -
    we use this to opt the in-process Loki push handler in. See `core.shared.logging`.
    """

    LECTURE = "lecture"
    DEV = "dev"
    EXERCISE = "exercise"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VIETNAM_PARK_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql://postgres:postgres@localhost:5432/vietnampark"
    gate_api_key: str = "demo-only-not-secure"
    plate_recognizer_url: str = "http://plate-recognizer:8004"
    plate_recognizer_timeout_seconds: float = 5.0
    worker_url: str = "http://worker:8003"
    worker_timeout_seconds: float = 5.0
    sentry_dsn: str | None = None

    capacity: int = 100
    reservation_window_days: int = 14
    monthly_reservation_limit: int = 10
    session_lifetime_minutes: int = 10

    log_level: str = "INFO"

    # Default matches the canonical `mise run lecture` (everything in Docker).
    # `docker/run-host-stack.sh` overrides this to "dev" or "exercise" for
    # host processes so logging knows to ship to Loki directly.
    mode: RunMode = RunMode.LECTURE
    # Where the in-process Loki handler pushes when mode != "lecture". The
    # compose stack publishes Loki on localhost:3100, which is reachable from
    # host-side processes.
    loki_url: str = "http://localhost:3100"

    api_host: str = "0.0.0.0"
    api_port: int = 8002

    worker_host: str = "0.0.0.0"
    worker_port: int = 8003
    worker_interval_seconds: float = 30.0
