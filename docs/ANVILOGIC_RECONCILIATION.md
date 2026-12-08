# Anvilogic reconciliation command contract

This tool-specific reference defines how AttackIQ CLI consumes a normalized Anvilogic
threat-scenario export and a complete AttackIQ scenario export to produce reviewable
assessment/test plans. Planning is local and deterministic. Applying is a separate, explicit
mutation step.

The central platform team's private security-platform handbook is canonical for cross-tool
sequencing, compatible refs, approvals, evidence, recovery, gap dispositions, and acceptance. This
document remains authoritative for the AttackIQ command surface, matching behavior, output
artifacts, and apply boundary.

## Inputs

Create both exports in a private, timestamped run root outside Git:

```bash
anvilogic threat-scenarios export \
  --scope all-visible \
  --page-size 100 \
  --output-dir <run-root>/anvilogic \
  --apply

attackiq export scenarios \
  --format json \
  --output <run-root>/attackiq/scenarios.json
```

The Anvilogic input must use normalized schema version 1. The AttackIQ input must be the raw JSON
array produced by the comprehensive scenario export.

## Plan

```bash
attackiq reconcile anvilogic plan \
  --anvilogic-export <run-root>/anvilogic/threat_scenarios.jsonl \
  --scenarios-export <run-root>/attackiq/scenarios.json \
  --blank-template-id <zero-test-template-uuid> \
  --allow-partial \
  --outdir <run-root>/plan
```

Only canonical ATT&CK IDs read from structured AttackIQ scenario tags are eligible. A match must
have the same technique or sub-technique ID and a compatible canonical platform. A parent
technique, child sub-technique, unknown platform, or platform mismatch is review-only and does not
provide executable coverage. All exact platform-compatible scenarios are included and deduplicated
within a stage; the same AttackIQ scenario may appear in more than one stage.

AttackIQ runtime keys for Amazon Linux, CentOS, Debian, Fedora, Red Hat, SUSE, and Ubuntu normalize
to Linux, while `osx` normalizes to macOS. These endpoint aliases do not imply compatibility with
containers, IaaS, network devices, or SaaS.

Without `--allow-partial`, any gap or missing metadata fails planning. With it, the planner creates
one exactly named test per source stage and permits unresolved tests to remain empty. A source
scenario with no executable match is deferred and omitted from `apply_plan.json`.

The private `0700` plan directory contains `0600` files:

- `crosswalk.json` and `crosswalk.csv` record exact matches and review-only candidates.
- `coverage_summary.json` records coverage and terminal states.
- `assessment_plan.json` records every source scenario and stage, including deferrals.
- `daybreak_work_items.jsonl` records one sanitized gap packet per identifier/platform.
- `daybreak_packets/<slug>/prompt.json` contains the bounded subagent prompt packet.
- `apply_plan.json` contains only executable assessment/test mutations.
- `manifest.json` records input/output hashes, deterministic counts, and terminal records.

Anvilogic mappings end in `covered`, `gap`, or `needs_metadata`; zero-coverage source scenarios end
in `deferred`. Later reviewed custom work may be tracked as `planned_custom`, and successful apply
state records use `applied`.

## Apply

Preview locally first:

```bash
attackiq reconcile anvilogic apply --plan <run-root>/plan/apply_plan.json
```

Create or resume the plan only with explicit authorization:

```bash
attackiq reconcile anvilogic apply \
  --plan <run-root>/plan/apply_plan.json \
  --apply
```

Apply verifies that the named assessment template exists and contains zero tests. It creates one
assessment named `[AVL] <source-id> - <title>` and one test named
`[Stage <NN>] <stage-name>` per ordered stage. It records IDs in private
`applied_state.json`, verifies recorded objects on reruns, inspects live test membership, and adds
only missing scenarios. An exact-name collision without recorded provenance fails closed.

This workflow never configures targets or schedules and never runs an assessment. It also never
uploads custom scenarios.

## Daybreak Blue review queue

Gap packets specify `gpt-daybreak-blue-latest`, a maximum of three parallel agents, isolated draft
paths, required response sections, and `automatic_upload: false`. Official OpenAI documentation
describes Daybreak Blue as an alias with safeguards for defensive cybersecurity work and notes that
it requires separate approval and provisioning: [Daybreak Blue model](https://developers.openai.com/api/docs/models/gpt-daybreak-blue-latest).

Use an operator-controlled Codex session to assign at most three distinct packets concurrently.
Do not add an OpenAI API key or invocation path to this CLI. Each draft must provide feasibility,
safety classification, rationale, Scenario Wizard configuration or source, tags, prerequisites,
cleanup behavior, and synthetic tests.

Move review state only through `pending -> in_review -> approved -> promoted` or
`pending -> in_review -> rejected`. Before promotion, a human must verify defensive intent,
bounded behavior, platform fidelity, exact ATT&CK tags, failure and cleanup behavior, citations,
synthetic tests, and absence of secrets. Promote approved sanitized content only into
`custom-scenarios/anvilogic-coverage/<slug>/`, then use the existing Scenario Wizard validation,
package, preview-upload, and explicit upload apply gates. Re-export scenarios and rerun this
planner; never hand-edit a gap into covered status.
