class DemoConfigService:
    """
    In-memory store for the recognizer demo knobs.

    Holds the artificial latency and error rate used by PlateLookup to simulate real-vendor
    behaviour. State lives in this single instance and is lost on restart - good enough for a
    teaching demo.
    """

    def __init__(self) -> None:
        self._latency_ms: int = 0
        self._error_rate: float = 0.0

    @property
    def latency_ms(self) -> int:
        return self._latency_ms

    @property
    def error_rate(self) -> float:
        return self._error_rate

    def update(self, latency_ms: int | None, error_rate: float | None) -> None:
        """
        Patch the knobs in place; `None` arguments leave the field unchanged.
        """
        if latency_ms is not None:
            self._latency_ms = latency_ms

        if error_rate is not None:
            self._error_rate = error_rate
