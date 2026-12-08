# Advanced authoring reference

Use this chapter when moving from the worked examples to a reviewed scenario of your own.
Revisit the [design contract](design.md#write-the-contract) before adding behavior.

## Keep reusable logic separate from framework adapters

The reusable functions accept explicit inputs and return small evidence objects. They can run
in pytest without agent configuration, reporter globals, or a trusted runtime. Adapters translate
the model into those calls, classify errors, and report bounded metadata. This keeps most tests
fast while preserving a smaller runtime-validation surface.

Use the descriptor for input types, defaults, and presentation. Enforce allowlists and semantic
constraints again in code: descriptor validation alone is insufficient for direct function calls.
For larger phase interfaces, follow the repository's existing `ParameterValidationMixin` and
Marshmallow schema pattern after inspecting the matching runtime version. The course validates
inside the shared functions to keep its adapter small; it does not add Marshmallow dependencies.

## Lifecycle and exceptions

For the inspected 0.0.3 runtime, phase `.execute()` calls `setup`, calls `run` only if setup
succeeds, then normally calls `cleanup` in a `finally`. Cleanup may be disabled by execution
flags or general-cleanup policy. A cleanup return value is ignored. Exceptions and a false run
result have different reporting paths. Scenario outcome comes from tracked critical phases,
scenario type, and success criteria, not the scenario `run` return value.

The multi-phase example owns its cleanup in a Python `finally` and reports cleanup as a separate
critical action. Exceptions before a framework phase reaches its action, including reporter
initialization failure, can still prevent a callback from running. Treat infrastructure failure
as incomplete validation and inspect for owned leftovers. An abrupt process termination cannot
be made safe merely with `finally`; use platform cleanup facilities appropriate to real artifacts.

Catch expected exceptions narrowly. Map invalid user configuration to the framework's parameter
error where appropriate. Return false for an expected unsuccessful action; let unexpected defects
remain errors. Do not catch every exception and return true. If cleanup itself raises, preserve
the earlier failure in private diagnostic context while reporting both failures without secrets.

## Dependencies and packaging

Keep requirements small, pinned for your delivery process, and compatible with the agent's
Python and operating system. The CLI's dependency set is not automatically the scenario's
dependency set. Prepare trusted offline wheels and review their provenance, platform tags, and
licenses. Do not download packages from within a scenario. The local packaging CLI uses
`--no-index`; an unresolved requirement should fail closed. Link to the
[runtime reference](../../SCENARIO_WIZARD_LOCAL_CREATE.md) for cache layout, extracted
site-packages, offline staging, and subprocess behavior.

When changing a package, inspect the processed descriptor and archive again. Stable identities
and incremented versions support reviewable revisions; a digest identifies the exact artifact
that was handed off. Generated venvs and packages are outputs, not source.

## Logging and redaction

Prefer fixed outcomes, bounded counts, and status codes. The HTTP result never includes a URL,
body, header, or exception text. Do not log model dictionaries, tokens, cookies, credentials,
environment variables, full command lines, or arbitrary response bodies. Synthetic fixture
values are the only data in the course. Real authoring needs a reviewed safe projection too.
Framework redaction is useful defense in depth, not permission to emit sensitive values.

The templates use execution decorators; these adapters deliberately omit them to avoid adding
argument logging around model values and callbacks. They retain normal framework phase reporting.
Review any decorator's behavior before applying it to sensitive parameters.

## Idempotence and platform assumptions

Create unique workspaces, record ownership before performing the action, and delete only what
the execution owns. Validate before side effects. Cleanup should tolerate repeated attempts and
partially created state. The canary can run twice without depending on an earlier artifact;
the multi-phase example verifies that the same owned directory is gone.

The teaching commands assume a POSIX authoring shell. Python paths and temporary directories use
portable standard-library APIs, but packaging success on one host does not establish agent support
on Windows, macOS, or another Linux distribution. Check descriptor platform declarations against
actual authorized runs; do not advertise the generator's inherited platform list as tested
coverage. Loopback refers to the executing agent itself, including container or namespace boundaries.

## Troubleshooting

Follow the first matching decision, then retry the narrowest failing check.

| Observation | Decision and next check |
| --- | --- |
| Import fails before any test | Confirm repository root, `.venv` interpreter, and teaching `PYTHONPATH`; return to [setup](orientation.md) |
| Tests cannot bind a socket | Allow the local fixture in the authoring environment; do not replace it with an external service |
| Label or timeout rejected | Compare the [model](bounded-http.md#configuration-and-boundaries) with the validation rule; confirm numbers are numbers, not strings |
| Connection refused | Start the fixture on the executing host, check the explicit port, then retry once |
| Timeout or oversized response | Inspect the synthetic fixture's behavior; keep time and size bounds |
| HTTPS certificate failure | Check the trusted CA and IP certificate identity; keep TLS verification enabled |
| Preflight fails and action is skipped | Fix prerequisites first; skipped work is not evidence of execution |
| Action succeeds but scenario evidence fails | Compare exact expected bytes, stage results, and success criteria |
| Cleanup fails or execution is interrupted | Inspect only the run-owned directory; record residual state and handle it under the lab procedure |
| Runtime invalid or Python unavailable | Use `runtime validate`, check 3.12 and the trusted bundle; follow the [runtime reference](../../SCENARIO_WIZARD_LOCAL_CREATE.md) |
| Create output already exists | Use a fresh private workspace and restage; preserve reviewed revisions separately |
| Offline package dependency missing | Stage the approved matching wheel; do not enable an implicit online fallback |
| Packaging succeeds but lab fails | Inspect agent platform/model/fixture and phase reports; packaging does not exercise the agent |

## Documented exceptions

The repository prefers `httpx` for Python network calls. This intentionally narrow HTTP lesson
uses `http.client` to avoid adding or staging a new Wizard dependency. It compensates with an
exact loopback allowlist, explicit socket timeouts, a body deadline between chunks, a 65-byte
read bound, verified HTTPS defaults, no proxy discovery, no redirects, no retries, and guaranteed
connection closure. It is not a general HTTP client. New remote probing needs a separate design
and authorization; do not relax this example's destination rule.

The fixture uses plaintext HTTP only on loopback with synthetic data. No TLS-verification bypass
is introduced. The examples use `TemporaryDirectory` for immediate owned cleanup instead of
framework cleanup registration; this is adequate for these disposable files during normal
Python unwinding, not durable cleanup after agent termination. Shell setup commands are explicit
operator actions; scenario code launches no shells or commands.

## Author review checklist

- [ ] A reviewer can state what a positive and negative result establish.
- [ ] Inputs are validated before side effects, with safe defaults and explicit limits.
- [ ] Expected failures, skips, partial results, and unexpected errors have distinct meanings.
- [ ] Critical phases and success criteria match the contract, including cleanup.
- [ ] Cleanup owns its targets and has tests for failure after partial creation.
- [ ] Logs and reports contain only reviewed bounded metadata.
- [ ] Dependencies, platform declarations, descriptor, IDs, version, and archive are reviewed.
- [ ] Unit tests, Wizard validation, and authorized lab evidence are recorded separately.

**Continue:** [Course paths](index.md), [package handoff](packaging.md), or the existing
[upload playbook](../scenario-upload.md).
