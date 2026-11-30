# Collaborator Playbook

Use this playbook to set up a development checkout, make a focused change, run the right checks,
and submit a pull request. Run commands from the repository root unless stated otherwise.
`CONTRIBUTING.md` is the short entry point; this page contains the working procedure.

The authoritative check list is `scripts/quality_gate.py`, with tool configuration in
`pyproject.toml`. For security and approval boundaries, follow [governance](GOVERNANCE.md).
For release selection, use [current state](STATE.md#release-status): a development checkout's
package version does not by itself identify the production-ready release.

## Set Up Once

Clone the repository URL supplied by a maintainer, then enter the checkout. Confirm that
`origin` is the intended contribution remote. Public mirror publication is a separate
[release workflow](PUBLIC_RELEASE.md); never push private source history to the public mirror.

Use Python 3.10 or newer; Python 3.12 matches the documentation CI interpreter. Main CI tests
Python 3.10, 3.11, 3.12, and 3.13. Keep new code compatible with the Python 3.10 baseline.

On Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints.txt --upgrade pip
python -m pip install -c constraints.txt -e ".[dev,docs]"
python -m attackiq_cli --help
```

On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -c constraints.txt --upgrade pip
python -m pip install -c constraints.txt -e ".[dev,docs]"
python -m attackiq_cli --help
```

If activation is unavailable, use `.venv/bin/python` on POSIX or
`.\.venv\Scripts\python.exe` on Windows in place of `python` below. Linux CI is the reference
environment for the full gate; some repository scripts use POSIX temporary paths.

Editable installation makes changes under `src/` available immediately. Reinstall with the same
constraints command after dependency declarations change. Do not bypass constraints to resolve
an installation failure; check the selected interpreter and report the conflicting requirement.
Tenant credentials are unnecessary for help, local unit tests, and fixture-based CLI tests.

## Start and Update a Branch

Start from a clean working tree and the remote default branch:

```bash
git status --short --branch
git fetch origin
git symbolic-ref --short refs/remotes/origin/HEAD
git switch -c feat/short-description origin/HEAD
```

Replace `feat/short-description` with a descriptive branch name; `fix/` and `docs/` are also useful
prefixes. `origin/HEAD` follows the default branch rather than assuming `main` or `master`.
If that reference is missing or outdated, refresh it with `git remote set-head origin --auto`.
Commit or deliberately stash existing work before switching branches.

To bring a shared feature branch up to date without rewriting collaborators' commits:

```bash
git fetch origin
git merge origin/HEAD
```

Resolve conflicts file by file, stage the resolutions, and complete the merge with `git commit`.
Use `git merge --abort` if you need to return to the pre-merge state. Recheck affected behavior
after conflict resolution. Coordinate before rebasing a shared branch; avoid force-pushing over
someone else's work. Keep unrelated fixes in separate PRs.

## Find the Right Files

| Area | Where to start |
| --- | --- |
| CLI registration and global options | `src/attackiq_cli/cli.py` |
| Command options, validation, and output | The matching `src/attackiq_cli/cli_*.py` module |
| Reusable service behavior | `src/attackiq_cli/services.py`, matching service modules, and `src/attackiq_cli/service_core.py` |
| HTTP, authentication, retries, and timeouts | `src/attackiq_cli/client.py` |
| Tests and synthetic fixtures | `tests/` and `tests/fixtures/` |
| Tool settings and dependency pins | `pyproject.toml` and `constraints.txt` |
| Documentation and site navigation | `docs/` and `mkdocs.yml` |

Read [architecture standards](ARCHITECTURE_STANDARDS.md) before adding a module or changing
ownership boundaries. The architecture gate enforces an 800-line Python module limit.
Avoid editing the bundled `src/attackiq_cli/openapi.yaml` unless changing the schema is intended.
For a new command, follow `skills/cli-command-creation.md`; for paging or exports, use
`skills/api-pagination-export.md`.

## Run Checks While Developing

### Pytest: Verify Behavior

Run a focused file first, then broaden to related tests as the change requires:

```bash
python -m pytest -q tests/test_cli_unified_mitigations.py
python -m pytest -q tests/test_services_unified_mitigations.py tests/test_cli_unified_mitigations.py
python -m pytest -q tests/test_cli_unified_mitigations.py -k invalid_options
python -m pytest -x -vv tests/test_cli_unified_mitigations.py
```

`-k` selects matching test names; check the selected count so a filter does not accidentally
exclude the behavior you meant to verify. `-x` stops at the first failure, and `-vv` shows
individual test names. Read the first failing assertion and traceback before changing code.

Add small regression tests alongside behavior changes. Cover expected behavior, invalid inputs,
and relevant safety boundaries. Use synthetic fixtures, mocked HTTP, and temporary output paths;
do not copy tenant payloads or credentials into fixtures. Review golden-file changes against
the intended behavior rather than blindly accepting regenerated output.

The complete configured suite is:

```bash
python -m pytest -q
```

Running only `pytest tests` omits configured suites under `custom-scenarios/` and
`examples/scenario-development/`. The full quality gate runs all configured test paths.
The marker names in [regression testing strategy](REGRESSION_TESTING_STRATEGY.md) are proposals,
not a guaranteed implemented selection mechanism. Select by file or test name today.
Live tenant testing is separate, requires explicit opt-in and workflow authorization, and is not
a prerequisite for an ordinary fixture-based contribution.

### Ruff: Check Style and Common Mistakes

```bash
python -m ruff check src tests
```

Ruff checks imports, unused names, likely bugs, and configured style rules. The repository uses
4-space indentation and a 100-character line limit. Read the diagnostic's rule code and file/line
location, fix the cause, and rerun the check. For a deliberate automatic fix, restrict the command
to the changed file, then review the diff:

```bash
python -m ruff check --fix src/attackiq_cli/cli_unified_mitigations.py
git diff
```

Replace the example path with your changed file. Do not introduce broad suppressions or unrelated
formatting changes to make lint pass. `ruff check` is linting; the standard gate does not run
`ruff format`. The full gate also lints selected scripts and custom-scenario sources beyond
`src` and `tests`.

### Mypy: Check Types

```bash
python -m mypy src tests --cache-dir /tmp/aiq-cli-mypy
```

Check the type expected at the reported boundary and the value actually supplied. Prefer accurate
annotations and explicit validation of uncertain input over adding `Any` or ignoring the error.
The full gate includes additional custom-scenario files; its command list is authoritative.

## Choose the Pre-PR Validation

| Change | Validation |
| --- | --- |
| Python code, tests, dependencies, or check scripts | Focused checks while editing, then the full quality gate |
| Documentation prose, links, or navigation only | Documentation checks below; Python tests are unnecessary |
| Executable examples or documentation tooling | Relevant example/tool tests as well as documentation checks; use the full gate for Python changes |
| Release or publication | Full gate plus the separately documented release and audit checks |

For code changes:

```bash
python scripts/quality_gate.py --dry-run
python scripts/quality_gate.py
git diff --check
```

`--dry-run` lists commands without validating anything. The full gate stops on its first failure
and includes dependency/release governance, safety and secret scans, public-mirror dry run,
MCP/CLI contracts, architecture boundaries, Ruff, mypy, pytest, and documentation checks.
If documentation dependencies are intentionally absent, `--no-mkdocs` skips strict site rendering
and rendered-link checks; report that omission and validate documentation separately. It does
not skip the source-reference or deep-dive checks. Dependency vulnerability audits remain separate
[release checks](RELEASE_PREP_EVIDENCE_CHECKLIST.md).

For documentation-only changes:

```bash
python scripts/check_public_safety.py --skip-wheel
python scripts/check_public_mirror.py --allow-dirty --skip-wheel
python scripts/check_doc_links.py
python scripts/render_deep_dives.py --check
python scripts/verify_deep_dives.py
python -m mkdocs build --strict --site-dir /tmp/attackiq-collaborator-docs
python scripts/check_doc_links.py --site-dir /tmp/attackiq-collaborator-docs
git diff --check
```

Use [documentation hosting](DOCS_HOSTING.md#preview-locally) for the isolated, pinned documentation
environment used to reproduce site builds. Keep generated HTML outside Git. If a deep-dive
contract intentionally changes, update its source and regenerate with
`python scripts/render_deep_dives.py`; do not hand-edit generated content to suppress drift.
Follow [session bootstrap](SESSION_BOOTSTRAP.md) when checking documentation against CLI behavior.

## Submit, Review, and Merge

1. Inspect `git diff` and `git status --short`. Stage only intended files with `git add` and
   inspect `git diff --cached` before committing. Exclude credentials, raw API responses, tenant
   exports, virtual environments, builds, and generated runtime artifacts.
2. Commit one logical change with a short imperative message, such as
   `Document collaborator workflow`. Push your branch with `git push -u origin HEAD`.
3. Open a PR against the repository's default development branch. Use a draft while work is
   incomplete. Follow `.github/pull_request_template.md`: describe the problem and resulting
   behavior, security impact, checks run, and documentation impact. Include relevant issue links
   and example commands when output or UX changes.
4. State whether cross-tool playbooks are affected. Link the corresponding central-playbook PR
   or record `No cross-tool playbook impact` with a concrete reason. Update README, state, and
   feature docs when command behavior changes; a prose-only guide does not change release status.
5. Read CI failures and address review findings. Mark the draft ready when complete. After new
   commits or conflict resolution, rerun the affected checks and confirm CI covers the latest head.
6. Before merging, confirm scope, review completion, passing applicable checks, and the target
   branch. Follow configured repository protection rules; collaborator access alone does not
   establish that checks or reviews may be bypassed. Use [review standards](REVIEW_STANDARDS.md).

Main CI in `.github/workflows/ci.yml` runs the Python 3.10-3.13 matrix. Documentation CI in
`.github/workflows/docs.yml` uses Python 3.12 and the pinned `requirements-docs.txt` environment.
A PR site build validates documentation; it does not publish the live site. Publication follows
the separate [documentation hosting procedure](DOCS_HOSTING.md#publish-an-update).

## Troubleshoot a Failed Check

| Symptom | Next step |
| --- | --- |
| Module or tool cannot be imported | Check `python --version` and `python -m pip --version`, then repeat the constrained editable install in the intended venv |
| Pytest collects zero tests | Remove or correct the `-k` filter and verify the file path; zero selected tests is not verification |
| A regression test fails | Reproduce that test with `-x -vv`; compare the expected contract with the actual result |
| Ruff or mypy fails | Fix the reported file/line and rerun the check; inspect any automatic edits before committing |
| CLI contract fixture is stale | Inspect the intended help change, regenerate with `python scripts/render_cli_contract.py`, and review the fixture diff |
| Architecture gate fails | Check the module size and ownership boundary; split cohesive behavior rather than raising the limit |
| Documentation build or links fail | Read the first warning/error, fix the source or navigation, rebuild strictly, and rerun rendered-link validation |
| Safety or secret scan fails | Remove or sanitize the flagged material before sharing output; if a real credential was exposed, follow the root `SECURITY.md` process |
| Local checks pass but CI fails | Compare the CI interpreter, dependency installation, check targets, and commit with your local run; main CI installs a regular package rather than editable source |

Report the command, interpreter version, affected commit, and a sanitized error excerpt when asking
for help. Do not attach raw configuration, credentials, tenant data, or full captured sessions.

No cross-tool playbook impact: this guide consolidates repository contribution and validation
instructions without changing CLI commands, shared artifacts, schemas, safety gates, or operator
workflow states.
