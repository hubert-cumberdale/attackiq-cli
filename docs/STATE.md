# State of the AttackIQ CLI

Last updated: 2026-12-08

This page separates release decisions from development capabilities. Dated test counts, CI runs,
commits, and deployment observations below are evidence from those dates, not fresh validation.
Use [Versioning](VERSIONING.md) for release selection and installed CLI help for available options.

## Release Status

Beta prerelease: [v0.2.0 readiness](RELEASE_V0_2_0.md). This candidate does not
replace the production-ready release or promote the immutable v1.1.0 candidate.

- Lifecycle status: production-capable, mature Beta.
- Current production-ready release: `v0.1.27`.
- Prepared release candidate: `v0.2.0` (Beta prerelease; not production-promoted).
- Current direction: the `v1.1.0` GA rollout was deferred on 2026-09-02 before Gate 5 began, and
  normal feature development has resumed. Gates 1-4 and their readiness evidence remain
  historical records, but no rollout or GA promotion is planned for this candidate. `v1.1.0`
  remains immutable and explicitly non-GA; any future GA effort requires a newly authorized
  candidate and fresh rollout decision.
- `v1.1.0` is the published first governed stable candidate for enterprise operators. Its package
  metadata is Production/Stable, but the candidate is explicitly non-GA and does not replace
  `v0.1.27` as the current production-ready Beta. Its private-source and public GitHub releases
  must remain prereleases with no attached artifacts.
- GA graduation status: Gates 1-4 are complete. Gate 3 closed on 2026-07-21 when PR #166
  squash-merged as commit `04f999d039d26684891cea40e04e2b8df20fc46f` and post-merge CI run
  `29856520468` passed the exact Python 3.10, 3.11, 3.12, and 3.13 matrix. The qualifying fresh,
  constrained, uv-managed CPython 3.13.12 environment passed the full quality gate with 898 tests
  and both the installed-environment and direct-constraints dependency audits reported no known
  vulnerabilities.
- Gate 4 completed on 2026-07-21. PR #168 squash-merged as source commit
  `55f87cfae9996a55b940f02b39e905d56959a7b0`; private tag CI run `29867037509` passed Python
  3.10-3.13 plus `release-hygiene`. The private annotated tag is immutable, both GitHub releases
  are prereleases with zero assets, and public `main` and lightweight tag `v1.1.0` resolve to
  one-commit snapshot `f84bc8c9a61abcb8561bba30e8c3a33e87b42a91`. Public branch and tag CI runs
  `29872545778` and `29872545838` passed; enterprise package, evidence, and no-index install checks
  passed with public-safe digests recorded in `docs/MAINTENANCE.md`.
- The Gate 5 external readiness record was marked **ready to start** on 2026-07-22 after PR #170
  and post-merge CI run `29943924086` passed Python 3.10-3.13, candidate/release invariants were
  reconfirmed, the `v0.1.27` rollback rehearsal passed, and the exact 11-command dry-run roster was
  reviewed. Gate 5 production rollout is now deferred and **not begun**: no
  rollout-start authorization or actual day 0 timestamp exists, no tenant activity occurred, and
  `v1.1.0` remains non-GA. The public-safe template is
  `docs/GA_GATE_5_READINESS_CHECKLIST.md`, and aggregate evidence is in `docs/MAINTENANCE.md`.
  Candidate publication and readiness review did not change Python `>=3.10`, Ruff/mypy 3.10
  baselines, dependencies, API behavior, or apply restrictions. The later deferral supersedes the
  readiness disposition; it does not retroactively start or complete Gate 5.
- The frozen GA milestone would have certified existing read-only and fake-ID mutation dry-run
  workflows only. New unreleased command surfaces are outside that historical candidate contract
  and do not change the status of `v1.1.0`.
- `v0.1.27` was tagged, published, and promoted on 2026-07-20. The private source tag resolves to
  commit `6c26c502bfa16000fcb6bf8c4482b414f9bf8963`, tag-time CI run `29769671071` passed, and the
  public lightweight tag and public `main` resolve to one-commit snapshot
  `0af7861abebd0d5ef9f3443b389b54d5f30da3eb`. The exact-SHA public `main` correction passed the
  full Python 3.10-3.12 matrix in CI run `29778274916`.
- Release note: `v0.1.27` completes the seven approved read-only TUI previews and the identified
  architecture decomposition, enforces the 800-line source-module boundary, expands fail-closed
  AIQ Assist MCP contract and fixture guardrails while keeping consumption disabled, and aligns
  operator documentation with observable CLI behavior.
- Release validation evidence: dependency constraints, release governance, public safety, secret
  scan, strict public mirror, both dependency audits, the 761-test quality gate, documentation
  links, deep-dive checks, strict MkDocs, and whitespace checks passed. Enterprise package,
  checksum, SBOM, dependency-integrity, provenance, Artifactory-promotion, signing-attestation,
  combined evidence, and offline wheelhouse install verification also passed; public-safe digests
  and results are recorded in `docs/MAINTENANCE.md`.
