from course_identity import SCENARIO_ID
from course_phases import CoursePhase
from fsf_core.scenarios.abstract_scenario import AbstractScenario
from fsf_core.scenarios.scenario_executor import ScenarioExecutorClass


class CourseScenario(AbstractScenario):
    TrackerId = SCENARIO_ID
    Subject = "Scenario development course"
    Description = "A harmless synthetic course example."

    def __init__(self, model):
        super().__init__()
        self.model = model

    def run(self):
        CoursePhase(self.model).execute()


def run(*_args):
    ScenarioExecutorClass().Run()


if __name__ == "__main__":
    run()
