import argparse
import enum
from typing import assert_never


class _Component(enum.Enum):
    API = "api"
    WORKER = "worker"


def main() -> None:
    component = _parse_args()

    # Lazy imports: each component pulls in its own metric-registering modules,
    # so the api process never registers worker-only gauges (which would
    # otherwise be exported at value 0 and break the silent-failure alert).
    match component:
        case _Component.API:
            from core.api.entrypoint import api_main  # noqa: PLC0415

            api_main()

        case _Component.WORKER:
            from core.worker.entrypoint import worker_main  # noqa: PLC0415

            worker_main()

        case _:
            assert_never(component)


def _parse_args() -> _Component:
    parser = argparse.ArgumentParser(description="VietnamPark backend components")

    subparsers = parser.add_subparsers(dest="component", required=True)
    subparsers.add_parser(_Component.API.value, help="Run the API server")
    subparsers.add_parser(_Component.WORKER.value, help="Run the expiration worker")

    return _Component(parser.parse_args().component)


if __name__ == "__main__":
    main()
