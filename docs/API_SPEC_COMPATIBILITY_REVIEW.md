# API Spec Compatibility Review

Reviewed: 2026-12-01. Status updated: 2026-12-05. Operation guards, paging/backoff hardening,
content/version caching, and conditional provider-schema adoption are implemented in unreleased
development. The inventory and the original T1-T4 status records below describe the pre-adoption
comparison and implementation sequence. This remains a compatibility record, not a complete API
reference.

**Current disposition:** the supplied source was adopted in unreleased development on 2026-12-05
with explicit unsupported-workflow errors, as authorized by the user. The earlier blocked statuses
and prerequisite sequence below describe the pre-adoption plan. The
[adoption record](API_SCHEMA_ADOPTION.md) supersedes them for current runtime behavior; unresolved
provider questions remain open for future capability restoration and CSV delivery.

The supplied attackiq-api.yaml is available and is the provider reference for this review. Its
SHA-256 was rechecked on 2026-12-05 and exactly matches the source identified below. Statements
about unresolved provider evidence refer to missing or contradictory details inside that file.
Its declared request constraints now supply the request-validation fixture
directly; the remaining omission, response-envelope, and CSV-delivery questions remain open.

## T1 Implementation Status

Historical pre-adoption status, implemented on 2026-12-02 with a fail-closed compatibility policy. Asset and blueprint wrappers
retain their current operation IDs and require the exact expected GET paths and matching required
path parameters. Missing, rebound, or malformed bindings produce an actionable unsupported-schema
error before a client request or Platform API adapter is created. Provider IDs are not guessed or
aliased; the candidate's asset and blueprint bindings remain unsupported until T2 supplies a
reviewed contract. Indexing also rejects duplicate operation IDs instead of overwriting them.
Path-parameter names must be strings; malformed list/object names receive the same controlled
unsupported-schema error without including their values or raising an unhandled type error.

`src/attackiq_cli/spec.py` owns the shared guard, used by asset and blueprint CLI/services plus
the asset parity command. TUI reads inherit the service guards. Synthetic old/candidate/restored
blueprint subsets in `tests/fixtures/api_spec_bindings.json` and
`tests/test_operation_bindings.py` cover method/path/path-input checks, duplicate IDs, native
list/page/detail requests, CLI errors, TUI reads, Platform API preflight, and blueprint availability.
The restored blueprint fixture verifies an explicitly present binding; it is not provider evidence
that the omitted endpoint remains available. Compatible mocked detail reads target only the detail
path, and candidate failures make no HTTP request.

T2 provider evidence, T4 schema adoption, T5 CSV implementation, and T6 optional wrappers remain
pending; T3 client hardening is recorded below. No tenant requests, export jobs, downloads, or
provider outreach occur in T1.
No cross-tool playbook impact: this guard rejects incompatible local schema overrides while keeping
the bundled command syntax, request routes, artifacts, and governed workflow sequencing unchanged.
The new local preflight error is documented in the operator guide; future adoption and export
workflow changes still require their own impact review.

## T2 Offline Regression Status

The original offline increment preserved runtime behavior and the previous bundled schema. It adds regression cases
for every one of the 91 omitted query names across 11 GET operations: bundled coercion/CLI dry-run
acceptance, candidate rejection before client construction, malformed typed inputs, and the
separate zero-query-name fallback. The candidate asset collection is selected by its actual ID in
generic-call tests so the T1 wrapper guard does not hide the filter mismatch.

Synthetic scenario fixtures check export/summary fields, object/encoded/null/non-object
descriptions, and reconciliation gaps when technique tags or platform metadata are absent. Template
fixtures verify with/without-blueprint agreement across the strict CLI builder, shared plan, TUI
preview, and mocked service request under both request-schema fragments. The candidate's permissive
extra-property behavior means local strict validation still accepts blueprint; this is not proof
of server support.

Tests and sanitized fixtures are in `tests/test_api_spec_omitted_queries.py`,
`tests/test_api_spec_payload_contracts.py`, `tests/fixtures/api_spec_omitted_queries.json`, and
`tests/fixtures/api_spec_payloads.json`. Structural subsets identify their source hashes; all
payloads are synthetic. No new provider evidence was supplied. T2 remains incomplete until each
omission/projection question has a reviewed provider-backed disposition. The
[provider evidence intake](API_SPEC_PROVIDER_INTAKE.md) groups all 91 query names and the remaining
route/input/projection questions without duplicating this audit's field inventories.

## T3 Implementation Status

Implemented on 2026-12-03 with synthetic offline regressions. Shared JSON iteration now follows
validated paging state from same-origin/same-path continuation URLs, preserves original filters
and repeated rows, and enforces cycle and request bounds. Existing numbered markers remain
supported; explicit request limits count fetched pages from the chosen start. Numbered results
summary CLI/TUI views report cursor responses as unsupported instead of guessing page numbers.

Safe methods honor bounded seconds/date Retry-After values for 429; over-budget waits fail without
an early replay. Async-export GET opt-in disables automatic retry, including any opted-in repeated
query value. JSON iteration also rejects repeated export selectors. No job, CSV download, server
snapshot, or tenant concurrency contract is inferred. The
[pagination compatibility record](API_PAGINATION_COMPATIBILITY.md) defines exact policies, shared
and independent consumer boundaries, regression coverage, and the pending central-playbook review
before release. Provider gaps, the candidate count/envelope contradiction, T4 schema adoption, and
T5 CSV evidence remain unresolved. The original inventory below remains the pre-T1 baseline.

## T4 Preparation Status

Before conditional adoption was authorized, schema replacement was blocked on unresolved T2
provider questions. That historical gate was superseded by the explicit unavailable-workflow
policy in the adoption record. The independent cache-policy portion of T4 is implemented
in unreleased development. An offline synthetic reproduction showed that replacing a file with
different content of the same size and retaining its timestamp returned the old in-memory index.
The old timestamp/size disk-cache identity had the same invalidation gap.

| Cache concern | Implemented policy |
| --- | --- |
| Source identity | Read and hash the selected source on every load; key memory entries by resolved path, SHA-256, and cache-format version rather than timestamp/size |
| Source snapshot | Parse the exact bytes that supplied the hash, preventing a second source read from populating a differently keyed cache |
| Persistent format | Require an integer format version, matching source path/hash, and a canonical parsed-payload checksum; ignore legacy, incompatible, malformed, or corrupt entries and rebuild from the source |
| Validation | Index before writing a new disk cache, so duplicate operation IDs or invalid source mappings do not create a new persistent entry |
| Missing/invalid source | Fail the load instead of returning an old cached index; a readable source is always required |
| Non-JSON YAML values / write errors | Preserve valid source loading and memory reuse when examples cannot round-trip losslessly through JSON (including binary data or numeric mapping keys), or a cache write fails |
| Controls and diagnostics | Keep existing directory/disable settings and `file`, `disk-cache`, and `memory` labels; disabling the disk cache does not disable in-process reuse |

The payload checksum detects accidental corruption, not provider authenticity or a separate
security boundary against a user who can edit both source and cache. The format version must be
bumped when cache interpretation changes. No runtime schema, operation aliases, response
projections, or CLI options are changed by this cache preparation.

`tests/test_spec_cache.py` covers same-size/same-timestamp ID/path changes in memory and disk,
timestamp-only changes, format changes, exact legacy entries, corrupt payloads/checksums, unreadable
or deleted source, invalid source, source replacement during parsing, duplicate IDs, binary examples,
and cache-write failures. Existing cache tests in `tests/test_spec.py` continue to check reuse and
parse counts. Tests use synthetic local schemas and private temporary directories, with no tenant
requests, provider outreach, jobs, or downloads.

No cross-tool playbook impact for this cache-format portion: it makes local discovery use the
selected file's current content while preserving command syntax, provider requests, artifacts,
and governed workflow sequencing. The separate T3 cross-tool review remains pending before release.
At this preparation stage, T4 was not complete. The later authorized adoption and its regression
coverage are recorded in Provider Schema Adoption; unresolved questions remain capability limits.

### Request Validation Review

An additional 112 offline generic-call probes compared the two reviewed schemas with synthetic
bodies and `--dry-run`; HTTP client construction was prohibited. These observations identify
local validation effects, not accepted server payloads:

| Method/path and field | Bundled versus candidate local behavior |
| --- | --- |
| POST `/v1/emm/edr_scan_schedules` and PUT/PATCH `/v1/emm/edr_scan_schedules/{id}`: `days_of_week`, `target_asset_ids` | Strings, arrays, numbers, and booleans fail the bundled object constraint but pass the candidate's unconstrained field. Null already passes in both because these fields are nullable |
| PATCH `/v1/test_scenarios/{id}`: `model_json` | Strings, arrays, numbers, booleans, and null fail the bundled object constraint but pass the candidate's unconstrained field |
| POST/PATCH unified mitigation and project-link request `metadata` fields | Generic `call` skips schema body validation for the `detection engineering` tag in both sources, so relaxing these component constraints introduces no new local acceptance in that command |
| POST `/v1/mssp/public/partner/{id}/sso_settings`: no request body | Bundled local validation rejects the missing required body; candidate local dry-run accepts its omission. Its `mssp_public` tag already skips property validation when a body is supplied, so omitted `company` cannot be described as a newly enforced or relaxed generic-call property check |

EDR create/update required-field lists also include read-only fields in both sources. The current
local validator checks those lists without request/response direction; the probes supplied complete
synthetic required fields to isolate the changed object constraints. This pre-existing behavior
does not establish a provider requirement to send read-only fields. T4's final validation review
must address that direction policy alongside the corrected contract; this increment changes no
body-validation rules. T2's blueprint payload regressions and the skipped-validation/read-only
warning note in the component inventory remain applicable.

On 2026-12-05, `tests/test_api_spec_request_validation.py` added 146 repeatable offline cases for
these validation effects. The final tests compare the hash-checked bundled schema with a sanitized
structural extract of nine request operations from the supplied provider file, replacing the
initial synthetic schema mutations. Payloads remain synthetic. The extract retains validation
constraints, operation bindings, parameters, tags, security alternatives, and local reference
closures while excluding response bodies, prose, examples, defaults, and extensions. It exercises
the original scalar/array/null probes plus valid objects, EDR read-only required fields, supplied
SSO bodies with/without company, and whole-body requirements before tag-based validation skips.
All CLI probes use `--dry-run --auth-scheme none` and prohibit HTTP client construction.

`tests/fixtures/api_spec_request_contracts.json` records the provider SHA-256 without a source
location. To compare it with a supplied file, run:

```bash
.venv/bin/python scripts/check_api_spec_request_contracts.py --provider-spec <provider-schema-file>
```

The checker hashes and parses the same source bytes without schema caches or network access.
It fails on source-hash or projected-contract drift. Its explicit `--write` mode refreshes the
extract for review; a changed source still requires the compatibility audit before adoption.
Ordinary tests use the committed extract and do not require a workstation file. This establishes
documented request constraints, not server acceptance or resolution of response-contract gaps.

The regressions preserve current validation behavior for review; they do not approve read-only
request requirements or establish server acceptance. No cross-tool playbook impact for this
test-only increment: commands, validation policy, provider requests, artifacts, and workflow
sequencing are unchanged. T2 provider answers and T4's final direction-policy review remain pending.

## Evidence and Method

| Input | SHA-256 | Scope |
| --- | --- | --- |
| Previous bundle, before adoption | `d072e3f14525df944b810f7ccebfd9a4d3721cb2c2ff5245eeaeb94d6a6c9917` | Historical runtime contract; retained through structural regression fixtures |
| Supplied provider source; adopted `src/attackiq_cli/openapi.yaml` | `853546633cd4f3a1f4df8efb1c211d027332908233707af22c38d161aca00e5d` | Current unreleased runtime contract |

Both documents use OpenAPI 3.0.3. The informational version changes from `0.1.4 alpha (v1)`
to `0.1.4 alpha`; it does not identify a server deployment. The root `blueprints` tag disappears.
Title, description, remaining root tags, and security scheme definitions are unchanged. Treat these
metadata edits as compatible (C); record them during T4 adoption without changing release status.

Before extracting evidence, inspected root metadata, extensions, servers, descriptions, defaults,
enums, examples (including YAML binary CSV samples), URL/contact locations, and sensitive field
names. Neither document declares servers or vendor extensions. Candidate contact-like examples use
reserved example domains; one other sample download URL is already present in the bundled schema.
Private-path and secret detectors returned zero findings. This is not permission to copy sample
identifiers or hosts: all sample rows, URLs, contacts, opaque identifiers, internal issue references,
and implementation prose are excluded from this report. Only operation/schema names, structural
facts, hashes, and paraphrased contract evidence are retained. The source was read only; raw
comparison files remain outside Git.

Comparison keyed operations by HTTP method and exact path first, then checked operation IDs.
Compared parameter location/type/format/enum/required/default/serialization, request bodies,
security, response statuses/media, descriptions, and the cycle-safe transitive closure of local
`$ref` targets. Resolved JSON Pointer escapes when checking references. Constructed
`SpecIndex(candidate_mapping)` directly in memory, avoiding `from_file` and persistent schema
caches. This is an index/reference audit, not a claim of full OpenAPI validator conformance.

| Check | Bundled | Candidate |
| --- | --- | --- |
| Paths | 100 | 187 |
| Operations / indexed IDs | 118 / 118 | 222 / 222 |
| Missing / duplicate operation IDs | 0 / 0 | 0 / 0 |
| Unique local reference targets / unresolved references | 163 / 0 | 271 / 0 |
| Component schemas | 163 | 271 |

