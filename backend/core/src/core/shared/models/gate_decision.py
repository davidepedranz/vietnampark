from enum import StrEnum


class GateDecision(StrEnum):
    ALLOW_RESERVATION = "allow_reservation"
    ALLOW_WALKUP = "allow_walkup"
    DENY_FULL = "deny_full"
    DENY_UNRECOGNIZED = "deny_unrecognized"
    DENY_RECOGNIZER_ERROR = "deny_recognizer_error"
    DENY_ALREADY_INSIDE = "deny_already_inside"

    @property
    def is_allow(self) -> bool:
        return self.value.startswith("allow_")