- `v0.1.26` was the previous published/tagged release as of 2026-06-25. The source release commit is
  `bc85fc96dd663b3f230db5a077313469c3e6987b`, the public mirror snapshot is
  `ad46849452f5d63e5b84caf6df555d8120a095ae`, and tag-time CI run `28193339998` passed.
- Release note: `v0.1.26` adds read-only assessment schedule and EDR scan schedule wrappers, TUI
  dry-run preview design/test slices, release-prep and post-download evidence checklists, expanded
  AIQ Assist MCP contract/fixture coverage, continued service/backup/TUI/Scenario Wizard
  decomposition, completed CLI command-family extraction through the remaining mixed families
  (`call`, `export`, `scenarios`, `assessments`, `tests`, `join`, and `tui`), and architecture
  documentation alignment.
- Release validation evidence: `.venv/bin/python scripts/quality_gate.py` passed on 2026-06-25 for
  the `v0.1.26` source commit, including dependency constraints, release governance, public safety,
  secret scan, public mirror dry run, AIQ Assist MCP gates, Ruff, mypy, 603 pytest tests, doc links,
  and MkDocs. `.venv/bin/pip-audit` and `.venv/bin/pip-audit -r constraints.txt --no-deps`
  reported no known vulnerabilities after updating the pinned `pip` and `msgpack` audit
  constraints.
- Current production-ready release evidence: source and public GitHub releases were published for
  `v0.1.27`; strict public mirror, enterprise package, SBOM, dependency-integrity, provenance,
  Artifactory-promotion, signing-attestation, combined evidence verification, and no-Artifactory
  install evidence are recorded in `docs/MAINTENANCE.md`.
- Controlled non-production operational soak: public `v0.1.27` commit
  `0af7861abebd0d5ef9f3443b389b54d5f30da3eb` passed all 11 checks at
  `2026-07-20T20:06:03Z` across configuration validation, local spec discovery, five bounded
  read-only inventory calls, and four fake-ID dry-run call plans. No apply-mode operation ran;
  aggregate evidence is recorded in `docs/MAINTENANCE.md`.
- Historical project direction review: `docs/REVIEW_2026-07-08_PROJECT_DIRECTION.md` records the
  July planning checkpoint for architecture decomposition, read-only wrapper selection, backup maturity,
  AIQ Assist MCP guardrails, TUI preview scope, and supply-chain evidence posture. It does not
  prepare a release or change the current production-ready release.
- The fresh 2026-07-17 #60 selection gate explicitly selected no new wrapper family. Detection-rule
  candidates, connector setup detail, result artifacts, EDR schedule detail/runs, and other
  schedule endpoints remain deferred until exactly one named operator workflow supplies a bounded
  summary projection, sanitized fixtures, redaction/retention rules, and service-boundary scope.
  Issue #60 remains open in watch mode; no CLI or network behavior changed.
- The 2026-07-18 AIQ Assist MCP contract hardening keeps consumer code blocked after a provider
  source is merely marked documented. The gate now requires a boolean
  `allow_cli_tui_consumption`, boolean `adapter_mock_tests` evidence once the source is documented,
  and both fields set to true before source markers are allowed. The current status remains
  `pending_provider_source`, consumption and live checks remain false, provider ownership/source
  remain unset, and no MCP adapter, CLI/TUI command, or network path was added.
- The subsequent 2026-07-18 MCP fixture hardening validates that each synthetic request and
  response matches its declared success, auth/provider failure, timeout, or malformed-response
  outcome and requires an explicit redaction expectation. Corrupted or contradictory fixtures now
  fail the existing offline quality gate. These repo-local fixtures remain non-canonical planning
  evidence; provider status, consumption, live checks, and network behavior are unchanged.
- The next 2026-07-18 MCP fixture redaction hardening requires exact placeholders in sensitive
  fields, parses URLs against an exact synthetic example-host allowlist, rejects embedded URL
  credentials and deceptive hostname prefixes, and preserves the raw-transcript-key prohibition.
  Provider status remains pending; no adapter, CLI/TUI command, live check, or network path was
  added.
- The subsequent 2026-07-18 MCP fixture inventory hardening closes the fixture directory to the
  expected regular JSON case files and rejects ignored side artifacts, subdirectories, symbolic
  links, invalid roots, and filename/case drift. Provider status, consumption, live checks, and
  network behavior remain unchanged.
- The next 2026-07-18 MCP request-envelope hardening requires synthetic requests to contain only
  exact redacted authorization and JSON content-type headers, treating names case-insensitively
  while rejecting duplicates, omissions, and cookie/session-style sources. Provider status remains
  pending; no adapter, CLI/TUI command, live check, or network path was added.