There are **107 added**, **3 omitted**, and **38 directly changed** operations. Of 115 shared
method/path bindings, 73 have changed reference closures: 30 also changed directly and **43 change
only through references**. Thus 81 shared operations have direct or transitive changes; 34 are
unchanged. Components comprise 117 additions, nine omissions, 82 changed shared schemas, and
72 unchanged shared schemas. Inventories below account for all these changes, including operations
whose only change is a description or required response-envelope fields.

No existing operation changes its security declaration; all 107 additions declare Account Token
or JSON Web Token alternatives. No new auth scheme is introduced. These declarations do not prove
permissions, ownership enforcement, or entitlement availability on a server.

## Classification and Disposition

Each inventory entry carries a classification and task disposition. Where an operation has mixed
changes, each part is classified separately. Severity describes the adoption risk to this client,
not a proven provider incident.

| Code | Meaning | Default disposition |
| --- | --- | --- |
| C | Compatible documented change; no demonstrated client failure | T4: retain existing behavior and review fixtures during adoption |
| I | Confirmed CLI incompatibility when using the candidate | T1 or T2: resolve before adoption; focused regression required |
| N | New documented capability, without a wrapper commitment | T5 for CSV; otherwise T6, deferred selection after adoption |
| P | Provider confirmation required; omission or contradiction is not server-removal evidence | T2/T3 for existing behavior, T5 for CSV; preserve current contract pending evidence |

## Findings and Affected Surfaces

| Finding | Class / severity | Evidence and consequence | Disposition |
| --- | --- | --- | --- |
| I1: asset ID reassignment | I / High | Candidate collection uses `v1_assets_retrieve`; old `v1_assets_list` is absent; detail becomes `v1_assets_retrieve_2`. List raises `KeyError`; old detail lookup selects the collection and discards the supplied path ID during rendering. | T1 |
| I2: blueprint lookup absent | I / High | `v1_blueprints_list` is missing from the candidate. `blueprints list` resolves it before requesting data and fails locally. This proves a missing binding, not server removal. | T1, with T2 provider prerequisite |
| I3: generic-call filter rejection | I / Medium | `cli_call.segregate_params` rejects an undeclared query name whenever some query names remain. Every omitted query parameter listed below encounters that condition, including asset collection under its new ID. Existing previously accepted calls become `BadParameter`. | T2 |
| P1: asset collection contract lost | P / High | `/v1/assets` retains four optional filters but loses paging/search/ordering and declares 200 with no body. CLI/TUI require a JSON `results` envelope. `/v2/assets` has the same incomplete collection declaration; it is not an established replacement. | T2 before T4 |
| P2: scenario response contracted | P / High | Shared `ScenarioSerializerRead` loses 17 properties, including scenario type, tags, platforms, model, and timestamps. Both new v3 and existing v1 routes reference this reduced schema. Exports and reconciliation rely on the omitted data; moving to v3 alone does not restore it. | T2 before T4 |
| P3: filters and blueprint input omitted | P / High | Assessment, scenario, EDR schedule, result, test-scenario, and other filters vanish from declarations. Template creation no longer declares `blueprint`. Handwritten wrappers still send their queries/bodies; server rejection or silent ignoring is unverified. | T2 |
| P4: paging and load limits | P / High | Results prose now describes default 10 / v1 cap 1000, keyset cursors without count, and company-level heavy-request 429 with `Retry-After`. The shared page iterator increments numbers instead of consuming `next` state. | T3 |
| P5: export contract conflicts | P / High | CSV selectors and jobs are described but 202/list schemas wrap jobs in conflicting paginated envelopes. Results still declares no CSV success media type. No completeness or download-origin guarantee is supplied. | T5 after T4 |
| C1: response and validation evolution | C / Medium | Additive response fields, stronger required envelope declarations, and relaxed object constraints do not by themselves break dictionary consumers. Relaxed request fields weaken local validation and need explicit acceptance during adoption. | T4 |

`SpecIndex._index` indexes by ID, not method/path, and would silently overwrite duplicate IDs.
Neither input has duplicates, but uniqueness alone does not catch I1: the reused ID is unique and
points to the wrong route. `client.render_path` substitutes only placeholders present in the
selected route, so an extra `id` cannot repair that binding.

Offline lookup/parameter probes reproduced I1-I3 against both in-memory indexes, including all
91 omitted query parameters (not just the representative named filters). Across source and
export scripts, 38 distinct bundled operation IDs appear as string literals: 35 preserve their
method/path, `v1_assets_list` and `v1_blueprints_list` disappear, and `v1_assets_retrieve` is rebound.
Variable operation selections were traced through result modes, validation detail selectors, the
unified mitigation constant, mutation builders, and backup catalog resolution. Catalog-supplied IDs
are external inputs; they require separate validation at adoption and cannot be exhaustively listed
from repository literals.

| Surface | Binding/data dependency and practical impact | Existing regression anchors |
| --- | --- | --- |
| Asset CLI/services/TUI | `cli_assets.py`, `services_assets.py`, `tui_provider.py`, and `tui_assets.py` use old list/detail IDs. The Platform API path still performs the old list lookup for auth in `cli_assets.py`, `cli_platform_api.py`, and `services_assets.py`, so selecting that backend does not bypass I1. Local list CSV/JSON output is affected too. | `tests/test_cli_assets.py`, `tests/test_services_assets.py`, `tests/test_services_platform_api_backend.py`, `tests/test_cli_platform_api_parity.py`, `tests/test_tui_assets.py` |
| Blueprints | `cli_blueprints.py` and `services_blueprints.py` require the omitted list operation. No replacement blueprint operation exists in the candidate. | `tests/test_cli_blueprints.py`, `tests/test_services_blueprints.py` |
| Assessment/test CLI and TUI | `services_assessment_tests.py` and `cli_export.py` send assessment filters omitted below; TUI provider shares query builders. Existing test list/detail IDs remain stable. | `tests/test_services_assessment_tests.py`, `tests/test_cli_export_assessments.py`, `tests/test_tui_assessments.py` |
| Payload builders and previews | `cli_build.py`, `mutation_plans.py`, `services_mutations.py`, `tui_mutation_preview.py`, and `tui_preview.py` can include `blueprint` in template creation. The relaxed schema still permits extra properties, so its removal does not itself prove local rejection. Synthetic out-of-spec mutation operations remain independent. | `tests/test_cli_build.py`, `tests/test_mutation_plans.py`, `tests/test_services_mutations.py`, `tests/test_tui_mutation_preview.py` |
| Scenarios, exports, joins | `services_scenarios.py` summarizes scenario type; `exporter.py` and both `scripts/export_scenarios_ttp.py` and `scripts/export_assessment_templates.py` read omitted scenario properties. TUI renderers use tags/type/capabilities; `anvilogic_reconcile.py` uses tags/platforms, and `anvilogic_apply.py` sends omitted `scenario_master_job_id`. Joiner consumes the resulting artifacts offline. Empty cells or lost coverage are risks if actual payloads match the reduced schema, not observed server losses. | `tests/test_exporter.py`, `tests/test_cli_export_scenarios.py`, `tests/test_export_assessment_templates.py`, `tests/test_tui_record_text.py`, `tests/test_anvilogic_reconcile.py`, `tests/test_anvilogic_apply.py`, `tests/test_joiner_join.py` |
| Results CLI/TUI | `services_results.py` uses stable summary/phase/log IDs, sends omitted summary `tag_id`, and always decodes JSON. Phase joins use retained `result_summary_id`/`scenario_job_id`; omitted `result_summary` is a different name. New DRM fields are not a reason to repurpose existing outcome fields. | `tests/test_services_results.py`, `tests/test_cli_results.py`, `tests/test_tui_results_provider.py` |
| Backups/integrations | `backup_fetchers.py` uses stable connector, source-type, and relations IDs. Added `sync_status` and unconstrained metadata require fixture/redaction review. Catalog operations already enforce GET plus exact path. Added company configuration routes do not automatically become backup domains. | `tests/test_backup_fetchers.py`, `tests/test_backup_artifacts.py`, `tests/test_cli_backup.py` |
| Unified mitigation wrapper | `services_unified_mitigations.py` binds `/v1/unified_mitigations_with_relations`, whose existing filters survive. The 18 omitted filters belong to `/v1/unified_mitigations`; they affect generic calls, not this summary wrapper. Its strict seven-field projection ignores added `sync_status`. | `tests/test_services_unified_mitigations.py`, `tests/test_cli_unified_mitigations.py` |
| EDR schedules, templates, tags | Schedule wrapper still sends `enabled`/`schedule_type`; nullable query changes do not affect non-null UUID inputs. Tag attachment uses retained `tag`, not omitted `tag_id`/`tagset`. Template and tag IDs are stable. | `tests/test_services_edr_scan_schedules.py`, `tests/test_services_templates.py`, `tests/test_services_tag_mutations.py` |
| Generic call / transport | `cli_call.py` derives validation and parameter routing from the index. `SpecIndex` does not expose/validate response schemas; `client.py` returns buffered responses, not streaming exports. Raw output decodes text and is not a verified CSV download implementation. | `tests/test_cli_call.py`, `tests/test_cli_call_body_validation.py`, `tests/test_cli_call_output.py`, `tests/test_client.py`, `tests/test_spec.py` |
| Contract suites | Command-tree and machine-output fixtures describe the existing interface; most service tests use synthetic operations and will not detect an ID-to-path reassignment automatically. Schema adoption needs explicit bindings and response-data checks. | `tests/test_cli_contract.py`, `tests/test_ga_machine_output_contract.py`, `tests/test_deep_dive_contracts.py` |

## Ordered Implementation Tasks and Acceptance Criteria

These are the original audit follow-up criteria. The later user-authorized conditional adoption
supersedes the requirement to resolve every omission before installing the provider source;
unsupported workflows now fail explicitly. The original questions remain relevant to capability
restoration and CSV delivery.

1. **T1: guard operation identity (High; I1/I2).** Define an explicit compatibility policy for
   stable public operation IDs versus provider ID changes. Assert method, exact path, and path
   parameter requirements before a wrapper sends. Do not alias the old asset detail ID blindly
   to the candidate collection. Blueprint support requires T2 evidence or a reviewed explicit
   unavailable-operation outcome; do not silently delete the command or synthesize a guessed route.
   Acceptance: asset collection and detail resolve to their intended distinct GET paths under both
   supported contracts, or fail locally with an actionable unsupported-contract error; blueprint
   availability follows documented evidence. Focused regressions must use both old/candidate
   structural fixtures and capture outgoing mock requests: CLI list/show, native service list/page/
   detail, Platform API auth lookup, and TUI detail. Prove no collection request can satisfy a detail
   read. Add a missing-blueprint regression that proves no request is sent, plus a restored-contract
   case if the provider confirms it. Retain duplicate-ID and missing-required-path checks.
2. **T2: resolve omissions and projection contracts (High; I3/P1-P3).** Obtain a corrected schema
   or reviewed provider contract for asset JSON pagination, blueprint route/input, each omitted
   filter below, and full scenario fields. Record per-item evidence and a keep/adapt/deprecate
   decision. Do not infer removal or replacement from an omission. Acceptance: every P/I3 item
   has an evidence-backed policy; handwritten CLI/services/TUI/export queries and generic `call`
   agree with it. For I3, add a parametrized regression for **every omitted query parameter**
   against both contracts, covering accepted parameters, controlled unsupported errors, type
   coercion, and no HTTP on rejection. Include the current zero-query-name fallback as a distinct
   behavior, not a workaround. Add scenario export/reconciliation fixtures proving tags, type,
   platforms, and description behavior (including null/non-object `description_json`) without
   silently claiming complete coverage. Verify template creation with/without blueprint across
   CLI builder, service, and TUI preview. Any public interface change requires separate docs and
   central-playbook impact review.
3. **T3: establish paging/completeness behavior (High; P4).** Review numbered and implicit/explicit
   cursor paths for results and any shared iterator users. Separate JSON history limits from CSV
   completeness. Specify same-origin continuation validation, query/filter preservation, bounded
   loops, duplicate handling, and company load controls. Acceptance: synthetic tests cover capped
   pages with total count larger than the page, opaque `next` cursors, absent count, updates causing
   repeated rows, termination, cursor/ordering conflict, and 429 `Retry-After`. Do not claim a
   snapshot or export completeness from these JSON descriptions. Current safe-method retries use
   exponential waits and do not honor `Retry-After`; review that gap with explicit bounds.
4. **T4: adopt the reviewed schema (Medium, dependent on T1-T3).** Sanitize source metadata, repeat
   the hash/index/duplicate/reference audit, review every component inventory item, and replace the
   bundle only in a separately scoped change. Acceptance: exact wrapper method/path assertions,
   generic call coercion/body fixtures, CLI contract suites, TUI projections/previews, backup
   redaction/catalog checks, and export fixtures pass offline. Explicitly review the removal of
   object constraints from request fields such as test-scenario `model_json`; document which
   invalid payloads no longer fail local validation. Preserve TLS/timeouts, safe logs, stable
   output fields, and auth alternatives. Run the full quality gate and all documentation/safety
   checks; no network smoke is implicit. Reconcile runtime schema caches by content/version policy
   if needed; do not install the raw candidate during this audit.
5. **T5: close CSV evidence gaps, then implement (High; P5/N).** First resolve the contradictory
   202/list envelopes and the media, size threshold, completeness, origins, credentials, redirects,
   expiry, and failure contract in [Results CSV Export Contract Discovery](RESULTS_CSV_EXPORT_CONTRACT.md).
   Acceptance for discovery: reviewed provider evidence plus sanitized synthetic fixtures for each
   selector, job state, revoked access, and 410. Implementation follows separately: explicit mode
   selection, bounded polling/streaming, atomic private destination publication, no partial-success
   output, and tests for timeouts, failure cleanup, unsafe origins/redirects, missing files, and
   auth redaction. A GET can enqueue an opted-in export: do not assume shared GET retries are
   idempotent or start jobs to discover behavior.
