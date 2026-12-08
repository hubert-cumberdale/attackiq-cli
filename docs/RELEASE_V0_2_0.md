# v0.2.0 Beta Release Readiness

Status: Beta prerelease; not production-promoted. The current production-ready
release remains v0.1.27. Published v1.1.0 remains immutable and non-GA. This page describes the
new candidate; historical production and GA evidence does not qualify it.

## Upgrade guidance

The adopted provider schema has 222 operations across 187 paths. It intentionally changes which
workflows this client can support. Review [schema adoption](API_SCHEMA_ADOPTION.md) before upgrading:

- Asset details remain available through `assets show <asset-id>`. Asset and blueprint collection
  commands fail locally because their required contracts are unavailable.
- Undeclared filters, including previously accepted filters, fail before HTTP. Do not drop filters
  to make a request succeed if doing so widens the intended scope.
- Template creation with blueprint input, scenario/template metadata CSV exports, and reconciliation
  apply fail when the necessary declarations are absent. Offline planning remains available with
  its strict metadata requirements; missing metadata is not evidence of complete coverage.
- Scenario/template JSON exports remain available with supported queries, but do not certify
  complete metadata. API-generated results CSV delivery remains deferred. Local results CSV
  formatting remains available for supported fetched records.
- Pagination preserves repeated updated rows, validates continuations, and bounds traversal.
  It does not guarantee an immutable snapshot. See [pagination limits](API_PAGINATION_COMPATIBILITY.md).

For an existing deployment requiring unavailable workflows, retain its validated release/pins.
A compatible schema override requires reviewed declarations; do not invent missing routes or fields.
Candidate local discovery requires no tenant access:

```bash
attackiq --version
attackiq spec list --limit 5
```

Expected candidate version: `attackiq-cli version 0.2.0`. Candidate tenant inventories are tags,
scenarios, assessments, and tests using page 1 with at most five records. Use installed help for
options. The README production quickstart targets v0.1.27 and is not a candidate acceptance roster.

## Acceptance profiles

Review the candidate plan without credentials, configuration access, or tenant requests:

```bash
.venv/bin/python scripts/live_smoke.py --profile beta-v0.2 --dry-run
```

The ten checks comprise configuration validation, local spec discovery, four bounded inventories,
and four fake-ID mutation dry runs. Unsupported asset inventory is tested offline as an explicit
failure, not counted as a successful live check. The default `legacy-v1.1` profile preserves the
historical eleven-check roster; it is not appropriate for the newly adopted schema.

Operator-authorized acceptance passed on 2026-12-08 using the existing configuration for the
operator-designated non-production tenant. Future runs require their own authorization; select
`--profile beta-v0.2` explicitly and retain live opt-in, HTTPS/TLS and page-size checks. Keep raw
outputs in private storage outside Git. No apply-mode command is included.
The existing offline tests prove mutation previews succeed against the actual bundle without HTTP.

## Qualification and remaining gates

Use the [release-prep checklist](RELEASE_PREP_EVIDENCE_CHECKLIST.md) for the exact candidate commit:
full quality gate, Python 3.10-3.13 CI, installed and constrained dependency audits, source/wheel
safety, secret scan, documentation checks, public snapshot dry run, and fresh constrained install.
Record results and generated evidence outside Git; summarize only sanitized outcomes here or in
release notes. A local wheel/install is pre-tag evidence, not public-tag enterprise qualification.

Cross-tool compatibility acceptance was confirmed by the operator on 2026-12-08 after review
found no blocking issues. Approval covers the central platform owner and Anvilogic/AttackIQ
maintainer roles for companion commit `b99558e0cc3a5ba24f3d236c015f53b7f70d8856`. The acceptance
record is commit `e9c08b048e860d26ac1fc3704b04823dd96fe43d` on branch
`docs/attackiq-schema-adoption`; its local checkout is recorded in the release-prep PR.
The handbook's metadata/contracts/safety checks, Ruff, all 15 tests, and strict MkDocs passed.
Its lifecycle is reviewed. Existing validated tool pins remain unchanged; this approval does not
certify v0.2.0 as a replacement for the pinned end-to-end coverage workflow.

The operator approved tagging and source-only prerelease publication on 2026-12-08 after
candidate and cross-tool acceptance. Publish only the validated sanitized one-commit snapshot.
This approval does not promote the production release, start GA, publish to PyPI, submit the
vendor request, or authorize additional tenant operations.

## Offline qualification results (2026-12-07)

- Full quality gate passed: 2,675 tests and 47 subtests, Ruff, mypy, release/dependency governance,
  source/wheel safety, secret scan, public snapshot dry run, contracts, architecture, and strict
  source/rendered documentation checks. Tests requiring loopback HTTP servers ran outside the
  restricted sandbox; no tenant service was contacted.
- Installed and pinned-constraints dependency audits passed after updating the audit-tool filelock pin from 4.2.1 to 4.3.0.
  The local project itself is absent from the vulnerability database and is checked by source,
  package, and test gates instead.
- A locally built 0.2.0 wheel installed into a fresh environment entirely from a constrained
  wheelhouse with `--no-index`. Version, local spec discovery, configuration validation, and
  `pip check` passed. Configuration validation warned that no token was configured, as expected.
- Cross-tool compatibility approval is recorded above. CI results and the
  exact committed candidate are recorded in the release-prep PR; these offline results do not
  authorize public publication.

## Non-production acceptance (2026-12-08)

Exact tested source: `d9c29503619c085d853830c3751f193d4883d851`; profile `beta-v0.2`.
The operator authorized use of the existing non-production configuration. TLS preflight passed.
All ten checks passed: configuration, local discovery, four page-1 inventory reads capped at five
records each (tags, scenarios, assessments, tests), and four fake-ID mutation dry runs.
No apply-mode command ran. Unsupported workflows and end-to-end cross-tool coverage are not
certified by this bounded acceptance.

The sandboxed attempt failed at the first tenant read because of network connectivity; a fresh
network-enabled run passed. Raw outputs and diagnostic logs remain in a private directory outside
Git. This evidence closes candidate tenant acceptance. Cross-tool compatibility acceptance is also
recorded above; source-only prerelease publication was approved on 2026-12-08.