- The 2026-07-19 MCP request-parameter hardening requires empty discovery params and exactly a
  non-empty synthetic name plus arguments object for tool calls. It deliberately does not assert a
  provider tool name or argument schema. Provider status, consumption, live checks, and network
  behavior remain unchanged.
- The subsequent 2026-07-19 MCP success-result hardening requires non-empty synthetic `tools` and
  `content` lists for discovery and tool-call success, respectively, while leaving list item
  schemas unconstrained until provider documentation exists. No consumption or network path was
  added.
- The next 2026-07-19 MCP failure-envelope hardening requires non-boolean integer error codes and
  non-empty messages for synthetic auth/provider failures. It deliberately leaves code values and
  their relationship to HTTP statuses unconstrained. Provider status remains pending; no adapter,
  CLI/TUI command, live check, or network path was added.
- The subsequent 2026-07-19 MCP fixture-schema hardening rejects undeclared fields in repo-owned
  fixture, expectation, request, response-transport, and timeout wrappers while leaving provider
  response bodies and nested provider data unconstrained. Provider and runtime status are
  unchanged.
- The next 2026-07-19 MCP status-range hardening bounds stored synthetic HTTP response statuses to
  100 through 599 and provider-error outcomes to 400 through 599 while allowing unassigned in-range
  values and keeping JSON-RPC error codes independent. Provider and runtime status are unchanged.
- The subsequent 2026-07-19 MCP fixture-URL hardening detects scheme-qualified URLs, permits only
  valid HTTPS on exact synthetic example hosts, and rejects other schemes, invalid ports, and URL
  credentials. Provider and runtime status are unchanged.
- The next 2026-07-19 MCP fixture-retention hardening limits each committed synthetic fixture to
  16 KiB and rejects oversized files before parsing. Provider response schemas and runtime status
  remain unchanged; raw live evidence remains outside git.
- The subsequent 2026-07-19 MCP fixture-decoding hardening rejects duplicate JSON object names at
  every nesting level before contract validation. This prevents parser-dependent fixture evidence
  while leaving provider response schemas and runtime status unchanged.
- The next 2026-07-19 MCP fixture-number hardening rejects `NaN`, `Infinity`, and `-Infinity`
  before contract validation, including inside provider-owned extension data. Finite numeric
  values, provider response schemas, and runtime status remain unchanged.
- The subsequent 2026-07-19 MCP fixture-key hardening classifies sensitive and raw-transcript
  fields from literal JSON object names, preventing dotted provider-extension keys from bypassing
  redaction or retention checks. Provider response schemas and runtime status remain unchanged.
- The next 2026-07-20 MCP fixture-placeholder hardening removes the `oauth` and `token` value
  exemption for sensitive keys. Those values remain valid in the dedicated `auth_mode` field but
  cannot satisfy redaction for sensitive keys; provider response schemas and runtime status remain
  unchanged.
- The subsequent 2026-07-20 MCP fixture numeric-overflow hardening routes JSON floating-point
  decoding through a finite-value check. Exponent forms that would decode as infinity now fail
  closed; representable finite values, provider response schemas, and runtime status remain
  unchanged.
- The first 2026-07-17 #59 TUI preview UX adds an Assessments-tab
  `preview:assessment-run` command and local modal. It validates or prefills an assessment UUID,
  reuses the CLI dry-run plan builder and redacted preview adapter, displays operation/method/path/
  params/body plus `No request sent`, and exposes no client, apply flag, mutation service, export,
  or persistence path.
- The second 2026-07-17 #59 TUI preview UX adds a Tests-tab `preview:test-status` command and
  local modal. It validates or prefills a test UUID, reuses the CLI `tests get-status` plan builder
  and redacted preview adapter, displays the GET operation/method/path/params plus
  `No request sent`, and retains the same no-client, no-apply, no-export, and no-persistence
  boundary.
- The third 2026-07-18 #59 TUI preview UX adds an Assessments-tab `preview:new-test` command and
  local modal. It validates or prefills an assessment UUID, requires and trims a test name, reuses
  the CLI `tests create` plan builder and redacted preview adapter, displays the bounded JSON body
  plus `No request sent`, and retains the no-client, no-apply, no-export, and no-persistence
  boundary.
- The fourth 2026-07-18 #59 TUI preview UX adds a Tests-tab `preview:test-scenarios` command and
  local modal. It validates or prefills a test UUID, validates and stably deduplicates one or more
  comma-separated scenario UUIDs, reuses the CLI `tests add-scenarios` plan builder and redacted
  preview adapter, bounds long scenario lists, and retains the no-client, no-apply, no-export, and
  no-persistence boundary.