6. **T6: select optional capabilities (Low; N).** After compatibility/adoption and the CSV workflow,
   choose one operator workflow at a time from the addition inventory. Acceptance: documented
   operator need, bounded projection, least-privilege/read-only review, sanitized fixtures,
   redaction/retention policy, and service-boundary scope before adding a wrapper or backup domain.
   New POST/PUT/PATCH/DELETE routes and read-shaped export initiation are not automatically safe
   or approved workflows.

No cross-tool playbook impact for this change: it records an offline audit and future acceptance
criteria; it changes no commands, artifacts, runtime schema, safety gates, or workflow states.
T2/T4/T5 must reassess that impact when their concrete changes are proposed.

## Direct Operation Change Inventory

All 38 shared operations with direct changes are listed here. Parameters are optional unless
marked required; `?` means nullable. Removed parameter entries retain their bundled types for
review. Every query omission is I3 for generic `call` and P for server support; wrappers bypass
that validation. A format relaxation is C; added optional selectors are N. Changed referenced
components are listed by name and fully accounted for in the component inventory.

| Method/path and candidate ID | Direct delta (bundled to candidate) | Class / severity / task | Changed reference targets |
| --- | --- | --- | --- |
| `DELETE /v1/emm/edr_scan_schedules/{id}`; `v1_emm_edr_scan_schedules_destroy` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | none |
| `DELETE /v1/mssp/public/partner/{id}/sso_settings`; `v1_mssp_public_partner_sso_settings_destroy` | Signing policy described as provider-managed: create stores both flags true; update must omit them or preserve saved values (P for existing custom callers). | P/C, Medium; T2/T4 | `PublicPartnerCustomerSSOSettingsRead` |
| `DELETE /v1/unified_mitigations/{id}`; `v1_unified_mitigations_destroy` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | none |
| `GET /v1/assessment_templates`; `v1_assessment_templates_list` | Added: `query remote_provenance: string(uuid)`. `query vendor_product_id: string(uuid)?` becomes `query vendor_product_id: string(uuid)`. | N, Low; T6 | `PaginatedProjectTemplateSerializerReadCustomList`, `ProjectTemplateSerializerReadCustom` |
| `GET /v1/assessments`; `v1_assessments_list` | Omitted: `query asset_group_id: array[string(uuid)] form explode=false`, `query blueprint_id: string(uuid)`, `query execution_strategy: integer enum 0,1`, `query has_default_schedule: boolean`, `query id__in: array[string(uuid)] form explode=false`, `query report_instance_type: string`, `query tag_id: string`, `query tag_ids: array[string(uuid)] form explode=false`, `query use_scenario_alert_rules: boolean`, `query version: integer`, `query zones_ordering: array[string enum -attacker_zone,-target_zone,attacker_zone,target_zone] form explode=false`. Added: `query assigned_to_me: boolean`, `query default_asset_id: string`. | I/P/N, Medium; T2/T6 | `BusinessEntityTag`, `PaginatedProjectSerializerReadList`, `ProjectSerializerRead` |
| `GET /v1/assets`; `v1_assets_retrieve` | Omitted: `query activity_type: string enum DEVICE,DOMAIN,TESTPOINT`, `query asset_group: string(uuid)`, `query assetlicense: string(uuid)`, `query business_impact: integer`, `query deepsurface_id: string`, `query deepsurface_last_seen_in_host_analysis_at: string(date-time)`, `query deepsurface_scanned: boolean`, `query deepsurface_sync_state: string? enum IN_SYNC,NO_LONGER_SEEN`, `query deepsurface_sync_state_changed_at: string(date-time)`, `query deployment_state: integer`, `query hide_hosted_agents: string`, `query last_seen_discovery: string(date-time)`, `query ordering: string`, `query page: integer`, `query page_size: integer`, `query risk: string`, `query risk_score: number(float)`, `query running_scheduled_job_id: string(uuid)`, `query search: string`, `query show_pool_agents: string`, `query testpoint_id: string(uuid)`. ID changes from `v1_assets_list`; 200 loses JSON envelope and becomes no-body (P1). | I/P, High; T1/T2 | `ActiveDirectorySerializerRead`, `AssetSerializerRead`, `ComputerSecurityGroupSerializerRead`, `FamilyNameEnum`, `HealthCheckResult`, `NestedAssetGroup`, `NetworkInterfaceSerializerRead`, `PaginatedAssetSerializerReadList`, `TaggedItemTagRead` |
| `GET /v1/assets/csv`; `v1_assets_csv_retrieve` | Added: `query risk_exposure: number(float)`. | N, Low; T6 | none |
| `GET /v1/assets/{id}`; `v1_assets_retrieve_2` | ID changes from `v1_assets_retrieve` to `v1_assets_retrieve_2` (I1). | I, High; T1 | `AssetSerializerRead`, `AssetSerializerReadMinimal`, `NestedAssetGroup`, `TaggedItemTagRead` |
| `GET /v1/company_connectors`; `v1_company_connectors_list` | `query company_connector_manager_setup_id: string(uuid)?` becomes `query company_connector_manager_setup_id: string(uuid)`. | C, Low; T4 | `CompanyConnectorSerializerRead`, `PaginatedCompanyConnectorSerializerReadList` |
| `GET /v1/conversation_details`; `v1_conversation_details_retrieve` | Description orders setup/outcome by side, messages by stream index with sender first; scenario-log fallback has null outcome. Do not infer cross-host order from clocks. | C, Low; T4 | none |
| `GET /v1/emm/edr_scan_schedules`; `v1_emm_edr_scan_schedules_list` | Omitted: `query enabled: boolean`, `query schedule_type: string enum DAILY,ONE_SHOT,WEEKLY`. | I/P, Medium; T2 | `EdrScanSchedule`, `PaginatedEdrScanScheduleList` |
| `GET /v1/emm/edr_scan_schedules/{id}`; `v1_emm_edr_scan_schedules_retrieve` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | `EdrScanScheduleDetail` |
| `GET /v1/emm/edr_scan_schedules/{id}/runs`; `v1_emm_edr_scan_schedules_runs_retrieve` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | `EdrScanSchedule` |
| `GET /v1/emm/third_party/edr_activity`; `v1_emm_third_party_edr_activity_retrieve` | Description adds `latest_activity` for failures with no asset-level rows; no machine schema change. | C, Low; T4 | none |
| `GET /v1/mssp/public/partner/key`; `v1_mssp_public_partner_key_list` | Omitted: `query redeemed_by: string(uuid)`. | I/P, Medium; T2 | `PaginatedPublicPartnerKeyList`, `PublicPartnerKey` |
| `GET /v1/mssp/public/partner/{id}/sso_settings`; `v1_mssp_public_partner_sso_settings_retrieve` | Signing policy described as provider-managed: create stores both flags true; update must omit them or preserve saved values (P for existing custom callers). | P/C, Medium; T2/T4 | `PublicPartnerCustomerSSOSettingsRead` |
| `GET /v1/phase_results`; `v1_phase_results_list` | Omitted: `query company: string(uuid)`, `query company_id: string(uuid)`, `query created: string(date-time)`, `query created_after: string(date-time)`, `query id: string(uuid)`, `query modified: string(date-time)`, `query modified_after: string(date-time)`, `query outcome: integer`, `query phase: string(uuid)`, `query result_summary: string(uuid)`, `query user: string(uuid)`, `query user_id: string(uuid)?`. | I/P, Medium; T2 | `NestedMitigation`, `PaginatedPhaseResultSerializerReadList`, `PhaseResultSerializerRead` |
| `GET /v1/public/assessment/{id}/runs`; `v1_public_assessment_runs_retrieve` | Added: `query ordering: string`. `path id: string(uuid) required` becomes `path id: string required`. | N, Low; T6 | `PublicAssessmentRuns` |
| `GET /v1/public/assessment/{id}/runs/{run_id}/results`; `v1_public_assessment_runs_results_retrieve` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | `PublicScenarioSerializerRead` |
| `GET /v1/public/assessment/{id}/runs/{run_id}/results/{result_id}`; `v1_public_assessment_runs_results_retrieve_2` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | `PublicScenarioSerializerRead` |
| `GET /v1/results`; `v1_results_list` | Omitted: `query project_tags: array[string(uuid)] form explode=false`, `query tag_id: string(uuid)`. Added: `query alerted: boolean`, `query async_export: boolean`, `query export_observables: boolean`, `query page: integer`, `query page_size: integer`, `query pagination: string enum cursor`. `annotate_tag_set`: description changes. `cursor`: description changes. Omitted filters: I3/P3. Added export controls: N/P5. Paging/429 prose: P4. `cursor` and `annotate_tag_set` descriptions expand; annotations accept comma-separated or repeated values. New 202 is JSON `PaginatedAssessmentCSVExportAcceptedList`; 200 remains JSON assessment results. `output` remains an unconstrained optional string. | I/P/N, High; T2/T3/T5 | `AssessmentCSVExportAccepted`, `PaginatedAssessmentCSVExportAcceptedList`, `PaginatedResultSummarySerializerAssessmentResultsList`, `ResultSummarySerializerAssessmentResults` |
| `GET /v1/scenarios`; `v1_scenarios_list` | Omitted: `query hierarchy: string`, `query mitre_platforms: string`, `query modified_after: string(date-time)`, `query object_fingerprint: string`, `query parameters_description: string`, `query scenario_template_instance: string(uuid)`. | I/P, Medium; T2 | `ComparisonExpression`, `KeyEnum`, `Mitigation`, `PaginatedScenarioSerializerReadList`, `Phase`, `PhaseMitigation`, `ScenarioSerializerRead`, `ScenarioTag`, `ScenarioTemplateSerializerRead` |
| `GET /v1/tagged_items`; `v1_tagged_items_list` | Omitted: `query tag_id: string(uuid)`, `query tagset: string`. | I/P, Medium; T2 | `PaginatedTaggedItemReadList` |
| `GET /v1/test_scenarios`; `v1_test_scenarios_list` | Omitted: `query company_id: string(uuid)`, `query created: string(date-time)`, `query created_after: string(date-time)`, `query global_properties_applied: boolean`, `query id: string(uuid)`, `query modified: string(date-time)`, `query modified_after: string(date-time)`, `query order: integer`, `query project_id: string(uuid)`, `query runnable: boolean`, `query scenario: string(uuid)`, `query scenario_id: string(uuid)`, `query scenario_master_job_id: string(uuid)`. | I/P, Medium; T2 | `ComparisonExpression`, `KeyEnum`, `Mitigation`, `PaginatedScenarioMasterJobScenarioSerializerReadList`, `Phase`, `PhaseMitigation`, `ScenarioMasterJobScenarioSerializerRead`, `ScenarioSerializerRead`, `ScenarioTag`, `ScenarioTemplateSerializerRead` |
| `GET /v1/tests`; `v1_tests_list` | Omitted: `query project_template_test_id: string(uuid)`, `query run_in_hosted_agent_preferably: boolean`, `query use_hosted_agent: boolean`. | I/P, Medium; T2 | `PaginatedScenarioMasterJobSerializerReadList` |
| `GET /v1/unified_mitigations`; `v1_unified_mitigations_list` | Omitted: `query created__gte: string(date-time)`, `query created__lte: string(date-time)`, `query has_notes: boolean`, `query is_active: boolean`, `query modified__gte: string(date-time)`, `query modified__lte: string(date-time)`, `query parent_rule: string(uuid)`, `query project_id: string`, `query severity: string? enum critical,high,low,medium`, `query source_type: string? enum ava,custom,integration,repository`, `query stage: string? enum dev,prod,staging,test`, `query tag_id: string`, `query tag_ids: array[string(uuid)] form explode=false`, `query unifiedmitigationtype: integer`, `query unifiedmitigationtype_in: array[integer] form explode=false`, `query unifiedmitigationtype_not_in: array[integer] form explode=false`, `query user: string(uuid)`, `query user__isnull: boolean`. | I/P, Medium; T2 | `PaginatedUnifiedMitigationList`, `TaggedItemTagRead`, `UnifiedMitigation` |
| `GET /v1/unified_mitigations/{id}`; `v1_unified_mitigations_retrieve` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | `TaggedItemTagRead`, `UnifiedMitigation` |
| `GET /v1/unified_mitigations_with_relations`; `v1_unified_mitigations_with_relations_list` | Added: `query sync_status: string enum in_sync,not_in_siem,requires_attention`. | N, Low; T6 | `ExtendedUnifiedMitigation`, `PaginatedExtendedUnifiedMitigationList`, `SyncStatusEnum`, `TaggedItemTagRead` |
| `GET /v1/unified_mitigations_with_relations/overview`; `v1_unified_mitigations_with_relations_overview_retrieve` | Description adds `ready_to_publish`/`requires_attention` counts and ignores sync-status filtering for overview totals. | C, Low; T4 | `ExtendedUnifiedMitigation`, `SyncStatusEnum`, `TaggedItemTagRead` |
| `GET /v1/validation_results`; `v1_validation_results_retrieve` | Added: `query outcome: string enum all,failed,passed`. | N, Low; T6 | none |
| `GET /v1/validation_results/by_asset`; `v1_validation_results_by_asset_retrieve` | Added: `query outcome: string enum all,failed,passed`. | N, Low; T6 | none |
| `PATCH /v1/emm/edr_scan_schedules/{id}`; `v1_emm_edr_scan_schedules_partial_update` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | `EdrScanSchedule`, `PatchedEdrScanSchedule` |
| `PATCH /v1/mssp/public/partner/{id}/sso_settings`; `v1_mssp_public_partner_sso_settings_partial_update` | Signing policy described as provider-managed: create stores both flags true; update must omit them or preserve saved values (P for existing custom callers). | P/C, Medium; T2/T4 | `PatchedPublicPartnerCustomerSSOSettingsWrite`, `PublicPartnerCustomerSSOSettingsRead` |
| `PATCH /v1/unified_mitigations/{id}`; `v1_unified_mitigations_partial_update` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | `PatchedUnifiedMitigationUpdate`, `UnifiedMitigationUpdate` |
| `POST /v1/assessments/project_from_template`; `v1_assessments_project_from_template_create` | Blueprint disappears from description/example and referenced body schema; template/name stay. No new required inputs. | P, High; T2 | `ProjectProjectFromTemplateApidoc` |
| `POST /v1/mssp/public/customer/{id}/activate`; `v1_mssp_public_customer_activate_create` | Declared success 201 becomes 200; 400 disappears, 404 appears. All declare no body; generic transport accepts either 2xx, but external status expectations need confirmation. | P, Medium; T2 | none |
| `POST /v1/mssp/public/partner/{id}/sso_settings`; `v1_mssp_public_partner_sso_settings_create` | Signing policy described as provider-managed: create stores both flags true; update must omit them or preserve saved values (P for existing custom callers). Body no longer required; referenced schema no longer requires `company` (C relaxation). | P/C, Medium; T2/T4 | `PublicPartnerCustomerSSOSettingsRead`, `PublicPartnerCustomerSSOSettingsWrite` |
| `PUT /v1/emm/edr_scan_schedules/{id}`; `v1_emm_edr_scan_schedules_update` | `path id: string(uuid) required` becomes `path id: string required`. | C, Low; T4 | `EdrScanSchedule` |

