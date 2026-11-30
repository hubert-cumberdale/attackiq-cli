"""Thin adapter for the canary and HTTP examples. Requires trusted fsf_core."""

from course_identity import PHASE_IDS
from fsf_core.exceptions.invalid_parameter_error import InvalidParameterError
from fsf_core.phase.abstract_phase import AbstractPhase
from scenario_course.bounded_http import check_http, validate_http
from scenario_course.canary import run_canary, validate_label


class CoursePhase(AbstractPhase):
    TrackerId = PHASE_IDS[0]
    Subject = "Synthetic course action"
    Description = "Validate inputs and report bounded synthetic evidence."

    def __init__(self, model):
        super().__init__(True)
        self.model = model

    def setup(self):
        try:
            if self.model["example"] == "canary":
                validate_label(self.model.get("label"))
            else:
                validate_http(self.model.get("url"), self.model.get("timeout_seconds"))
        except ValueError as exc:
            raise InvalidParameterError("Invalid course parameters; review the model") from exc
        return True

    def run(self):
        try:
            if self.model["example"] == "canary":
                result = run_canary(self.model["label"])
                self.phase_reporter.info(f"matched={result.matched} bytes={result.bytes_written}")
                return result.matched
            result = check_http(self.model["url"], self.model["timeout_seconds"])
            self.phase_reporter.info(
                f"outcome={result.outcome} status={result.status} bytes={result.bytes_read}"
            )
            return result.outcome == "ok"
        except OSError:
            self.phase_reporter.error("Local canary action or cleanup failed")
            return False
