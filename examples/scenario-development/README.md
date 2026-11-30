# Scenario development examples

Start with the [course](../../docs/playbooks/scenario-development/index.md). Work from the
repository root with the existing development environment:

```bash
.venv/bin/python -m pytest -q examples/scenario-development/tests
export PYTHONPATH="$PWD/examples/scenario-development"
.venv/bin/python -c 'from scenario_course.canary import run_canary; print(run_canary("lesson"))'
.venv/bin/python -m scenario_course.fixture
```

Stop the fixture with Ctrl-C. Tests use temporary files and ephemeral loopback listeners;
they need permission to bind local sockets, but no tenant credentials or external services.
The standalone code supports Python 3.10+. Wizard creation/packaging requires Python 3.12
and a trusted runtime bundle. The `wizard/` adapters import runtime-only packages and are not
standalone modules.

`configs/*.wizard.json` supplies generation metadata; `configs/*.model.json` supplies execution
values. `stage.py` copies reviewed source and adapters into a fresh generated scenario outside
this repository, preserves generated tracker identities, assigns stable derived IDs to additional
phases, replaces descriptor fields and model values, and removes the unused shell scaffold.
Stage only once before packaging; recreate a fresh tree to revise the example. See the course's
[handoff steps](../../docs/playbooks/scenario-development/packaging.md) for commands.

Source, synthetic configurations, and tests belong in Git. Generated trees, packages, runtime
caches, and lab evidence stay outside Git. These examples do not upload or run tenant scenarios.
No cross-tool playbook impact: the course uses existing CLI workflows and introduces no command,
artifact contract, schema, safety gate, or cross-tool workflow state.