- The fifth 2026-07-18 #59 TUI preview UX adds an Assessments-tab
  `preview:assessment-defaults` command and local modal. It validates or prefills an assessment
  UUID, accepts optional comma-separated asset and asset-group UUID lists while requiring at least
  one target type, stably deduplicates each list, reuses the CLI `assessments update-defaults` plan
  builder and redacted preview adapter, and retains the no-client, no-apply, no-export, and
  no-persistence boundary.
- The sixth 2026-07-18 #59 TUI preview UX adds a Scenarios-tab `preview:new-assessment` command
  and local modal. It validates or prefills a scenario UUID, accepts and stably deduplicates one
  or more comma-separated scenario UUIDs, requires and trims an assessment name, reuses the CLI
  `assessments create` plan builder and redacted preview adapter, and retains the no-client,
  no-apply, no-export, and no-persistence boundary.
- The seventh 2026-07-18 #59 TUI preview UX adds an Assessments-tab
  `preview:assessment-from-template` command and local modal. It requires and validates a template
  UUID and trimmed assessment name, accepts an optional validated blueprint UUID, reuses the CLI
  `assessments create-from-template` plan builder and redacted preview adapter, and retains the
  no-client, no-apply, no-export, and no-persistence boundary. All plans approved by the current
  TUI preview design are now implemented, and both the keyboard help overlay and Status tab state
  that previews never send requests. Further expansion requires a separate scope review.
- PR #133 merged the cumulative architecture and TUI handoff as commit
  `8ecb6ba6ee05c4ed2563a35defad2e5bba04648b` on 2026-07-18. Issue #59 closed as completed, and
  post-merge CI run `29631047260` passed on Python 3.10, 3.11, and 3.12. Any future preview
  expansion requires a new reviewed scope; this merge does not change the production-ready
  release from `v0.1.26`.
- Follow-up implementation on 2026-07-16 and 2026-07-17 completed eighteen small #55 TUI
  decomposition slices by
  extracting task lifecycle and blocking executor handoff helpers into
  `src/attackiq_cli/tui_tasks.py`, moving pure
  structured-filter parsing and sort resolution into `src/attackiq_cli/tui_filters.py`, moving
  pure record text builders into `src/attackiq_cli/tui_record_text.py`, moving pure result
  grouping and list sort/filter helpers into `src/attackiq_cli/tui_record_lists.py`, moving pure
  shortcut/palette/runtime-error display helpers into `src/attackiq_cli/tui_display.py`, moving
  shared widgets and the status tab into `src/attackiq_cli/tui_widgets.py`, moving the shared
  Textual stylesheet into `src/attackiq_cli/tui_styles.py`, moving shared TUI export path and
  file-writing helpers into `src/attackiq_cli/tui_exports.py`, moving Settings tab state,
  rendering, filtering, export actions, and record/detail builders into
  `src/attackiq_cli/tui_settings.py`, moving the Scenarios tab state, async loading, rendering,
  filtering, paging, detail, exports, and view-state restoration into
  `src/attackiq_cli/tui_scenarios.py`, moving the Assessments tab state, async loading, rendering,
  filtering, paging, detail, exports, and view-state restoration into
  `src/attackiq_cli/tui_assessments.py`, moving the Tests tab state, async loading, rendering,
  filtering, paging, detail, exports, and view-state restoration into
  `src/attackiq_cli/tui_tests.py`, moving the Assets tab state, async loading, rendering,
  filtering, paging, detail, exports, and view-state restoration into
  `src/attackiq_cli/tui_assets.py`, moving the Results tab models, state, async loading, view-mode
  grouping, rendering, filtering, paging, detail, exports, and view-state restoration into
  `src/attackiq_cli/tui_results.py`, moving the Textual app shell, tab orchestration,
  command-palette dispatch, cache/status actions, paging/export routing, help, and focus controls
  into `src/attackiq_cli/tui_app.py`, reducing `src/attackiq_cli/tui.py` from 5084 to 402 lines, and
  moving the TUI runtime state model and auth/base-URL/spec-cache/environment/workspace display
  derivation into `src/attackiq_cli/tui_provider_state.py`, reducing
  `src/attackiq_cli/tui_provider.py` from 853 to 758 lines, and
  fixing deterministic review worktree status reporting.
- The subsequent 2026-07-17 #55 Scenario Wizard slice moved create dry-run planning, isolated apply
  execution, temporary configuration transport, runtime dependency setup, and generated-file
  result collection into `src/attackiq_cli/scenario_wizard_create.py`, reducing
  `src/attackiq_cli/scenario_wizard.py` from 1531 to 1240 lines while preserving CLI behavior,
  subprocess environment isolation, redaction, and compatibility imports.
- The next 2026-07-17 #55 Scenario Wizard slice moved cache resolution, wrapper ZIP inspection,
  runtime-bundle validation summaries, bundle-copy planning, and bundle-copy apply behavior into
  `src/attackiq_cli/scenario_wizard_runtime.py`, reducing `src/attackiq_cli/scenario_wizard.py` to
  1019 lines while preserving sensitive-file suppression, validation, CLI behavior, and
  compatibility imports.
