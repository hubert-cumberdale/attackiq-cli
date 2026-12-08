# AttackIQ CLI Documentation

AttackIQ CLI is a Python command-line tool for working with the AttackIQ API through a bundled
OpenAPI schema. It supports local operation discovery, read-only inventory, exports, configuration
backups, dry-run mutation planning, and a read-only terminal browser.

**Release selection:** `v0.1.27` is the production-ready Beta. The immutable `v1.1.0` candidate
remains non-GA after its rollout was deferred. This site also documents unreleased development
behavior. Check [release status](STATE.md#release-status) and your installed command's `--help`;
package versions and tag ordering alone do not establish production readiness.

## Start Here

Install and connect using the [quickstart](wiki/getting-started.md) and
[authentication guide](wiki/authentication.md), then choose a workflow:

- **Operate:** [command reference](wiki/operator-guide.md),
  [assessment workflows](wiki/attackiq-assessment-workflows.md), and
  [production controls](PRODUCTION_OPERATOR_RUNBOOK.md).
- **Capture and reconcile:** [configuration backup](CONFIGURATION_BACKUP_RUNBOOK.md),
  [dataset joining](JOINER.md), and [Anvilogic reconciliation](ANVILOGIC_RECONCILIATION.md).
- **Develop scenarios:** [interactive course](playbooks/scenario-development/index.md),
  [Wizard reference](SCENARIO_WIZARD_LOCAL_CREATE.md), and [upload](playbooks/scenario-upload.md).
- **Contribute:** [collaborator playbook](COLLABORATOR_PLAYBOOK.md) for setup, branches and PRs,
  pytest, Ruff, mypy, and CI troubleshooting.
- **Deliver:** [public release](PUBLIC_RELEASE.md), [enterprise delivery](ARTIFACTORY_DELIVERY.md),
  and [documentation hosting](DOCS_HOSTING.md).

Read-only requests still retrieve private tenant data. Keep exports and evidence outside Git,
retain TLS verification, and obtain workflow approval before tenant writes or execution.

## Reference

- [Current state](STATE.md), [versioning](VERSIONING.md), and [production readiness](PRODUCTION_READINESS.md).
- [Architecture](ARCHITECTURE.md), [catalog contract](CATALOG_CONTRACT.md), and
  [integration boundaries](INTEGRATION_BOUNDARIES.md).
- [Governance](GOVERNANCE.md), [review standards](REVIEW_STANDARDS.md), and [roadmap](ROADMAP.md).
- [Historical reviews](REVIEW_2026-07-08_PROJECT_DIRECTION.md) and
  [release evidence](MAINTENANCE.md) retain their original scope and dates. Their observations,
  test counts, and readiness decisions do not describe fresh verification or authorize a rollout.

The navigation groups operator workflows, scenario development, reference, contributor governance,
release delivery, and historical records. Existing page URLs remain available.