## Omitted Operation Inventory

These are document omissions, not verified server removals. No replacement is assumed.

| Bundled binding | Evidence / affected surface | Class / severity / disposition |
| --- | --- | --- |
| `GET /v1/blueprints`; `v1_blueprints_list` | No blueprint operation in candidate; CLI/service lookup fails (I2), provider status unknown. | I/P, High; T1/T2 |
| `GET /v1/reporting/unified_mitigation_detection_performance_timeline`; `v1_reporting_unified_mitigation_detection_performance_timeline_retrieve` | New v3 route with the same suffix is present; no repository wrapper. Migration, version semantics, and deprecation status need confirmation for generic callers. | P, Medium; T2; optional v3 selection T6 |
| `GET /v1/reporting/unified_mitigation_precision_recall_timeline`; `v1_reporting_unified_mitigation_precision_recall_timeline_retrieve` | New v3 route with the same suffix is present; no repository wrapper. Migration, version semantics, and deprecation status need confirmation for generic callers. | P, Medium; T2; optional v3 selection T6 |

## Added Operation Inventory

All 107 additions are N (new documented capability), Low priority / T6 unless overridden below.
All use the unchanged Account Token or JWT alternatives. Body cells distinguish body-level
requiredness from property requiredness in the referenced schema; a body marked optional can
still have required fields when supplied. Responses show declared status/media/schema only.
No-body declarations and unconstrained objects are documentation limits, not evidence of empty
server responses. Pagination is explicit in query parameters or response schema names; its
completeness must be reviewed per workflow. Asset v2 collection retains P1; CSV routes retain P5.
This inventory does not authorize execution, downloads, writes, or new wrappers.