- The final 2026-07-17 #55 Scenario Wizard slice moved image-tar runtime inspection, bounded layer
  spooling, Docker whiteout/index handling, selected-file materialization, safe path normalization,
  sensitive-file exclusion, and requirements credential filtering into
  `src/attackiq_cli/scenario_wizard_image.py`, reducing `src/attackiq_cli/scenario_wizard.py` to a
  305-line orchestration and compatibility facade while preserving image prepare behavior and
  security controls.
- The final identified #55 oversized-module slice moved GitLab retry/client handling and the
  apply-gated GitLab issue-update and AttackIQ assessment-creation executors into
  `src/attackiq_cli/joiner/det_pipeline_apply.py`, reducing
  `src/attackiq_cli/joiner/det_pipeline.py` from 907 to 789 lines while preserving its imports,
  deterministic stages, artifacts, CLI behavior, explicit network timeout, and apply gate. The
  deterministic review now reports no modules above the 800-line architecture threshold.
- The 2026-07-18 #55 closeout adds a fail-closed architecture check to
  `scripts/deterministic_review.py` and runs it from both `scripts/quality_gate.py` and GitHub
  Actions. Python modules under `src/` may be at most 800 lines; focused tests prove the 800-line
  boundary passes and 801 lines fails with the offending path and count. The completed
  decomposition is now a maintained invariant rather than an open extraction queue. This does not
  change the production-ready release from `v0.1.26`.
- Operator runbook: `docs/PRODUCTION_OPERATOR_RUNBOOK.md`.
- Public release guidance: `docs/PUBLIC_RELEASE.md`.
- Release-prep evidence checklist: `docs/RELEASE_PREP_EVIDENCE_CHECKLIST.md`.
- No-Artifactory evidence template: `docs/NO_ARTIFACTORY_RELEASE_EVIDENCE_TEMPLATE.md`.
- Release-audit wrapper evaluation: `docs/RELEASE_AUDIT_WRAPPER_EVALUATION.md`.
- Dependency lock policy: `docs/HASH_PINNED_LOCK_EVALUATION.md`.
- Tag governance: historical tag `v1.0.0` is stale and tracked in GitHub issue #34; do not use it
  as the current release line.

## Current Capabilities

