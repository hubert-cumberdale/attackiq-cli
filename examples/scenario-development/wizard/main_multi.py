from course_identity import SCENARIO_ID
from course_phases import ActionPhase, CleanupPhase, EvidencePhase, PreflightPhase
from fsf_core.scenarios.abstract_scenario import AbstractScenario
from fsf_core.scenarios.outcome import SuccessCriteria
from fsf_core.scenarios.scenario_executor import ScenarioExecutorClass
from scenario_course.multiphase import run_multiphase


class CourseScenario(AbstractScenario):
    TrackerId = SCENARIO_ID
    Subject = "Scenario development multi-phase course"
    Description = "Require preflight, action, exact evidence, and verified cleanup."
    success_criteria = SuccessCriteria.ALL_EXECUTED_CRITICAL_PHASES

    def __init__(self, model):
        super().__init__()
        self.model = model

    def run(self):
        phases = {
            "preflight": PreflightPhase,
            "action": ActionPhase,
            "evidence": EvidencePhase,
            "cleanup": CleanupPhase,
        }

        def runner(name, operation):
            return phases[name](operation).execute()

        result = run_multiphase(
            self.model.get("label"), self.model.get("expected_bytes"), runner=runner
        )
        self.scenario_reporter.info(
            f"preflight={result.preflight} action={result.action} "
            f"evidence={result.evidence} cleanup={result.cleanup}"
        )


def run(*_args):
    ScenarioExecutorClass().Run()


if __name__ == "__main__":
    run()
