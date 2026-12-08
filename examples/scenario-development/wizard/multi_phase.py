"""Map the shared runner to four framework phases with distinct identities."""

from course_identity import PHASE_IDS
from fsf_core.phase.abstract_phase import AbstractPhase
from scenario_course.multiphase import run_step


class PreflightPhase(AbstractPhase):
    TrackerId = PHASE_IDS[0]
    Subject = "Preflight"
    Description = "Validate synthetic inputs before creating a workspace."

    def __init__(self, operation):
        super().__init__(True)
        self.operation = operation

    def run(self):
        successful = run_step(self.Subject, self.operation)
        self.phase_reporter.info(f"step={self.Subject} successful={successful}")
        return successful


class ActionPhase(PreflightPhase):
    TrackerId = PHASE_IDS[1]
    Subject = "Action"
    Description = "Write one synthetic marker in a new owned workspace."


class EvidencePhase(PreflightPhase):
    TrackerId = PHASE_IDS[2]
    Subject = "Evidence"
    Description = "Compare exact bytes and the configured expected length."


class CleanupPhase(PreflightPhase):
    TrackerId = PHASE_IDS[3]
    Subject = "Cleanup"
    Description = "Remove only the workspace owned by this execution and confirm absence."