- API-generated results CSV export is deferred as of 2026-12-07. Unresolved response, completeness,
  job, and download contracts are captured in a
  [vendor feature request draft](RESULTS_CSV_EXPORT_CONTRACT.md#vendor-feature-request-draft);
  submission is not recorded. Other development can proceed without provider answers. Existing
  local CSV formatting and the adopted schema's unsupported-workflow checks remain unchanged.
- Load the bundled OpenAPI schema or an override path to index AttackIQ operations.
- Unreleased development adopts the reviewed provider schema (222 operations, 187 paths) with
  explicit unavailable-workflow errors. Asset detail reads use the documented detail ID; inventory,
  omitted-filter, blueprint-input, metadata CSV, and reconciliation-apply restrictions are listed
  in [Provider Schema Adoption](API_SCHEMA_ADOPTION.md). This is not a release or GA promotion.
  Missing or opaque declarations in a full schema do not enable metadata/blueprint workflows;
  generic-call form and file fields enforce the same blueprint policy as JSON.
- Unreleased schema caches use source-content hashes and a cache-format version, invalidating
  same-size replacements that retain timestamps. Legacy or corrupt disk caches fall back to the
  readable source, including cache read-permission failures. Cache format version 3 records the
  current interpretation. Missing or invalid source files cannot be hidden by an old index. See
  [cache policy](API_SPEC_COMPATIBILITY_REVIEW.md#t4-preparation-status) and the
  [adoption policy](API_SCHEMA_ADOPTION.md) for current behavior.
- Unreleased shared JSON pagination follows validated same-origin/same-path continuations,
  preserves filters and repeated rows, and bounds loops. Results summary CLI/TUI views remain
  numbered and reject cursor responses. Safe-method 429 retries honor valid Retry-After values
  within 30 seconds; longer waits fail without early replay. Async-export opt-in disables automatic
  retries, including when any repeated selector value opts in. JSON iteration also rejects
  repeated export opt-ins. See [pagination compatibility](API_PAGINATION_COMPATIBILITY.md) for
  scope, limits, and regression evidence. Cross-tool compatibility acceptance is recorded in the
  [candidate readiness record](RELEASE_V0_2_0.md#qualification-and-remaining-gates); validated
  workflow pins remain unchanged.
- Unreleased development rejects duplicate operation IDs during schema indexing. Asset and
  blueprint wrappers require their stable operation IDs, exact GET paths, and matching required
  path inputs with string names before HTTP or Platform API adapter creation. Unsupported overrides
  fail locally with guidance to use the bundled or a compatible schema. CLI, services, and TUI share
  these guards. The adopted schema uses the separately reviewed asset detail ID and deliberately
  leaves the unsupported asset/blueprint list workflows unavailable.
- List, search, and describe operations by tag, field selection, and `operationId`.
- Invoke OpenAPI operations with validated path/query parameters, JSON bodies, optional form data,
  explicit timeouts, TLS verification, and redacted logs.
- Store config in a user config directory with environment-variable overrides for automation.
- Provide first-class read-only wrappers for tags, scenarios, assets, asset groups, blueprints,
  integrations, source types, assessment schedules, EDR scan schedules, templates, results,
  validation results, assessments, and tests.
- Provide dry-run/apply-gated mutation commands for approved assessment, test, tag-creation,
  scenario-tagging, and custom-scenario upload workflows.
- Reconcile normalized Anvilogic threat scenarios against complete AttackIQ scenario exports using
  exact ATT&CK/platform evidence, including canonical Linux-distribution and macOS runtime aliases;
  generate private assessment/test and Daybreak gap plans; and explicitly apply verified
  zero-test-template plans with provenance-backed reruns.
- Export common datasets to JSON or CSV.
- Launch a read-only Textual TUI with list/detail views, structured filters, command palette,
  cache controls, export shortcuts, and contextual local new-assessment,
  assessment-from-template, assessment-default targets, assessment-run, new-test, test-scenario
  assignment, and test-status request previews.
- Join AttackIQ exports with issue CSVs through deterministic local workflows.
- Validate local scenario catalogs through `attackiq catalog`.
- Maintain a reusable EASM initial-access custom-scenario workspace whose network probes require
  explicit approval, exact product/version gates, bounded timeouts, and fixed non-exploitative
  request shapes. Generated packages, response captures, and deployment evidence remain local.
- Provide a current campaign workspace in `custom-scenarios/current-threat-actors/`
  with 28 benign surrogates, three assessments and nine tests, explicit empty-template selection,
  reviewed upload fingerprints, owned-scenario tagging, closed execution gates, and offline tests.
  Campaign tagging uses missing-only sequential `scenarios tag` writes, terminal audit/support
  evidence for prior bulk requests, a private pending-operation ledger and read-only monitoring.
  Native behavior validation requires a separately verified range, SaaS tenants and telemetry;
  private deployment state and evidence remain outside Git.
- Capture redacted configuration backups with `attackiq backup configs`.
- Build validated enterprise package promotion artifacts from public release tags without storing
  registry credentials, include the exact `constraints.txt` install record in package artifacts,
  generate offline SBOM, dependency-integrity, and package provenance/dependency inventory
  evidence, verify generated or downloaded package artifact directories before promotion or
  install, create credential-free Artifactory promotion evidence for operator-owned uploads, create
  credential-free signing/attestation evidence for enterprise signing workflows, and verify
  generated enterprise evidence files offline.

## Configuration Backup Boundary

`attackiq backup configs` is read-only and writes redacted artifacts plus `manifest.json`. It
defaults to `integrations,source-types,detection-rules`, refuses repo-local output paths when
detectable, rejects write-like endpoint-catalog entries, and has no raw-response output mode.
Unreleased development validation also rejects duplicate JSON object keys at every catalog
nesting level before client or output-directory creation, without echoing their names or values.
It also rejects non-finite JSON numbers, including overflowing exponents, and Boolean schema
versions. Valid finite numeric query parameters remain supported.
Catalog domain names are normalized to lowercase and checked against `[a-z0-9][a-z0-9-]*`,
with `manifest` reserved to prevent artifact filename collisions.
Valid domain names retain trailing hyphens in artifact filenames, and the artifact writer
independently refuses the reserved `manifest.json` name.
Unreleased paginated backups also keep loop-controlled `page` and requested `page_size`
authoritative over catalog query defaults, preventing repeated fixed-page requests while
preserving other filters and `--max-pages` bounds.
Unreleased catalog validation rejects undeclared root and endpoint-entry fields, matching the
published schema, while allowing endpoint-specific names inside `query_params`. Rejection precedes
client and output creation and omits undeclared names and values from errors.
Catalog validation also rejects explicit wrong-type optional fields and non-scalar query values;
omitted fields retain their defaults. Query values may be strings, finite numbers, Booleans, or
null, matching the published schema.
Unreleased validation requires root-relative catalog paths without authority, query, fragment,
whitespace, backslashes, or dot segments, checking percent-encoded forms and malformed escapes
before requests or output creation. Rejected paths are not echoed in errors.
Paginated backup responses must explicitly contain a `results` array in unreleased development.
Missing or wrong-type fields fail the run, including on later pages, instead of producing a
successful empty or partial domain artifact. Earlier domains' artifacts may remain after failure;
the final manifest is not published.
Unreleased artifact and manifest JSON publication uses private temporary files in the output
directory and renames them only after a successful write and close. Write failures do not expose
partial final files; temporary-file cleanup is attempted, and earlier completed domain artifacts
may remain. POSIX file permissions are `0600` from creation.
Unreleased manifests also record requested `pagination.page_size` and `pagination.max_pages`
(`null` for no CLI page-count cap). These additive fields describe configured scope, not a
guarantee of completeness or evidence that truncation occurred.
Backup output must be a new or empty directory. Unreleased development reports file destinations
and output-preparation filesystem failures as backup errors before client creation, preserving
existing files and omitting raw filesystem exception details.
The unreleased backup CLI HTTP-error handler also omits raw exception text, request URLs, and
response bodies while retaining HTTP status and connection/timeout hints.
Unreleased shared-client request logs identify operations by ID rather than URL. Prepared-request
debug events record parameter/header counts instead of values; completion and error events retain
status, duration, and exception class where applicable. This applies to commands using
`AttackIQClient`; it does not change explicit dry-run previews or third-party logging.

Configuration-backup artifacts are planning evidence, not exact secret restoration. Secret values
must be re-entered from the authoritative secret manager during restore.
`docs/BACKUP_DOMAIN_INTAKE_OBSERVABLE_FIELD_MAPPINGS.md` documents observable field mappings as an
optional `needs-redaction` endpoint-catalog backup domain. It requires explicit `--include` and
`--endpoint-catalog` options and is not enabled in default coverage.
The [detection-rule wrapper review](DETECTION_RULE_WRAPPER_REVIEW.md#implementation-follow-up-2026-11-25)
records the later unreleased unified mitigation inventory, limited to seven summary fields.
Rule bodies and related tenant context remain outside that wrapper's output.

## Public Safety Boundary

Public release preparation is now guarded by `scripts/check_public_safety.py`, which scans tracked
files and built wheels for blocked private references and disallowed packaged paths. The standard
quality gate runs this check before linting, typing, tests, and docs validation.

GitHub Actions use Node 24-compatible official action majors (`actions/checkout@v6` and
`actions/setup-python@v6`) to avoid Node 20 runner deprecation drift.

Public mirror publication is guarded by `scripts/check_public_mirror.py`, which exports a source
snapshot, writes `PUBLICATION_MANIFEST.json`, verifies the snapshot with public-safety rules, and
initializes a throwaway one-commit public repository. Strict publication runs must use a clean
tagged ref, such as `python3 scripts/check_public_mirror.py --ref vX.Y.Z`.

Source-secret scanning is guarded by `scripts/check_secret_scan.py`, which scans tracked and
untracked source text for likely committed credentials, uses the reviewed
`security/secret-scan-allowlist.json` configuration, and reports only path, line, and rule labels.

The `v0.1.27` tag-time CI evidence passed for source commit
`6c26c502bfa16000fcb6bf8c4482b414f9bf8963` in run `29769671071`, including Python 3.10, 3.11,
and 3.12 jobs with dependency constraints, release governance, public safety, secret scan, public
mirror dry run, AIQ Assist MCP contract gates, Ruff, mypy, pytest, doc links, deep-dive checks, tag
and package version alignment, and dependency audit. Current `master` may include later release
closeout documentation commits after the tag; rerun local and CI gates before the next tag.

## Enterprise Package Boundary

Enterprise package promotion is guarded by `scripts/build_enterprise_package.py`, which clones the
public GitHub tag, validates the source and built wheel with the public-safety policy, copies the
wheel and `constraints.txt` into an operator-selected output directory outside the repo, writes
`SHA256SUMS`, records `ENTERPRISE_PROMOTION_MANIFEST.json`, writes
`ENTERPRISE_PACKAGE_SBOM.spdx.json`, writes `ENTERPRISE_DEPENDENCY_INTEGRITY.json`, and writes
`ENTERPRISE_PACKAGE_PROVENANCE.json`.
`scripts/verify_enterprise_package.py` independently checks the package directory manifest,
checksums, safe artifact names, wheel public-safety status, declared install constraints,
dependency integrity, SBOM, and package provenance before Artifactory upload or after download from
an enterprise package repository. Use `--require-constraints` for current enterprise package
promotion and post-download verification so missing `constraints.txt` records fail closed.
`scripts/build_artifactory_promotion_evidence.py` validates a verified package directory and writes
credential-free promotion evidence with upload filenames, SHA256 values, target paths, post-upload
verification steps, and install smoke checks.
`scripts/build_signing_attestation_evidence.py` validates a verified package directory and writes
credential-free signing evidence with subject filenames, SHA256 values, expected detached signature
files, expected attestation files, predicate requirements, and standardized external evidence field
groups for signature, attestation, and trust-root verification.
`scripts/verify_enterprise_evidence.py` re-runs package verification with required constraints,
then cross-checks generated Artifactory and signing evidence against local artifacts, package
identity, target paths, required checklists, signing subjects, expected signing outputs, and the
external signing/attestation/trust-root evidence field standard. Use `--require-artifactory
--require-signing` when both evidence files are expected for an enterprise promotion record.
`docs/NO_ARTIFACTORY_RELEASE_EVIDENCE_TEMPLATE.md` standardizes public-safe evidence for package
build, package verification, generated evidence checks, artifact digests, and local wheelhouse
install simulation when direct Artifactory access is unavailable.
`docs/RELEASE_PREP_EVIDENCE_CHECKLIST.md` standardizes pre-tag release evidence for dependency
constraints, public safety, secret scan, public mirror dry-run, dependency audit, constraints audit,
and local quality-gate results.
`docs/POST_DOWNLOAD_PACKAGE_EVIDENCE_CHECKLIST.md` standardizes final package acceptance evidence
after download by cross-checking the wheel, constraints, SBOM, dependency integrity, provenance,
signatures, attestations, trust-root verification, and install smoke evidence against one external
release record.
`docs/RELEASE_AUDIT_WRAPPER_EVALUATION.md` keeps the template plus individual validation scripts as
the current evidence standard and defers any executing release-audit wrapper until redaction,
output-location, command-manifest, and non-upload boundaries are explicit.

These scripts do not upload to Artifactory, accept registry credentials, accept signing keys, sign
artifacts, verify enterprise trust roots, or attach package artifacts to the public GitHub release.
Operators promote the generated wheel, install constraints, checksums, manifest, SBOM, dependency
integrity, provenance, optional promotion evidence, and optional signing evidence through their
approved enterprise package workflow outside this repository.

Release operators should use least-privilege GitHub, package-repository, and signing credentials
scoped to the specific release handoff. Enterprise trust-root verification, credential expiry, and
repository permission evidence remain in the enterprise release system, not in this repository.

Do not commit:

- tokens, cookies, HAR files, bearer headers, or signed URLs
- raw tenant responses or screenshots containing tenant data
- generated scenario packages, runtime caches, live-smoke evidence, or backup output directories
- local workstation paths or private repository names

## CLI Surface Area

- Unreleased `attackiq unified-mitigations list` inventories the API's unified mitigations,
  without assuming a detection-only type mapping. It returns seven allowlisted fields on one
  explicit page (default 1, size 50; size limit 200). Inactive and empty-content records are
  excluded by default. No raw output, related counts, detail retrieval, or writes are exposed.
  See [operator options](wiki/operator-guide.md#unified-mitigation-commands) and the
  [projection and fixture review](DETECTION_RULE_WRAPPER_REVIEW.md#implementation-follow-up-2026-11-25).
- Unreleased development behavior: empty command groups and missing required arguments,
  options, option values, or conditional inputs show the affected command's full help once,
  followed by an error, and exit with 2. Explicit `--help` exits with 0. Required-input checks
  precede requests, mutations, and output writes; valid defaults and interactive `call` prompts
  remain supported. This change does not alter the published production release.

Representative commands:

```bash
attackiq spec list --limit 10
attackiq spec show <operation-id>
attackiq call <operation-id> --param page=1 --param page_size=20
attackiq config validate
attackiq integrations list --status ACTIVE
attackiq source-types list --company-id <company-id> --connector-id <connector-id>
attackiq assessment-schedules list --output assessment-schedules.json
attackiq edr-scan-schedules list --enabled true --output edr-scan-schedules.json
attackiq backup configs --output-dir /tmp/aiq-config-backup-20260522T120000Z
attackiq catalog validate --path catalog
attackiq export assessments --output assessments.csv
attackiq tui
```

See [README](https://github.com/hubert-cumberdale/attackiq-cli/blob/main/README.md)
for installation and first tasks, and the
[operator guide](wiki/operator-guide.md) for detailed command-family examples,
output rules, configuration, completion, and TUI controls. The README quickstart
targets the production-ready `v0.1.27` release; development-only help behavior is
documented separately in the operator guide.

## Known Limitations

- Request body validation is intentionally lightweight; complex semantic validation remains
  server-authoritative.
- Most first-class list commands fetch one explicit page unless documented otherwise.
- The TUI is read-only.
- Scenario upload/tagging, tag creation, and assessment/test mutation commands are dry-run by
  default; `--apply` performs the network request where supported.
- Scenario-driven `assessments create` uses a synthetic route outside the bundled OpenAPI
  contract. On `403`, it reports the
  [empty-template workaround](wiki/attackiq-assessment-workflows.md#scenario-driven-creation-compatibility)
  and exits without automatic fallback. Dry-run success does not verify tenant access;
  `create-from-template` preserves the returned `project_id` for subsequent test creation.
- Endpoint-catalog backup domains must be sanitized, reviewed, fixture-backed, and read-only before
  use.
