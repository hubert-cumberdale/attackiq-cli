# Documentation hosting

The documentation is hosted at
[AttackIQ CLI Docs](https://hubert-cumberdale.github.io/attackiq-cli/), including the
[interactive scenario development course](playbooks/scenario-development/index.md).
GitHub Pages serves the static MkDocs output from the public source mirror, without a paid
server, custom domain, application backend, or tenant credentials.

## Deployment boundary

The public repository's `docs-site` branch contains a sanitized documentation snapshot and
the example source, build configuration, pinned documentation requirements, and a
documentation publication manifest. It contains no private Git history or CLI release update.
Public `main` and release tags continue to follow the [release publication process](PUBLIC_RELEASE.md).

The Documentation workflow in `.github/workflows/docs.yml` builds with Python 3.12 and
`mkdocs build --strict`, then validates rendered local pages, assets, and fragments with
`scripts/check_doc_links.py --site-dir site` before uploading the artifact. The checker reads
`site_url` from `mkdocs.yml`, including the `/attackiq-cli/` project prefix; `--site-url` can
override it for a preview. Its original no-argument invocation still checks source file references.
Source checking builds one filename index per run and prunes dependency/cache directories before
descending, while retaining missing-file, ambiguity, and unique `src` match handling.
Pull requests build without deployment privileges. Deployment is
limited to pushes to `docs-site` in the public mirror. The separate deployment job has
`pages: write` and `id-token: write`; it uses GitHub's short-lived workflow token and OIDC.
No personal access token is stored in Actions secrets. Concurrent deployments are serialized.
Every push to `docs-site` builds, without a push path filter: independent one-commit snapshots
can have unrelated histories, so publishing must not depend on a changed-file comparison.
Pull requests retain documentation path filters, including the rendered-link checker.

The repository's Pages setting must use **GitHub Actions** as its build source. The
`github-pages` environment must allow deployments from `docs-site`; required environment
reviewers or protection rules, if added, must be satisfied before a run can publish.
The official actions use Node 24-compatible majors.

## Preview locally

From the repository root:

```bash
python3.12 -m venv /tmp/attackiq-docs-venv
/tmp/attackiq-docs-venv/bin/python -m pip install -r requirements-docs.txt
/tmp/attackiq-docs-venv/bin/python -m mkdocs build --strict --site-dir /tmp/attackiq-docs-preview
/tmp/attackiq-docs-venv/bin/python scripts/check_doc_links.py --site-dir /tmp/attackiq-docs-preview
/tmp/attackiq-docs-venv/bin/python -m mkdocs serve --dev-addr 127.0.0.1:8000
```

Open the local address printed by MkDocs. The source snapshot remains separate from generated
HTML. Keep preview output, venvs, and runtime packages outside the source repository.

The standard local `python scripts/quality_gate.py` also builds with `--strict` and validates
rendered links, matching documentation CI. It builds in a temporary directory that is removed
after success or failure. `--no-mkdocs` skips both rendered checks when documentation dependencies
are intentionally absent; source-reference checks still run.
The local gate also checks deep-dive render drift and contracts, matching main CI. These source
checks still run with `--no-mkdocs`.

No cross-tool playbook impact: these checks validate documentation without changing CLI commands
or operator workflows.

## Publish an update

Finish and review source changes first. Run source safety, secret scanning, documentation-link,
deep-dive, example-test, and strict MkDocs checks. Commit the reviewed changes locally so that
the source reference is reproducible. Do not publish a dirty-tree development export.

Run the strict public-mirror check against that clean source commit, including its wheel
safety check. Use the checked no-history snapshot as the input to a **documentation-only**
export with this fixed allowlist:

- `docs/`
- `examples/scenario-development/`
- `mkdocs.yml`
- `requirements-docs.txt`
- `scripts/check_doc_links.py`
- `.github/workflows/docs.yml`

Create the export outside the repository and exclude ignored caches, bytecode, symlinks, and
generated artifacts. Add `DOCS_PUBLICATION_MANIFEST.json` with the reviewed source commit,
public repository and branch, publication scope, and SHA-256 for each exported file. Run the
public-safety and secret scans on the export, install only the pinned documentation requirements,
and rebuild in strict mode from that directory before publishing. Commit the exported files in
a fresh one-commit Git repository; never push a private source branch to the public repository.

Before publishing, record the existing `docs-site` commit with `git ls-remote`. For the first
publication, require the branch to be absent. Subsequent documentation snapshots replace only
`docs-site`, using `--force-with-lease=refs/heads/docs-site:<reviewed-current-sha>`. Stop if the
remote value changes. Never use bare `--force` or move a release tag. `main` is outside this
documentation update's scope.

The push automatically starts the Documentation workflow. Confirm the build and deployment jobs
succeed, then verify every published HTML page and referenced local asset over HTTPS. Verify navigation,
code blocks, native disclosure controls, and the canonical `/attackiq-cli/` URL prefix.
The workflow rebuilds on every push to the public docs branch; it does not copy
unpublished changes out of the private development repository.

The live site can contain documentation ahead of the latest released CLI. Use the README's
release guidance and local CLI help to distinguish development behavior from published behavior.

## Troubleshooting

| Observation | Check |
| --- | --- |
| No workflow run after push | Confirm the public repository, `docs-site` branch, Actions availability, and branch-only push trigger; path comparisons can fail across independent snapshots |
| Build fails | Reproduce with the pinned requirements and strict MkDocs command; fix links or configuration first |
| Pages deployment rejected | Confirm Pages uses Actions and the environment allows the docs branch |
| New site returns 404 | Wait for the deployment job to finish, then check the project URL including `/attackiq-cli/` |
| Old content remains | Check the workflow's source commit and publication manifest; allow CDN propagation |
| Local change absent from site | Publish a newly reviewed docs snapshot; private source changes are not deployed automatically |

No cross-tool playbook impact: documentation organization, wording, hosting, and link validation
change documentation and its checks, not product workflows, CLI behavior, schemas, or examples.
