# Contributing

Thanks for improving the AttackIQ CLI. Keep changes small, tested, and aligned with repository standards.

Start with the [collaborator playbook](docs/COLLABORATOR_PLAYBOOK.md) for the complete setup,
branch/PR workflow, pytest, Ruff, mypy, validation choices, and CI troubleshooting procedure.
The sections below are a quick reference and links to specialist guidance.

## Agent Governance
See the governance hub at `docs/GOVERNANCE.md` for scope rules, approvals, and response format.

## Development Setup
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints.txt -e ".[dev,docs]"
pytest
```

On Windows PowerShell, replace the activation line with
`.\.venv\Scripts\Activate.ps1`.

## Style and Testing
- Python 3.10+ only; 4-space indentation; line length 100.
- Run `ruff check src tests` for linting.
- Add focused pytest tests for new behavior or bug fixes.
- Run `mkdocs build` when changing local wiki, playbook, or architecture docs.

## Local Documentation and Maintenance

Install only documentation tools with `python -m pip install -c constraints.txt -e ".[docs]"`,
or use the combined development setup above. Build and preview the site locally:

```bash
mkdocs build --strict --site-dir /tmp/attackiq-cli-docs-site
mkdocs serve --dev-addr 127.0.0.1:8000
```

Generated `site/`, package builds, and other runtime artifacts are disposable and must
stay out of Git. For documentation changes, follow the
[session bootstrap](docs/SESSION_BOOTSTRAP.md) and run the reference checks:

```bash
python3 scripts/check_doc_links.py
python3 scripts/render_deep_dives.py --check
python3 scripts/verify_deep_dives.py
```

Regenerate changed deep dives with `python3 scripts/render_deep_dives.py`.
For code changes, run `python3 scripts/quality_gate.py`; use `--dry-run` to inspect
the checks. Docs-only updates do not require Python tests.

Release engineering, dependency constraints, secret scanning, public safety,
public mirrors, audits, and enterprise package/evidence procedures are covered in
[production readiness](docs/PRODUCTION_READINESS.md),
[public release guidance](docs/PUBLIC_RELEASE.md), and the
[release-prep evidence checklist](docs/RELEASE_PREP_EVIDENCE_CHECKLIST.md).
Follow [governance](docs/GOVERNANCE.md) before publication.

## Security Expectations
- Never log or commit secrets; prefer environment variables.
- New network calls must have explicit timeouts and TLS verification.
- Redact tokens and credentials in logs and error messages.

## Agent Contributions
- Follow governance rules in `docs/GOVERNANCE.md` and `docs/sub-agent-scope.md`.
- Use skills from `skills/README.md` when tasks match their scope.
- Reuse shared snippets from `docs/agent-snippets.md`.
- Provide responses in the standard agent format when acting as a sub-agent.

## Agent Onboarding
Start with the governance hub at `docs/GOVERNANCE.md` to understand scope boundaries,
approval rules, and response format expectations. Use the skills index to select the right
playbook before making changes.

## Agent Checklist
- Confirm the task scope and success criteria with the lead.
- Avoid cross-cutting edits; keep changes local and reversible.
- Redact secrets and avoid logging sensitive fields.
- Report tests run (or why they were skipped).

## Pull Requests
- Keep PRs scoped to one logical change.
- Include a brief summary and testing notes.
- Add screenshots or command examples when output changes.