| Method/path and ID | Parameters (type / required) | Request body | Declared responses | Class / disposition override |
| --- | --- | --- | --- | --- |
| `DELETE /v1/mssp/master/remote_command_centers/{id}`; `v1_mssp_master_remote_command_centers_destroy` | `path id: string required` | none declared | `204`: body unspecified/none | N; T6 |
| `DELETE /v1/mssp/remote_management/enrollment_tokens/{id}`; `v1_mssp_remote_management_enrollment_tokens_destroy` | `path id: string(uuid) required` | none declared | `204`: body unspecified/none | N; T6 |
| `DELETE /v1/mssp/remote_management/grants/{id}`; `v1_mssp_remote_management_grants_destroy` | `path id: string(uuid) required` | none declared | `204`: body unspecified/none | N; T6 |
| `DELETE /v1/mssp/teams/{company_id}/entitlement_subscriptions/{id}`; `v1_mssp_teams_entitlement_subscriptions_destroy` | `path company_id: string(uuid) required`; `path id: string(uuid) required` | none declared | `204`: body unspecified/none | N; T6 |
| `DELETE /v1/mssp/teams/{company_id}/entitlement_subscriptions/{sub_id}/transactions/{id}`; `v1_mssp_teams_entitlement_subscriptions_transactions_destroy` | `path company_id: string required`; `path id: string(uuid) required`; `path sub_id: string required` | none declared | `204`: body unspecified/none | N; T6 |
| `GET /v1/agent_installers/download_config`; `v1_agent_installers_download_config_retrieve` | `query format: string enum json,yaml` | none declared | `200`: `application/json string`; `text/yaml string` | N; T6 |
| `GET /v1/assessment-csv-exports`; `v1_assessment_csv_exports_list` | `query ordering: string`; `query page: integer`; `query page_size: integer`; `query project_id: string(uuid)`; `query search: string` | none declared | `200`: `application/json PaginatedAssessmentCSVExportListList` | N/P, High; T5 |
| `GET /v1/assessment-csv-exports/{id}`; `v1_assessment_csv_exports_retrieve` | `path id: string pattern-constrained required` | none declared | `200`: `application/json AssessmentCSVExportStatus`; `410`: `application/json AssessmentCSVExportStatus` | N/P, High; T5 |
| `GET /v1/assets/assets_by_platform`; `v1_assets_assets_by_platform_retrieve` | none declared | none declared | `200`: `application/json object` | N; T6 |
| `GET /v1/assets/dashboard`; `v1_assets_dashboard_retrieve` | none declared | none declared | `200`: `application/json object` | N; T6 |
| `GET /v1/assets/deployment_states`; `v1_assets_deployment_states_retrieve` | none declared | none declared | `200`: `application/json array[array[any]]` | N; T6 |
| `GET /v1/assets/platforms`; `v1_assets_platforms_retrieve` | none declared | none declared | `200`: `application/json array[object]` | N; T6 |
| `GET /v1/company_configuration/{id}/app_banner`; `v1_company_configuration_app_banner_retrieve` | `path id: string required` | none declared | `200`: `application/json CompanyConfigurationSerializerRead`; `403`: body unspecified/none; `409`: body unspecified/none | N; T6 |
| `GET /v1/company_configuration/{id}/auth_banner`; `v1_company_configuration_auth_banner_retrieve` | `path id: string required` | none declared | `200`: `application/json CompanyConfigurationSerializerRead`; `403`: body unspecified/none | N; T6 |
| `GET /v1/company_configuration/{id}/welcome_message`; `v1_company_configuration_welcome_message_retrieve` | `path id: string required` | none declared | `200`: `application/json CompanyWelcomeMessage`; `403`: body unspecified/none | N; T6 |
| `GET /v1/deepsurface/deepsurface_instance/{id}/execution_mode`; `v1_deepsurface_deepsurface_instance_execution_mode_retrieve` | `path id: string required` | none declared | `200`: `application/json DeepSurfaceInstanceRead` | N; T6 |
| `GET /v1/emm/discovery/import_schedule`; `v1_emm_discovery_import_schedule_retrieve` | none declared | none declared | `200`: `application/json EmmDataSourceImportSchedule` | N; T6 |
| `GET /v1/emm/edr_hardening/assets/{host_id}/controls`; `v1_emm_edr_hardening_assets_controls_retrieve` | `path host_id: string pattern-constrained required`; `query page: integer`; `query page_size: integer`; `query scope_id: string(uuid)`; `query status: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/controls`; `v1_emm_edr_hardening_controls_retrieve` | `query group_by: string required`; `query ordering: string`; `query page: integer`; `query page_size: integer`; `query reason: string`; `query scope_id: string(uuid)`; `query search: string`; `query severity: string`; `query status: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/controls/{canonical_control_id}/assets`; `v1_emm_edr_hardening_controls_assets_retrieve` | `path canonical_control_id: string pattern-constrained required`; `query page: integer`; `query page_size: integer`; `query policy_group_id: string required`; `query scope_id: string(uuid)`; `query status: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/policies`; `v1_emm_edr_hardening_policies_retrieve` | `query ordering: string enum assets_total,last_update,name,pending_recommendations_count`; `query page: integer`; `query page_size: integer`; `query provider: string enum crowdstrike,msde,sentinelone required`; `query scope_id: string(uuid)` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/policies/{policy_id}/assets`; `v1_emm_edr_hardening_policies_assets_retrieve` | `query page: integer`; `query page_size: integer`; `path policy_id: string pattern-constrained required`; `query scope_id: string(uuid)` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/policies/{policy_id}/assets/{host_id}/vulnerabilities`; `v1_emm_edr_hardening_policies_assets_vulnerabilities_retrieve` | `path host_id: string pattern-constrained required`; `query page: integer`; `query page_size: integer`; `path policy_id: string pattern-constrained required`; `query scope_id: string(uuid)` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/policies/{policy_id}/raw`; `v1_emm_edr_hardening_policies_raw_retrieve` | `path policy_id: string pattern-constrained required`; `query scope_id: string(uuid)` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/policies/{policy_id}/recommendations`; `v1_emm_edr_hardening_policies_recommendations_retrieve` | `query page: integer`; `query page_size: integer`; `path policy_id: string pattern-constrained required`; `query scope_id: string(uuid)` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/policies/{policy_id}/vulnerabilities`; `v1_emm_edr_hardening_policies_vulnerabilities_retrieve` | `query page: integer`; `query page_size: integer`; `path policy_id: string pattern-constrained required`; `query scope_id: string(uuid)` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/policies/{policy_id}/vulnerabilities/{source_id}/assets`; `v1_emm_edr_hardening_policies_vulnerabilities_assets_retrieve` | `query page: integer`; `query page_size: integer`; `path policy_id: string pattern-constrained required`; `query scope_id: string(uuid)`; `path source_id: string pattern-constrained required` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/posture`; `v1_emm_edr_hardening_posture_retrieve` | `query days: integer`; `query scope_id: string(uuid)` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/emm/edr_hardening/vulns/{source_id}/assets`; `v1_emm_edr_hardening_vulns_assets_retrieve` | `query page: integer`; `query page_size: integer`; `query scope_id: string(uuid)`; `path source_id: string pattern-constrained required`; `query status: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/integrations_hub/integration_cards`; `v1_integrations_hub_integration_cards_retrieve` | `query ordering: string enum -name,-type,name,type`; `query page: integer`; `query page_size: integer`; `query type: string enum cti,detection,detection_discovery,discovery,integration_manager,secret_management,service` | none declared | `200`: `application/json IntegrationCard` | N; T6 |
| `GET /v1/mssp/master/remote_command_centers`; `v1_mssp_master_remote_command_centers_list` | `query page: integer`; `query page_size: integer` | none declared | `200`: `application/json PaginatedRemoteCommandCenterList` | N; T6 |
| `GET /v1/mssp/master/remote_command_centers/{id}`; `v1_mssp_master_remote_command_centers_retrieve` | `path id: string required` | none declared | `200`: `application/json RemoteCommandCenter` | N; T6 |
| `GET /v1/mssp/remote_management/enrollment_tokens`; `v1_mssp_remote_management_enrollment_tokens_list` | `query page: integer`; `query page_size: integer` | none declared | `200`: `application/json PaginatedRemoteManagementEnrollmentTokenList` | N; T6 |
| `GET /v1/mssp/remote_management/grants`; `v1_mssp_remote_management_grants_list` | `query page: integer`; `query page_size: integer` | none declared | `200`: `application/json PaginatedRemoteManagementGrantList` | N; T6 |
| `GET /v1/mssp/remote_management/identity`; `v1_mssp_remote_management_identity_retrieve` | none declared | none declared | `200`: `application/json RemoteManagementIdentity` | N; T6 |
| `GET /v1/mssp/teams/{company_id}/entitlement_subscriptions`; `v1_mssp_teams_entitlement_subscriptions_list` | `path company_id: string(uuid) required`; `query page: integer`; `query page_size: integer` | none declared | `200`: `application/json PaginatedCompanyEntitlementSubscriptionReadList` | N; T6 |
| `GET /v1/mssp/teams/{company_id}/entitlement_subscriptions/{id}`; `v1_mssp_teams_entitlement_subscriptions_retrieve` | `path company_id: string(uuid) required`; `path id: string(uuid) required` | none declared | `200`: `application/json CompanyEntitlementSubscriptionRead` | N; T6 |
| `GET /v1/mssp/teams/{company_id}/entitlement_subscriptions/{sub_id}/transactions`; `v1_mssp_teams_entitlement_subscriptions_transactions_list` | `path company_id: string required`; `query page: integer`; `query page_size: integer`; `path sub_id: string required` | none declared | `200`: `application/json PaginatedCompanySubscriptionTransactionReadList` | N; T6 |
| `GET /v1/mssp/teams/{company_id}/entitlement_subscriptions/{sub_id}/transactions/{id}`; `v1_mssp_teams_entitlement_subscriptions_transactions_retrieve` | `path company_id: string required`; `path id: string(uuid) required`; `path sub_id: string required` | none declared | `200`: `application/json CompanySubscriptionTransactionRead` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/asset_scenarios`; `v1_mssp_partner_insights_enterprise_tests_asset_scenarios_retrieve` | `query asset_id: string(uuid) required`; `query company_id: string(uuid) required`; `query days: integer enum 1,14,30,7`; `query end: string(date)`; `query expected_generation: integer`; `query ordering: string`; `query page: integer`; `query page_size: integer`; `query search: string`; `query start: string(date)`; `query template_id: string(uuid)` | none declared | `200`: `application/json PagedAssetScenarioRow` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/assets`; `v1_mssp_partner_insights_enterprise_tests_assets_retrieve` | `query company_id: string(uuid) required`; `query days: integer enum 1,14,30,7`; `query end: string(date)`; `query expected_generation: integer`; `query ordering: string`; `query page: integer`; `query page_size: integer`; `query scenario_id: string(uuid)`; `query search: string`; `query start: string(date)`; `query template_id: string(uuid)` | none declared | `200`: `application/json PagedAssetRow` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/customer_summary`; `v1_mssp_partner_insights_enterprise_tests_customer_summary_retrieve` | `query company_id: string(uuid) required`; `query days: integer enum 1,14,30,7`; `query end: string(date)`; `query expected_generation: integer`; `query scenario_id: string(uuid)`; `query start: string(date)`; `query template_id: string(uuid)` | none declared | `200`: `application/json CustomerSummary` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/customers`; `v1_mssp_partner_insights_enterprise_tests_customers_retrieve` | `query days: integer enum 1,14,30,7`; `query end: string(date)`; `query expected_generation: integer`; `query ordering: string`; `query page: integer`; `query page_size: integer`; `query partner_row_id: string(uuid)`; `query scenario_id: string(uuid)`; `query search: string`; `query start: string(date)`; `query template_id: string(uuid)` | none declared | `200`: `application/json PagedCustomerRow` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/histograms`; `v1_mssp_partner_insights_enterprise_tests_histograms_retrieve` | `query days: integer enum 1,14,30,7`; `query end: string(date)`; `query expected_generation: integer`; `query partner_row_id: string(uuid)`; `query scenario_id: string(uuid)`; `query start: string(date)`; `query template_id: string(uuid)` | none declared | `200`: `application/json Histograms` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/overview`; `v1_mssp_partner_insights_enterprise_tests_overview_retrieve` | `query days: integer enum 1,14,30,7`; `query end: string(date)`; `query expected_generation: integer`; `query start: string(date)`; `query template_id: string(uuid)` | none declared | `200`: `application/json Overview` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/partners`; `v1_mssp_partner_insights_enterprise_tests_partners_retrieve` | `query days: integer enum 1,14,30,7`; `query end: string(date)`; `query expected_generation: integer`; `query ordering: string`; `query page: integer`; `query page_size: integer`; `query search: string`; `query start: string(date)`; `query template_id: string(uuid)` | none declared | `200`: `application/json PagedPartnerRow` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/scenarios`; `v1_mssp_partner_insights_enterprise_tests_scenarios_retrieve` | `query company_id: string(uuid)`; `query days: integer enum 1,14,30,7`; `query end: string(date)`; `query expected_generation: integer`; `query ordering: string`; `query page: integer`; `query page_size: integer`; `query partner_row_id: string(uuid)`; `query search: string`; `query start: string(date)`; `query template_id: string(uuid)` | none declared | `200`: `application/json PagedScenarioRow` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/status`; `v1_mssp_partner_insights_enterprise_tests_status_retrieve` | none declared | none declared | `200`: `application/json Status` | N; T6 |
| `GET /v1/mssp_partner/insights/enterprise_tests/templates`; `v1_mssp_partner_insights_enterprise_tests_templates_retrieve` | `query company_id: string(uuid)`; `query days: integer enum 1,14,30,7`; `query end: string(date)`; `query expected_generation: integer`; `query ordering: string`; `query page: integer`; `query page_size: integer`; `query partner_row_id: string(uuid)`; `query search: string`; `query start: string(date)` | none declared | `200`: `application/json PagedTemplateRow` | N; T6 |
| `GET /v1/public/note`; `v1_public_note_list` | `query content_type: string enum project,resultsummary`; `query object_id: string(uuid)`; `query page: integer`; `query page_size: integer` | none declared | `200`: `application/json PaginatedPublicNoteList` | N; T6 |
| `GET /v1/public/tag_set`; `v1_public_tag_set_list` | `query page: integer`; `query page_size: integer` | none declared | `200`: `application/json PaginatedPublicTagSetList` | N; T6 |
| `GET /v1/results/av2_detections_detail_alerts`; `v1_results_av2_detections_detail_alerts_retrieve` | `query filters: string`; `query ordering: string`; `query output: string`; `query page_size: integer`; `query project_run_id: string(uuid) required`; `query scenario_job_id: integer required`; `query search: string`; `query visible_columns: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/results/av2_detections_detail_events`; `v1_results_av2_detections_detail_events_retrieve` | `query filters: string`; `query ordering: string`; `query output: string`; `query page_size: integer`; `query project_run_id: string(uuid) required`; `query scenario_job_id: integer required`; `query search: string`; `query visible_columns: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/results/av2_detections_group_children`; `v1_results_av2_detections_group_children_retrieve` | `query filters: string`; `query group_by: string required`; `query group_key: string required`; `query ordering: string`; `query page_size: integer`; `query project_run_id: string(uuid) required`; `query search: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/results/av2_detections_groups`; `v1_results_av2_detections_groups_retrieve` | `query filters: string`; `query group_by: string required`; `query ordering: string`; `query output: string`; `query page_size: integer`; `query project_run_id: string(uuid) required`; `query search: string`; `query visible_columns: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/results/av2_detections_run_history_counts`; `v1_results_av2_detections_run_history_counts_retrieve` | `query run_ids: string required` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/results/av2_detections_summary_cards`; `v1_results_av2_detections_summary_cards_retrieve` | `query run_id: string(uuid) required` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/results/av2_detections_uncorrelated_alerts`; `v1_results_av2_detections_uncorrelated_alerts_retrieve` | `query filters: string`; `query ordering: string`; `query output: string`; `query page_size: integer`; `query project_run_id: string(uuid) required`; `query search: string`; `query visible_columns: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v1/results/av2_detections_uncorrelated_events`; `v1_results_av2_detections_uncorrelated_events_retrieve` | `query filters: string`; `query ordering: string`; `query output: string`; `query page_size: integer`; `query project_run_id: string(uuid) required`; `query search: string`; `query visible_columns: string` | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v2/assets`; `v2_assets_retrieve` | `query deployment_state_id: integer`; `query hostname: string(hostname)`; `query ipv4_address: string(ipv4)`; `query ipv6_address: string(ipv6)` | none declared | `200`: body unspecified/none | N/P, High; T2 then T6 |
| `GET /v2/assets/active_assets_by_agent_installer`; `v2_assets_active_assets_by_agent_installer_retrieve` | none declared | none declared | `200`: `application/json array[string]` | N; T6 |
| `GET /v2/assets/assets_by_platform`; `v2_assets_assets_by_platform_retrieve` | none declared | none declared | `200`: `application/json object` | N; T6 |
| `GET /v2/assets/csv`; `v2_assets_csv_retrieve` | `query activity_type: string enum DEVICE,DOMAIN,TESTPOINT`; `query asset_group: string(uuid)`; `query assetlicense: string(uuid)`; `query business_impact: integer`; `query created_after: string(date-time)`; `query created_before: string(date-time)`; `query deepsurface_id: string`; `query deepsurface_last_seen_in_host_analysis_at: string(date-time)`; `query deepsurface_scanned: boolean`; `query deepsurface_sync_state: string? enum IN_SYNC,NO_LONGER_SEEN`; `query deepsurface_sync_state_changed_at: string(date-time)`; `query deployment_state: integer`; `query deployment_state_id: integer`; `query fields: string`; `query hide_hosted_agents: string`; `query hostname: string(hostname)`; `query inline: boolean`; `query ipv4_address: string(ipv4)`; `query ipv6_address: string(ipv6)`; `query is_active: boolean`; `query last_seen_discovery: string(date-time)`; `query modified_after: string(date-time)`; `query modified_before: string(date-time)`; `query ordering: string`; `query risk: string`; `query risk_exposure: number(float)`; `query risk_score: number(float)`; `query running_scheduled_job_id: string(uuid)`; `query search: string`; `query show_pool_agents: string`; `query status: string`; `query subnet: string`; `query tag: string(uuid)`; `query testpoint_id: string(uuid)` | none declared | `200`: `text/csv string`; `text/plain string` | N; T6 |
| `GET /v2/assets/dashboard`; `v2_assets_dashboard_retrieve` | none declared | none declared | `200`: `application/json object` | N; T6 |
| `GET /v2/assets/deployment_states`; `v2_assets_deployment_states_retrieve` | none declared | none declared | `200`: `application/json array[array[any]]` | N; T6 |
| `GET /v2/assets/platforms`; `v2_assets_platforms_retrieve` | none declared | none declared | `200`: `application/json array[object]` | N; T6 |
| `GET /v2/assets/source_types`; `v2_assets_source_types_retrieve` | none declared | none declared | `200`: `application/json array[object]` | N; T6 |
| `GET /v2/assets/{id}`; `v2_assets_retrieve_2` | `path id: string(uuid) required` | none declared | `200`: `application/json AssetSerializerReadResponseDoc`; `404`: `application/json object` | N; T6 |
| `GET /v3/reporting/unified_mitigation_detection_performance_timeline`; `v3_reporting_unified_mitigation_detection_performance_timeline_retrieve` | none declared | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v3/reporting/unified_mitigation_precision_recall_timeline`; `v3_reporting_unified_mitigation_precision_recall_timeline_retrieve` | none declared | none declared | `200`: body unspecified/none | N; T6 |
| `GET /v3/scenario_tags`; `v3_scenario_tags_list` | `query page: integer`; `query page_size: integer` | none declared | `200`: `application/json PaginatedScenarioTagSerializerReadList` | N; T6 |
| `GET /v3/scenario_tags/{id}`; `v3_scenario_tags_retrieve` | `path id: string(uuid) required` | none declared | `200`: `application/json ScenarioTagSerializerRead` | N; T6 |
| `GET /v3/scenarios`; `v3_scenarios_list` | `query page: integer`; `query page_size: integer` | none declared | `200`: `application/json PaginatedScenarioSerializerReadList` | N; T6 |
| `GET /v3/scenarios/{id}`; `v3_scenarios_retrieve` | `path id: string required` | none declared | `200`: `application/json ScenarioSerializerRead` | N; T6 |
| `GET /v3/tags`; `v3_tags_list` | `query page: integer`; `query page_size: integer` | none declared | `200`: `application/json PaginatedTagSerializerReadList` | N; T6 |
| `GET /v3/tags/{id}`; `v3_tags_retrieve` | `path id: string(uuid) required` | none declared | `200`: `application/json TagSerializerRead` | N; T6 |
| `PATCH /v1/company_configuration/{id}/app_banner`; `v1_company_configuration_app_banner_partial_update` | `path id: string required` | optional `application/json PatchedCompanyAppBanner`; `application/x-www-form-urlencoded PatchedCompanyAppBanner`; `multipart/form-data PatchedCompanyAppBanner` | `200`: `application/json CompanyConfigurationSerializerRead`; `403`: body unspecified/none; `409`: body unspecified/none | N; T6 |
| `PATCH /v1/company_configuration/{id}/auth_banner`; `v1_company_configuration_auth_banner_partial_update` | `path id: string required` | optional `application/json PatchedCompanyAuthBanner`; `application/x-www-form-urlencoded PatchedCompanyAuthBanner`; `multipart/form-data PatchedCompanyAuthBanner` | `200`: `application/json CompanyConfigurationSerializerRead`; `403`: body unspecified/none | N; T6 |
| `PATCH /v1/company_configuration/{id}/welcome_message`; `v1_company_configuration_welcome_message_partial_update` | `path id: string required` | optional `application/json PatchedCompanyWelcomeMessage`; `application/x-www-form-urlencoded PatchedCompanyWelcomeMessage`; `multipart/form-data PatchedCompanyWelcomeMessage` | `200`: `application/json CompanyWelcomeMessage`; `403`: body unspecified/none | N; T6 |
| `PATCH /v1/emm/discovery/import_schedule`; `v1_emm_discovery_import_schedule_partial_update` | none declared | optional `application/json PatchedEmmDataSourceImportSchedule`; `application/x-www-form-urlencoded PatchedEmmDataSourceImportSchedule`; `multipart/form-data PatchedEmmDataSourceImportSchedule` | `200`: `application/json EmmDataSourceImportSchedule` | N; T6 |
| `PATCH /v1/mssp/hosted_agents/{id}`; `v1_mssp_hosted_agents_partial_update` | `path id: string required` | optional `application/json PatchedHostedAgentMonitorRequest`; `application/x-www-form-urlencoded PatchedHostedAgentMonitorRequest`; `multipart/form-data PatchedHostedAgentMonitorRequest` | `200`: `application/json HostedAgentMonitorResponse` | N; T6 |
| `PATCH /v1/mssp/hosted_connector_managers/{id}`; `v1_mssp_hosted_connector_managers_partial_update` | `path id: string(uuid) required` | optional `application/json PatchedHostedConnectorManagerMonitor`; `application/x-www-form-urlencoded PatchedHostedConnectorManagerMonitor`; `multipart/form-data PatchedHostedConnectorManagerMonitor` | `200`: `application/json HostedConnectorManagerMonitor` | N; T6 |
| `PATCH /v1/mssp/teams/{company_id}/entitlement_subscriptions/{id}`; `v1_mssp_teams_entitlement_subscriptions_partial_update` | `path company_id: string(uuid) required`; `path id: string(uuid) required` | optional `application/json PatchedCompanyEntitlementSubscriptionUpdate`; `application/x-www-form-urlencoded PatchedCompanyEntitlementSubscriptionUpdate`; `multipart/form-data PatchedCompanyEntitlementSubscriptionUpdate` | `200`: `application/json CompanyEntitlementSubscriptionUpdate` | N; T6 |
| `PATCH /v1/mssp/teams/{company_id}/entitlement_subscriptions/{sub_id}/transactions/{id}`; `v1_mssp_teams_entitlement_subscriptions_transactions_partial_update` | `path company_id: string required`; `path id: string(uuid) required`; `path sub_id: string required` | optional `application/json PatchedWatchtowerEntitlementCorrection`; `application/x-www-form-urlencoded PatchedWatchtowerEntitlementCorrection`; `multipart/form-data PatchedWatchtowerEntitlementCorrection` | `200`: `application/json CompanySubscriptionTransactionRead` | N; T6 |
| `POST /v1/deepsurface/deepsurface_instance/{id}/execution_mode`; `v1_deepsurface_deepsurface_instance_execution_mode_create` | `path id: string required` | required `application/json DeepSurfaceInstanceRead`; `application/x-www-form-urlencoded DeepSurfaceInstanceRead`; `multipart/form-data DeepSurfaceInstanceRead`; required properties: `company: Company`, `created: string(date-time) readOnly`, `modified: string(date-time) readOnly` | `200`: `application/json DeepSurfaceInstanceRead` | N; T6 |
| `POST /v1/emm/ticketing/webhook/ticket_update`; `v1_emm_ticketing_webhook_ticket_update_create` | none declared | required `application/json WebhookTicketUpdate`; `application/x-www-form-urlencoded WebhookTicketUpdate`; `multipart/form-data WebhookTicketUpdate`; required properties: `ticket_id: string` | `200`: `application/json WebhookTicketSnapshot`; `400`: body unspecified/none; `404`: body unspecified/none; `409`: body unspecified/none | N; T6 |
| `POST /v1/mssp/command_center/setup`; `v1_mssp_command_center_setup_create` | none declared | required `multipart/form-data CommandCenterSetup`; `application/x-www-form-urlencoded CommandCenterSetup`; required properties: `admin_email: string(email)`, `admin_password: string` | `200`: body unspecified/none | N; T6 |
| `POST /v1/mssp/master/remote_command_centers`; `v1_mssp_master_remote_command_centers_create` | none declared | required `application/json RemoteCommandCenterRegister`; `application/x-www-form-urlencoded RemoteCommandCenterRegister`; `multipart/form-data RemoteCommandCenterRegister`; required properties: `base_url: string(uri)`, `enrollment_token: string` | `201`: `application/json RemoteCommandCenter` | N; T6 |
| `POST /v1/mssp/master/remote_command_centers/{id}/reenroll`; `v1_mssp_master_remote_command_centers_reenroll_create` | `path id: string required` | required `application/json RemoteCommandCenterReenroll`; `application/x-www-form-urlencoded RemoteCommandCenterReenroll`; `multipart/form-data RemoteCommandCenterReenroll`; required properties: `enrollment_token: string` | `200`: `application/json RemoteCommandCenter` | N; T6 |
| `POST /v1/mssp/public/customer/{id}/deactivate`; `v1_mssp_public_customer_deactivate_create` | `path id: string required` | none declared | `200`: body unspecified/none; `404`: body unspecified/none | N; T6 |
| `POST /v1/mssp/public/ready/run_on_demand`; `v1_mssp_public_ready_run_on_demand_create` | none declared | required `application/json PublicReadyRunAllCustomers`; `application/x-www-form-urlencoded PublicReadyRunAllCustomers`; `multipart/form-data PublicReadyRunAllCustomers`; required properties: `customers: array`, `project_templates: array` | `200`: `application/json PublicReadyRunOnDemandResponse`; `400`: `application/json object`; `403`: body unspecified/none | N; T6 |
| `POST /v1/mssp/public/ready/schedule_for_customers`; `v1_mssp_public_ready_schedule_for_customers_create` | none declared | required `application/json PublicReadyScheduleProjectTemplateForCustomers`; `application/x-www-form-urlencoded PublicReadyScheduleProjectTemplateForCustomers`; `multipart/form-data PublicReadyScheduleProjectTemplateForCustomers`; required properties: `customers: array`, `project_templates: array` | `200`: body unspecified/none; `403`: body unspecified/none | N; T6 |
| `POST /v1/mssp/remote_management/enroll`; `v1_mssp_remote_management_enroll_create` | none declared | required `application/json RemoteManagementEnrollRequest`; `application/x-www-form-urlencoded RemoteManagementEnrollRequest`; `multipart/form-data RemoteManagementEnrollRequest`; required properties: `master_base_url: string(uri)`, `master_company_id: string(uuid)` | `200`: `application/json RemoteManagementEnrollResponse` | N; T6 |
| `POST /v1/mssp/remote_management/enrollment_tokens`; `v1_mssp_remote_management_enrollment_tokens_create` | none declared | optional `application/json RemoteManagementEnrollmentTokenMint`; `application/x-www-form-urlencoded RemoteManagementEnrollmentTokenMint`; `multipart/form-data RemoteManagementEnrollmentTokenMint`; required properties: `created: string(date-time) readOnly`, `created_by: string(email)? readOnly`, `expires_at: string(date-time) readOnly`, `id: string(uuid) readOnly`, `token: string readOnly` | `201`: `application/json RemoteManagementEnrollmentTokenMint` | N; T6 |
| `POST /v1/mssp/remote_management/relinquish`; `v1_mssp_remote_management_relinquish_create` | none declared | none declared | `204`: body unspecified/none | N; T6 |
| `POST /v1/mssp/teams/{company_id}/entitlement_subscriptions`; `v1_mssp_teams_entitlement_subscriptions_create` | `path company_id: string(uuid) required` | optional `application/json CompanyEntitlementSubscriptionCreate`; `application/x-www-form-urlencoded CompanyEntitlementSubscriptionCreate`; `multipart/form-data CompanyEntitlementSubscriptionCreate` | `201`: `application/json CompanyEntitlementSubscriptionCreate` | N; T6 |
| `POST /v1/mssp/teams/{company_id}/entitlement_subscriptions/{sub_id}/transactions`; `v1_mssp_teams_entitlement_subscriptions_transactions_create` | `path company_id: string required`; `path sub_id: string required` | required `application/json CompanySubscriptionTransactionCreate`; `application/x-www-form-urlencoded CompanySubscriptionTransactionCreate`; `multipart/form-data CompanySubscriptionTransactionCreate`; required properties: `amount: integer`, `transaction_type_id: integer` | `201`: `application/json CompanySubscriptionTransactionCreate` | N; T6 |
| `POST /v1/mssp_partner/insights/enterprise_tests/refresh`; `v1_mssp_partner_insights_enterprise_tests_refresh_create` | none declared | none declared | `202`: `application/json Refresh` | N; T6 |
| `POST /v1/public/assessment/search`; `v1_public_assessment_search_create` | none declared | optional `application/json PublicAssessmentSearchRequest`; `application/x-www-form-urlencoded PublicAssessmentSearchRequest`; `multipart/form-data PublicAssessmentSearchRequest` | `200`: `application/json PublicAssessmentSearchResponse`; `400`: body unspecified/none | N; T6 |
| `POST /v1/public/note`; `v1_public_note_create` | none declared | required `application/json PublicNoteCreate`; `application/x-www-form-urlencoded PublicNoteCreate`; `multipart/form-data PublicNoteCreate`; required properties: `content_type: PublicNoteContentTypeEnum`, `object_id: string(uuid)`, `value: string` | `201`: `application/json PublicNote`; `400`: body unspecified/none | N; T6 |
| `POST /v1/public/tag`; `v1_public_tag_create` | none declared | required `application/json PublicTagCreate`; `application/x-www-form-urlencoded PublicTagCreate`; `multipart/form-data PublicTagCreate`; required properties: `display_name: string`, `tag_set: string(uuid)` | `201`: `application/json PublicTag`; `400`: body unspecified/none; `409`: `application/json PublicTagConflict` | N; T6 |
| `POST /v1/public/tag_set`; `v1_public_tag_set_create` | none declared | required `application/json PublicTagSetCreate`; `application/x-www-form-urlencoded PublicTagSetCreate`; `multipart/form-data PublicTagSetCreate`; required properties: `name: string` | `201`: `application/json PublicTagSet`; `400`: body unspecified/none | N; T6 |
| `POST /v1/unified_mitigations_with_relations/bulk_deploy`; `v1_unified_mitigations_with_relations_bulk_deploy_create` | none declared | required `multipart/form-data ExtendedUnifiedMitigation`; `application/json ExtendedUnifiedMitigation`; required properties: `created: string(date-time) readOnly`, `detection_results: string readOnly`, `last_activity: string readOnly`, `modified: string(date-time) readOnly`, `name: string`, `notes: array readOnly`, `notes_count: string readOnly`, `parent_rule_id: string readOnly`, `parent_rule_name: string? readOnly`, `projects: string readOnly`, `sync_status: any readOnly`, `tags: array readOnly`, `unified_mitigation_type_id: string readOnly`, `user: string(email)? readOnly`, `user_id: string readOnly`, `vendor_alert_rule: string readOnly` | `200`: `application/json ExtendedUnifiedMitigation` | N; T6 |
| `POST /v1/unified_mitigations_with_relations/{id}/deploy`; `v1_unified_mitigations_with_relations_deploy_create` | `path id: string(uuid) required` | optional `application/json object`; required properties: `company_connector_id: string(uuid)` | `202`: `application/json object`; `400`: `application/json object`; `403`: `application/json object`; `404`: `application/json object` | N; T6 |
| `PUT /v1/emm/discovery/import_schedule`; `v1_emm_discovery_import_schedule_update` | none declared | required `application/json EmmDataSourceImportSchedule`; `application/x-www-form-urlencoded EmmDataSourceImportSchedule`; `multipart/form-data EmmDataSourceImportSchedule`; required properties: `days_of_week: array`, `last_fired_at: string(date-time)? readOnly`, `modified: string(date-time) readOnly`, `next_run_at: string readOnly`, `time_of_day: string(time)` | `200`: `application/json EmmDataSourceImportSchedule` | N; T6 |
| `PUT /v1/mssp/teams/{id}/set_business_units`; `v1_mssp_teams_set_business_units_update` | `path id: string required` | required `application/json SetBusinessUnitsRequest`; `application/x-www-form-urlencoded SetBusinessUnitsRequest`; `multipart/form-data SetBusinessUnitsRequest`; required properties: `business_units: array` | `200`: `application/json object` | N; T6 |
| `PUT /v1/mssp/teams/{id}/set_salesforce_id`; `v1_mssp_teams_set_salesforce_id_update` | `path id: string required` | required `application/json SetSalesforceIdRequest`; `application/x-www-form-urlencoded SetSalesforceIdRequest`; `multipart/form-data SetSalesforceIdRequest`; required properties: `salesforce_id: string` | `200`: `application/json object` | N; T6 |


## Referenced Schema Change Inventory

The 43 operations below have unchanged operation objects but changed transitive references.
The other 30 affected closures are attached to their direct-change rows above. Thus endpoint
equality alone cannot certify compatibility. Row dispositions inherit component classifications:
C/T4 by default; any `ScenarioSerializerRead` dependency is P2/High/T2 before adoption.

| Unchanged method/path and ID | Changed transitive schema targets | Classification / disposition |
| --- | --- | --- |
| `GET /v1/assessment_templates/{id}`; `v1_assessment_templates_retrieve` | `ProjectTemplateSerializerReadCustom` | C; T4 |
| `GET /v1/assessments/{id}`; `v1_assessments_retrieve` | `BusinessEntityTag`, `ProjectSerializerRead` | C; T4 |
| `GET /v1/asset_groups`; `v1_asset_groups_list` | `AssetGroupSerializerRead`, `PaginatedAssetGroupSerializerReadList` | C; T4 |
| `GET /v1/asset_groups/{id}`; `v1_asset_groups_retrieve` | `AssetGroupSerializerRead` | C; T4 |
| `GET /v1/mssp/public/customer/{id}/results`; `v1_mssp_public_customer_results_retrieve` | `PublicFlexAsset`, `PublicFlexRunSerializerRead` | C; T4 |
| `GET /v1/mssp/public/partner/credits_history`; `v1_mssp_public_partner_credits_history_list` | `PaginatedPublicPartnerFlexEntitlementList`, `PublicPartnerFlexEntitlement` | C; T4 |
| `GET /v1/mssp/public/partner/{id}/customer_credits_history`; `v1_mssp_public_partner_customer_credits_history_list` | `PaginatedPublicPartnerFlexEntitlementList`, `PublicPartnerFlexEntitlement` | C; T4 |
| `GET /v1/mssp/public/ready/{id}/detections`; `v1_mssp_public_ready_detections_list` | `PaginatedPublicReadyCompanyConnectorSerializerReadList` | C; T4 |
| `GET /v1/mssp/public/ready/{id}/ready_runs`; `v1_mssp_public_ready_ready_runs_list` | `PaginatedPublicReadyRunsList`, `PublicReadyRuns` | C; T4 |
| `GET /v1/mssp/public/ready/{id}/reports`; `v1_mssp_public_ready_reports_list` | `ModalityEnum`, `PaginatedPublicReadyReportInstanceList`, `PublicReadyReportInstance` | C; T4 |
| `GET /v1/mssp/public/ready/{id}/test_points`; `v1_mssp_public_ready_test_points_list` | `PaginatedPublicReadyTestPointList`, `PublicReadyTestPoint` | C; T4 |
| `GET /v1/mssp/public/ready/{id}/weakness`; `v1_mssp_public_ready_weakness_list` | `PaginatedPublicReadyWeaknessModelList` | C; T4 |
| `GET /v1/phase_logs`; `v1_phase_logs_list` | `PaginatedPhaseLogSerializerReadList`, `PhaseLogSerializerRead` | C; T4 |
| `GET /v1/project_template_tests`; `v1_project_template_tests_list` | `PaginatedProjectTemplateTestList`, `ProjectTemplateTest` | C; T4 |
| `GET /v1/public/assessment`; `v1_public_assessment_list` | `BlankEnum`, `GeneratedByEnum`, `NullEnum`, `PaginatedPublicAssessmentList`, `PublicAssessment` | C; T4 |
| `GET /v1/public/assessment/{id}`; `v1_public_assessment_retrieve` | `BlankEnum`, `GeneratedByEnum`, `NullEnum`, `PublicAssessment` | C; T4 |
| `GET /v1/public/scenario`; `v1_public_scenario_list` | `PaginatedPublicScenarioSerializerReadList`, `PublicScenarioSerializerRead` | C; T4 |
| `GET /v1/scenario_tags`; `v1_scenario_tags_list` | `PaginatedScenarioTagList`, `ScenarioTag` | C; T4 |
| `GET /v1/scenario_tags/{id}`; `v1_scenario_tags_retrieve` | `ScenarioTag` | C; T4 |
| `GET /v1/scenarios/{id}`; `v1_scenarios_retrieve` | `ComparisonExpression`, `KeyEnum`, `Mitigation`, `Phase`, `PhaseMitigation`, `ScenarioSerializerRead`, `ScenarioTag`, `ScenarioTemplateSerializerRead` | P, High; T2/T4 |
| `GET /v1/source_types`; `v1_source_types_list` | `PaginatedSourceTypeSerializerReadList` | C; T4 |
| `GET /v1/tags`; `v1_tags_list` | `PaginatedTagSerializerReadList`, `TagSerializerRead` | C; T4 |
| `GET /v1/tags/{id}`; `v1_tags_retrieve` | `TagSerializerRead` | C; T4 |
| `GET /v1/unified_mitigation_projects`; `v1_unified_mitigation_projects_list` | `PaginatedUnifiedMitigationProjectList`, `UnifiedMitigationProject` | C; T4 |
| `GET /v1/unified_mitigation_projects/{id}`; `v1_unified_mitigation_projects_retrieve` | `UnifiedMitigationProject` | C; T4 |
| `GET /v1/unified_mitigations_with_relations/integration_options`; `v1_unified_mitigations_with_relations_integration_options_retrieve` | `ExtendedUnifiedMitigation`, `SyncStatusEnum`, `TaggedItemTagRead` | C; T4 |
| `GET /v1/unified_mitigations_with_relations/{id}`; `v1_unified_mitigations_with_relations_retrieve` | `ExtendedUnifiedMitigation`, `SyncStatusEnum`, `TaggedItemTagRead` | C; T4 |
| `GET /v1/unified_mitigations_with_relations/{id}/activities`; `v1_unified_mitigations_with_relations_activities_retrieve` | `ExtendedUnifiedMitigation`, `SyncStatusEnum`, `TaggedItemTagRead` | C; T4 |
| `GET /v1/unified_mitigations_with_relations/{id}/detection_results`; `v1_unified_mitigations_with_relations_detection_results_retrieve` | `ExtendedUnifiedMitigation`, `SyncStatusEnum`, `TaggedItemTagRead` | C; T4 |
| `GET /v1/unified_mitigations_with_relations/{id}/projects`; `v1_unified_mitigations_with_relations_projects_retrieve` | `ExtendedUnifiedMitigation`, `SyncStatusEnum`, `TaggedItemTagRead` | C; T4 |
| `GET /v2/mssp/public/customer/{id}/upload_result`; `v2_mssp_public_customer_upload_result_retrieve` | `PublicFlexAsset`, `PublicFlexRunSerializerRead` | C; T4 |
| `GET /v2/mssp/public/partner/{id}/reports`; `v2_mssp_public_partner_reports_list` | `PaginatedPublicReportInstanceList`, `PublicReportInstance` | C; T4 |
| `GET /v2/mssp/public/partner/{id}/reports/{report_id}`; `v2_mssp_public_partner_reports_retrieve` | `PublicReportInstanceDetailJson` | C; T4 |
| `GET /v3/mssp/public/partner/{id}/packages`; `v3_mssp_public_partner_packages_list` | `PaginatedPublicFlexPackageSerializerV3List`, `PublicFlexPackageSerializerV3` | C; T4 |
| `GET /v3/mssp/public/partner/{id}/packages/{pkg_id}`; `v3_mssp_public_partner_packages_retrieve` | `PublicFlexPackageSerializerV3` | C; T4 |
| `PATCH /v1/test_scenarios/{id}`; `v1_test_scenarios_partial_update` | `PatchedScenarioMasterJobScenarioSerializerWrite`, `ScenarioMasterJobScenarioSerializerWrite` | C; T4 |
| `PATCH /v1/unified_mitigation_projects/{id}`; `v1_unified_mitigation_projects_partial_update` | `PatchedUnifiedMitigationProjectUpdate`, `UnifiedMitigationProjectUpdate` | C; T4 |
| `POST /auth/jwt/api-token-auth/`; `auth_jwt_api_token_auth_create` | `CustomJSONWebToken` | C; T4 |
| `POST /v1/emm/edr_scan_schedules`; `v1_emm_edr_scan_schedules_create` | `EdrScanSchedule` | C; T4 |
| `POST /v1/mssp/public/partner/customer`; `v1_mssp_public_partner_customer_create` | `PublicPartnerCompany`, `PublicPartnerCustomUser` | C; T4 |
| `POST /v1/mssp/public/partner/key`; `v1_mssp_public_partner_key_create` | `PublicPartnerKey` | C; T4 |
| `POST /v1/unified_mitigation_projects`; `v1_unified_mitigation_projects_create` | `UnifiedMitigationProjectCreate` | C; T4 |
| `POST /v1/unified_mitigations`; `v1_unified_mitigations_create` | `UnifiedMitigationCreate` | C; T4 |

### Changed Shared Components

All 82 changed shared component schemas are listed below. Type/object constraint removal is
a relaxation to unconstrained data, not a new object guarantee. Additions to response `required`
lists are provider guarantees, not extra caller inputs. Current response dictionaries are not
validated against these schemas. Request-side relaxations still require a validation review in T4.
`UnifiedMitigationProjectCreate` adds a required read-only warning to a request/response schema;
current generic `call` skips body validation for its `detection engineering` tag, so this is not
a demonstrated new local rejection. Preserve that distinction when reviewing validator behavior.

| Component | Structural delta | Class / severity / disposition |
| --- | --- | --- |
| `AssetGroupSerializerRead` | `rules`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `AssetSerializerRead` | add `monitor boolean default false`; `detected_ip`: `format <absent> -> ipv4`; `ipv4_address`: `format <absent> -> ipv4`; `ipv6_address`: `format <absent> -> ipv6`; required adds `monitor` | C, Low; T4 |
| `AssetSerializerReadMinimal` | `detected_ip`: `format <absent> -> ipv4`; `has_new_arch`: `type string -> boolean`; `ipv4_address`: `format <absent> -> ipv4`; `modified`: `format <absent> -> date-time`; `tags`: `items <absent> -> TaggedItemTagRead; type string -> array`; `time_skew`: `format <absent> -> date-time` | C, Low; T4 |
| `CompanyConnectorSerializerRead` | `additional_configuration_options`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `CustomJSONWebToken` | add `mfa_token string` | C, Low; T4 |
| `EdrScanSchedule` | `days_of_week`: `additionalProperties any -> <absent>; type object -> <absent>`; `target_asset_ids`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `EdrScanScheduleDetail` | `days_of_week`: `additionalProperties any -> <absent>; type object -> <absent>`; `target_asset_ids`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `ExtendedUnifiedMitigation` | add `sync_status SyncStatusEnum`; `metadata`: `additionalProperties any -> <absent>; type object -> <absent>`; description changed (implementation details excluded); required adds `sync_status` | C, Low; T4 |
| `ModalityEnum` | description changed (implementation details excluded); enum adds `tdi-report` | C, Low; T4 |
| `NestedAssetGroup` | `rules`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `NestedMitigation` | `references`: `additionalProperties any -> <absent>; type object -> <absent>`; `tags`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PaginatedAssetGroupSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedCompanyConnectorSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedEdrScanScheduleList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedExtendedUnifiedMitigationList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPhaseLogSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPhaseResultSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedProjectSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedProjectTemplateSerializerReadCustomList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedProjectTemplateTestList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicAssessmentList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicFlexPackageSerializerV3List` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicPartnerFlexEntitlementList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicPartnerKeyList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicReadyCompanyConnectorSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicReadyReportInstanceList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicReadyRunsList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicReadyTestPointList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicReadyWeaknessModelList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicReportInstanceList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedPublicScenarioSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedResultSummarySerializerAssessmentResultsList` | required adds `count`, `results` | C/P, Medium; T3/T4 (count contradicts cursor prose) |
| `PaginatedScenarioMasterJobScenarioSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedScenarioMasterJobSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedScenarioSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedScenarioTagList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedSourceTypeSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedTagSerializerReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedTaggedItemReadList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedUnifiedMitigationList` | required adds `count`, `results` | C, Low; T4 |
| `PaginatedUnifiedMitigationProjectList` | required adds `count`, `results` | C, Low; T4 |
| `PatchedEdrScanSchedule` | `days_of_week`: `additionalProperties any -> <absent>; type object -> <absent>`; `target_asset_ids`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PatchedPublicPartnerCustomerSSOSettingsWrite` | `idp_cert`: `nullable <absent> -> true`; `idp_metadata`: `nullable <absent> -> true`; `want_assertions_signed`: `default <absent> -> true; description changed`; `want_response_signed`: `default <absent> -> true; description changed`; description changed (implementation details excluded) | P/C, Medium; T2/T4 |
| `PatchedScenarioMasterJobScenarioSerializerWrite` | `model_json`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PatchedUnifiedMitigationProjectUpdate` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PatchedUnifiedMitigationUpdate` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PhaseLogSerializerRead` | `value`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PhaseResultSerializerRead` | `value`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `ProjectProjectFromTemplateApidoc` | omit `blueprint string` | P, High; T2/T4 |
| `ProjectSerializerRead` | add `business_entity_tags array[BusinessEntityTag]`; add `project_template_type_name string`; add `share_with_command_center boolean`; `meta_data`: `additionalProperties any -> <absent>; type object -> <absent>`; required adds `business_entity_tags`, `project_template_type_name` | C, Low; T4 |
| `ProjectTemplateSerializerReadCustom` | add `provided_by string`; `meta_data`: `additionalProperties any -> <absent>; type object -> <absent>`; required adds `provided_by` | C, Low; T4 |
| `ProjectTemplateTest` | `meta_data`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicAssessment` | add `generated_by GeneratedByEnum / BlankEnum / NullEnum`; add `on_demand_run_task_id_set_at string(date-time)?`; add `scheduled_run_task_id_set_at string(date-time)?`; add `share_with_command_center boolean`; `meta_data`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicAssessmentRuns` | `meta_data`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicFlexAsset` | `ipv4_address`: `format <absent> -> ipv4` | C, Low; T4 |
| `PublicFlexPackageSerializerV3` | `global_properties`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicFlexRunSerializerRead` | `file_name`: `maxLength 255 -> 1024`; `package_description`: `nullable <absent> -> true`; `package_id`: `nullable <absent> -> true`; `package_name`: `nullable <absent> -> true` | C, Low; T4 |
| `PublicPartnerCompany` | add `ava_policy_accepted_at string(date-time)?`; add `ava_policy_accepted_by string(uuid)?`; add `ava_policy_accepted_version string? maxLength 32`; add `ava_policy_live_at string(date-time)?`; add `ava_policy_rejected_at string(date-time)?`; add `ava_policy_rejected_by string(uuid)?`; add `ava_policy_requested_at string(date-time)?`; add `ava_policy_window_started_at string(date-time)?`; add `command_center_private boolean?`; add `hide_kibana boolean?`; add `ready_in_enterprise boolean?`; add `run_im_on_postgres boolean?`; `monthly_direct_sale`: `additionalProperties any -> <absent>; type object -> <absent>`; `support_contact`: `additionalProperties any -> <absent>; type object -> <absent>`; `yearly_direct_sale`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicPartnerCustomUser` | add `pinned_shortcuts any?`; `dashboard_config`: `additionalProperties any -> <absent>; type object -> <absent>`; `meta_data`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicPartnerCustomerSSOSettingsRead` | `auto_provision_attributes`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicPartnerCustomerSSOSettingsWrite` | `idp_cert`: `nullable <absent> -> true`; `idp_metadata`: `nullable <absent> -> true`; `want_assertions_signed`: `default <absent> -> true; description changed`; `want_response_signed`: `default <absent> -> true; description changed`; description changed (implementation details excluded); required drops `company` | P/C, Medium; T2/T4 |
| `PublicPartnerFlexEntitlement` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>`; `stripe_metadata`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicPartnerKey` | add `analysis_tokens integer?`; description changed (implementation details excluded) | C, Low; T4 |
| `PublicReadyReportInstance` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicReadyRuns` | `run_info`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicReadyTestPoint` | `detected_ip`: `format <absent> -> ipv4`; `ipv4_address`: `format <absent> -> ipv4` | C, Low; T4 |
| `PublicReportInstance` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicReportInstanceDetailJson` | `adversary_emulation_package_details`: `additionalProperties any -> <absent>; type object -> <absent>`; `baseline_package_details`: `additionalProperties any -> <absent>; type object -> <absent>`; `results`: `additionalProperties any -> <absent>; type object -> <absent>`; `unified_mitigations`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `PublicScenarioSerializerRead` | `supported_platforms`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `ResultSummarySerializerAssessmentResults` | add `drm_detection_outcome string`; add `drm_detection_outcome_id integer`; required adds `drm_detection_outcome`, `drm_detection_outcome_id` | C, Low; T4 |
| `ScenarioMasterJobScenarioSerializerRead` | `model_json`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `ScenarioMasterJobScenarioSerializerWrite` | `model_json`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `ScenarioSerializerRead` | omit `capabilities string`; omit `cloud_providers array[string]`; omit `company string(uuid)`; omit `created string(date-time)`; omit `extras object?`; omit `iocs array[ComparisonExpression]`; omit `last_updated string(date-time)?`; omit `model_json object`; omit `modified string(date-time)`; omit `runnable boolean?`; omit `scenario_tags array[ScenarioTag]`; omit `scenario_template ScenarioTemplateSerializerRead`; omit `scenario_type string`; omit `second_id string?`; omit `supported_platforms object?`; omit `user string`; omit `user_id string(uuid)`; add `has_modules string`; add `modules string`; `description_json`: `nullable <absent> -> true; readOnly true -> <absent>; type string -> <absent>`; `id`: `readOnly true -> <absent>`; required adds `has_modules`, `modules`; required drops `capabilities`, `cloud_providers`, `company`, `created`, `description_json`, `id`, `iocs`, `model_json`, `modified`, `scenario_tags`, `scenario_template`, `scenario_type`, `user`, `user_id` | P, High; T2/T4 |
| `ScenarioTag` | `meta_data`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `TagSerializerRead` | `meta_data`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `TaggedItemTagRead` | `meta_data`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `UnifiedMitigation` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `UnifiedMitigationCreate` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `UnifiedMitigationProject` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>`; description changed (implementation details excluded) | C, Low; T4 |
| `UnifiedMitigationProjectCreate` | add `operational_visibility_warning string`; `metadata`: `additionalProperties any -> <absent>; type object -> <absent>`; required adds `operational_visibility_warning` | C, Low; T4 |
| `UnifiedMitigationProjectUpdate` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |
| `UnifiedMitigationUpdate` | `metadata`: `additionalProperties any -> <absent>; type object -> <absent>` | C, Low; T4 |

### Omitted Components

All nine omissions are P/High/T2 where they supported assets, blueprints, or scenario details;
otherwise P/Medium/T2. Do not restore guessed shapes or infer that the server removed fields.
References to these components disappear with their referring declarations; neither input has
dangling references.

- `BlueprintSerializerRead`.
- `FiredrillUserSerializerReadMinimal`.
- `Mitigation`.
- `PaginatedAssetSerializerReadList`.
- `PaginatedBlueprintSerializerReadList`.
- `Phase`.
- `PhaseMitigation`.
- `ScenarioTemplateSerializerRead`.
- `SystemRole`.

### Added Components

All 117 additions are N/T4 for adoption review; exposing them is T6, except CSV components
(N/P/High/T5). Names are an inventory, not an approved payload or output projection. Their
operation bindings, parameter and body media, and response roles appear in the addition table.
Auxiliary/unreferenced schemas do not override the shapes actually bound to operations: notably
the existence of `AssessmentCSVExportAccepted` and `AssessmentCSVExportList` does not resolve
the paginated 202/list mismatch. Required body fields must be checked via their bound schemas
when a new capability is selected, including read-only fields that are also marked required.

- `ApiVersionEnum`.
- `AppBannerValue`.
- `AssessmentCSVExportAccepted`.
- `AssessmentCSVExportList`.
- `AssessmentCSVExportListItem`.
- `AssessmentCSVExportListItemStatusEnum`.
- `AssessmentCSVExportStatus`.
- `AssetMetrics`.
- `AssetRef`.
- `AssetRow`.
- `AssetScenarioRow`.
- `AuthBannerValue`.
- `BusinessEntityTag`.
- `Cards`.
- `CommandCenterSetup`.
- `Company`.
- `CompanyConfigurationSerializerRead`.
- `CompanyEntitlementSubscriptionCreate`.
- `CompanyEntitlementSubscriptionRead`.
- `CompanyEntitlementSubscriptionUpdate`.
- `CompanySubscriptionTransactionCreate`.
- `CompanySubscriptionTransactionRead`.
- `CompanyWelcomeMessage`.
- `CustomerCompany`.
- `CustomerRow`.
- `CustomerSummary`.
- `DeepSurfaceInstanceRead`.
- `DeepSurfaceInstanceReadStatusEnum`.
- `EmmDataSourceImportSchedule`.
- `EntitlementSubscriptionNested`.
- `EntitlementTypeName`.
- `GeneratedByEnum`.
- `Histogram`.
- `Histograms`.
- `HostedAgentMonitorResponse`.
- `HostedConnectorManagerMonitor`.
- `InsightTemplateRef`.
- `InsightTemplateType`.
- `IntegrationCard`.
- `KindEnum`.
- `Meta`.
- `Overview`.
- `PagedAssetRow`.
- `PagedAssetScenarioRow`.
- `PagedCustomerRow`.
- `PagedPartnerRow`.
- `PagedScenarioRow`.
- `PagedTemplateRow`.
- `PaginatedAssessmentCSVExportAcceptedList`.
- `PaginatedAssessmentCSVExportListList`.
- `PaginatedCompanyEntitlementSubscriptionReadList`.
- `PaginatedCompanySubscriptionTransactionReadList`.
- `PaginatedPublicNoteList`.
- `PaginatedPublicTagSetList`.
- `PaginatedRemoteCommandCenterList`.
- `PaginatedRemoteManagementEnrollmentTokenList`.
- `PaginatedRemoteManagementGrantList`.
- `PaginatedScenarioTagSerializerReadList`.
- `PartnerCompany`.
- `PartnerRow`.
- `PatchedCompanyAppBanner`.
- `PatchedCompanyAuthBanner`.
- `PatchedCompanyEntitlementSubscriptionUpdate`.
- `PatchedCompanyWelcomeMessage`.
- `PatchedEmmDataSourceImportSchedule`.
- `PatchedHostedAgentMonitorRequest`.
- `PatchedHostedConnectorManagerMonitor`.
- `PatchedWatchtowerEntitlementCorrection`.
- `PublicAssessmentSearchFilters`.
- `PublicAssessmentSearchRequest`.
- `PublicAssessmentSearchResponse`.
- `PublicAssessmentSearchResult`.
- `PublicAssessmentSearchSort`.
- `PublicAssessmentSearchSortDirectionEnum`.
- `PublicAssessmentSearchSortFieldEnum`.
- `PublicAssessmentSearchTag`.
- `PublicNote`.
- `PublicNoteContentTypeEnum`.
- `PublicNoteCreate`.
- `PublicReadyRunAllCustomers`.
- `PublicReadyRunOnDemandResponse`.
- `PublicReadyRunOnDemandRun`.
- `PublicReadyScheduleProjectTemplateForCustomers`.
- `PublicTag`.
- `PublicTagConflict`.
- `PublicTagCreate`.
- `PublicTagSet`.
- `PublicTagSetCreate`.
- `PublicTagSetTag`.
- `Range`.
- `Refresh`.
- `RemoteCommandCenter`.
- `RemoteCommandCenterReenroll`.
- `RemoteCommandCenterRegister`.
- `RemoteCommandCenterStatusEnum`.
- `RemoteManagementEnrollRequest`.
- `RemoteManagementEnrollResponse`.
- `RemoteManagementEnrollmentToken`.
- `RemoteManagementEnrollmentTokenMint`.
- `RemoteManagementGrant`.
- `RemoteManagementIdentity`.
- `ScenarioMetrics`.
- `ScenarioRef`.
- `ScenarioRow`.
- `ScenarioTagSerializerRead`.
- `ScopeEnum`.
- `SetBusinessUnitsRequest`.
- `SetSalesforceIdRequest`.
- `SourceStatus`.
- `Status`.
- `SubscriptionTypeName`.
- `SyncStatusEnum`.
- `TemplateRow`.
- `TransactionTypeNested`.
- `WebhookTicketSnapshot`.
- `WebhookTicketSnapshotStatusEnum`.
- `WebhookTicketUpdate`.

## Validation Record

### Original Audit

Performed offline: hashes; metadata/secret inspection; method/path and ID comparison; duplicate,
missing-ID, and local-reference checks; in-memory indexing; source/script binding inventory;
old/candidate lookup and generic-parameter probes; and code/help/docs comparison. CLI help was
checked for root, `call`, `join`, `tui`, `export assessments`, `backup configs`, `assets list/show`,
`blueprints list`, `results list`, and `build assessment from-template`. No tenant requests, jobs,
downloads, or provider outreach occurred. No runtime tests or fixtures are added by this docs-only
audit; focused regression requirements are attached to each confirmed incompatibility in T1/T2.

Required change checks: source documentation links, public safety, strict public mirror, secret
scan, deep-dive render/contract verification, strict MkDocs, rendered local links, and
`git diff --check`. Generated site and comparison artifacts stay outside Git.

### Development Validation, 2026-12-04

The working-tree T1 guards, T2 offline regressions, T3 pagination/backoff behavior, and T4 cache
preparation passed `.venv/bin/python scripts/quality_gate.py`: **2,437 tests and 47 subtests**,
Ruff, mypy, dependency/release checks, public safety (including the built wheel), secret scanning,
public-mirror dry run, MCP checks, CLI/GA contracts, architecture boundaries, source links,
deep-dive checks, strict MkDocs, and rendered links. The command help surfaces listed above and
`git diff --check` also passed. This is local development evidence, not CI or release evidence.
No tenant requests, jobs, downloads, or provider outreach occurred.

Next: obtain the per-item provider answers in the [intake](API_SPEC_PROVIDER_INTAKE.md) to close
T2, then complete T4's final validation review and separately scoped schema adoption. T3's
central-playbook review remains pending before release. CSV implementation remains gated on the
[response and download evidence](RESULTS_CSV_EXPORT_CONTRACT.md#evidence-needed-before-implementation).
The bundled schema is unchanged; no release or publication was performed.

### Request-Validation Regressions, 2026-12-05

`.venv/bin/python -m pytest -q tests/test_api_spec_request_validation.py` passed all 146 cases.
Ruff and mypy passed for the new module. This focused validation adds to the full working-tree
gate recorded above; it does not claim a fresh full-suite or CI run. The
[request-validation review](#request-validation-review) describes the provider extract and its
limits. No runtime implementation or bundled-schema changes are part of this increment.

### Boundary Regression Fixes, 2026-12-05

Offline regressions reproduced two gaps: list/object path-parameter names raised an unhandled
`TypeError`, and repeated export selector values bypassed retry/JSON-iterator checks even though
HTTPX serialized them as opted-in values. The binding guard now checks name types before building
its set. Export guards inspect serialized query values, so any opt-in prevents replay or JSON
iteration; false-only async selectors retain ordinary safe-method retries.

The new cases failed before the fixes; all 166 focused cases in `test_operation_bindings.py`,
`test_client_retry_after.py`, and `test_pagination.py` then passed. CLI/service binding tests assert
no request and no malformed-name disclosure. Retry tests cover timeouts, connection errors, 429,
and 503; iterator tests reject repeated CSV/observable/async selectors before HTTP. Ruff and mypy
passed for `src` and `tests`.

The full working-tree `.venv/bin/python scripts/quality_gate.py` subsequently passed with
**2,635 tests and 47 subtests**, including the 146 request-validation regressions above. Dependency
and release governance, wheel/source safety, secret scanning, public-mirror dry run, MCP/CLI/GA
contracts, architecture boundaries, Ruff, mypy, deep-dive checks, strict MkDocs, and source/rendered
links all passed. This is local development evidence; it does not replace CI or release approval.

No additional cross-tool playbook impact for these boundary fixes: they enforce the already
documented unsupported-schema and export-safety policies without changing commands, artifacts, or
workflow sequencing. The parent T3 central-playbook review is still pending before release.
No tenant request, provider outreach, schema adoption, job, download, or release occurred.

### Supplied Provider Source Revalidation, 2026-12-05

The provider file was read directly, its SHA-256 matched the audited source, and its 187 paths and
222 indexed operations were reconfirmed. Direct source checks also matched the frozen query
declarations for all 91 omitted names across 11 GET operations and the recorded asset/blueprint
bindings. The request-contract checker matched all nine reviewed operations against the committed
structural extract. All 146 CLI request-validation cases passed
with that extract; six checker regressions passed for metadata exclusion, validation preservation,
escaped/cyclic local references, invalid references, source/fixture drift, and redacted failures.
Ruff and mypy passed for the checker and both test modules.

The updated full suite passed **2,641 tests and 47 subtests**. Quality-gate checks through pytest
passed, including source/wheel safety, secret scanning, public-mirror dry run, contracts,
architecture, Ruff, and mypy. The documentation stage initially flagged the external source
filename as a repository file reference; after correcting that Markdown formatting, the remaining
source-link, deep-dive, strict MkDocs, and rendered-link checks passed without repeating the tests.

This revalidation replaces the synthetic variant used by the earlier request-validation tests.
The provider document itself still declares no response body for the asset collection, no CSV
success media for results, and the already recorded paginated export-job envelopes. These are
specific limitations of the supplied reference. No runtime schema or
provider request changed. No additional cross-tool playbook impact: only regression provenance
and offline verification tooling changed; command syntax, artifacts, and workflow sequencing did
not change. The parent T3 review remains pending before release.

Continue with the [compatibility and adoption roadmap](ROADMAP.md#api-spec-compatibility-and-adoption)
and the [CSV evidence prerequisites](RESULTS_CSV_EXPORT_CONTRACT.md).
