# Interactive scenario development

Build a harmless scenario, explain its evidence, and prepare a reviewable package.
This course starts with light Python exposure and progresses to framework adapters and
multi-phase outcome handling. It uses synthetic data, local files, and a loopback HTTP fixture.
You need no tenant credentials for the exercises or unit tests.

## Choose your path

- **Start here:** [Orientation and setup](orientation.md), then [Design](design.md).
  Complete [Local canary](local-canary.md), [Bounded HTTP](bounded-http.md), and
  [Multi-phase scenario](multi-phase.md) in order. Finish with [Packaging and handoff](packaging.md).
- **Experienced author:** read the [design contract](design.md#write-the-contract), inspect the
  [multi-phase result table](multi-phase.md#reason-about-results), then review the
  [framework adapters](packaging.md#framework-adapters) and [advanced reference](advanced.md).
- **Working through a failure:** start with the [troubleshooting decisions](advanced.md#troubleshooting).

Each example gives you complete reusable Python source, configuration, focused tests, expected
outcomes, and an exercise with an expandable solution. Open explanations as needed. Essential
commands and safety boundaries stay visible. The disclosure controls are native HTML: use Tab
to focus a summary, then Enter or Space to expand it. There is no course JavaScript or browser
execution. In plain Markdown readers, follow the normal chapter links and read the source blocks.

## Checkpoints

| After | You can demonstrate |
| --- | --- |
| Setup | Explain scenario, phase, model, descriptor, and runtime roles |
| Design | Write a measurable objective with explicit limits on interpretation |
| Canary | Validate an input and prove cleanup on success and failure |
| HTTP | Bound a request, reject unsafe destinations, classify failures |
| Multi-phase | Separate prerequisite failure, skipped work, and partial success |
| Handoff | Preview creation/packaging and identify the remaining lab evidence |

## What counts as validation?

| Level | Evidence | Does not establish |
| --- | --- | --- |
| Standalone tests | Python logic with temporary files and local fixtures | Framework lifecycle or platform execution |
| Wizard create/package | Trusted runtime loads the adapters and builds an inspected artifact | Agent compatibility or security telemetry |
| Authorized lab | Agent run, phase reports, independent telemetry, verified cleanup | Coverage on untested targets or detection products |

The CLI baseline is **Python 3.10+**. The currently supported Wizard runtime targets
**Python 3.12**. No CLI interfaces, schemas, or dependency ranges change for this course.
The examples live under `examples/scenario-development/`. Generated scenarios, packages,
runtime caches, and lab evidence belong outside Git. Publishing the site and uploading or
executing scenarios are separate operator steps.

Browse the [complete course source on the public docs branch](https://github.com/hubert-cumberdale/attackiq-cli/tree/docs-site/examples/scenario-development).
The [setup instructions](orientation.md#set-up-and-run-the-first-check) explain how to bring
those files into a fresh full source checkout while the course is ahead of the next release.

**Next:** [Prepare your workspace](orientation.md).
