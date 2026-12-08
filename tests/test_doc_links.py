import importlib.util
from pathlib import Path

import pytest
import yaml  # type: ignore[import-untyped]

_SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts/check_doc_links.py"
_SCRIPT_SPEC = importlib.util.spec_from_file_location("check_doc_links", _SCRIPT_PATH)
assert _SCRIPT_SPEC is not None
assert _SCRIPT_SPEC.loader is not None
check_doc_links = importlib.util.module_from_spec(_SCRIPT_SPEC)
_SCRIPT_SPEC.loader.exec_module(check_doc_links)

SITE_URL = "https://docs.example.test/project/"


@pytest.mark.parametrize(
    "ref,expected",
    [
        ("docs/unique.py", (True, None)),
        ("unique.py", (True, None)),
        ("duplicate.py", (False, "ambiguous")),
        ("preferred.py", (True, None)),
        ("missing.py", (False, "missing")),
        ("SKILL.md", (True, None)),
    ],
)
def test_source_index_preserves_reference_resolution(tmp_path, monkeypatch, ref, expected):
    for relative in (
        "docs/unique.py", "docs/duplicate.py", "tests/duplicate.py",
        "docs/preferred.py", "src/preferred.py",
    ):
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    monkeypatch.setattr(check_doc_links, "REPO_ROOT", tmp_path)
    index: dict[str, list[Path]] = {}
    for path in check_doc_links.repository_paths():
        index.setdefault(path.name, []).append(path)
    assert check_doc_links.resolve_reference(ref) == expected
    assert check_doc_links.resolve_reference(ref, paths_by_name=index) == expected


def test_source_check_walks_once_and_prunes_excluded_directories(tmp_path, monkeypatch):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/guide.md").write_text("`helper.py` `helper.py`", encoding="utf-8")
    (tmp_path / "docs/helper.py").touch()
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv/helper.py").touch()
    (tmp_path / ".venv/ignored.md").write_text("`missing.py`", encoding="utf-8")
    monkeypatch.setattr(check_doc_links, "REPO_ROOT", tmp_path)
    walk = check_doc_links.os.walk
    visited = []

    def counted_walk(root):
        for entry in walk(root):
            visited.append(Path(entry[0]))
            yield entry

    monkeypatch.setattr(check_doc_links.os, "walk", counted_walk)
    assert check_doc_links.check_source_references() == 0
    assert visited == [tmp_path, tmp_path / "docs"]


def test_source_check_reports_missing_and_ambiguous_references(tmp_path, monkeypatch, capsys):
    (tmp_path / "docs").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "docs/guide.md").write_text("`missing.py` `duplicate.py`", encoding="utf-8")
    (tmp_path / "docs/duplicate.py").touch()
    (tmp_path / "tests/duplicate.py").touch()
    monkeypatch.setattr(check_doc_links, "REPO_ROOT", tmp_path)

    assert check_doc_links.check_source_references() == 1
    output = capsys.readouterr().out
    assert "Missing referenced files:\n- docs/guide.md: missing.py" in output
    assert "Ambiguous references:\n- docs/guide.md: duplicate.py" in output


@pytest.fixture
def site(tmp_path: Path) -> Path:
    (tmp_path / "guide").mkdir()
    (tmp_path / "guide/index.html").write_text('<h1 id="intro">Guide</h1><a name="legacy"></a>')
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/image.png").write_bytes(b"synthetic image")
    return tmp_path


@pytest.mark.parametrize(
    "target",
    [
        "guide/#intro",
        "guide/index.html#legacy",
        "guide/?view=full#%69ntro",
        "#home",
        "?view=full",
        "",
        "/project/guide/#intro",
        SITE_URL + "guide/#intro",
        "https://DOCS.example.test:443/project/guide/#intro",
        "//docs.example.test/project/guide/#intro",
        "https://other.example.test/missing/#missing",
        "mailto:operator@example.test",
        "data:image/png;base64,AA==",
        "guide/#intro:~:text=Guide",
    ],
)
def test_valid_references(site: Path, target: str) -> None:
    (site / "index.html").write_text(
        f'<h1 id="home">Home</h1><a href="{target}">Link</a>'
        '<img src="assets/image.png"><a href="guide/#intro">Again</a>'
    )
    (site / "guide/index.html").write_text(
        (site / "guide/index.html").read_text() + '<a href="../#home">Home</a>'
    )
    assert check_doc_links.check_site(site, SITE_URL) == []


@pytest.mark.parametrize(
    "markup,target,reason",
    [
        ('<a href="missing/">Link</a>', "missing/", "missing path"),
        ('<img src="assets/missing.png">', "assets/missing.png", "missing path"),
        ('<a href="guide/#absent">Link</a>', "guide/#absent", "missing fragment"),
        ('<a href="/project/guide/#absent">Link</a>', "/project/guide/#absent", "missing fragment"),
        ('<a href="/guide/">Link</a>', "/guide/", "outside project URL prefix"),
        ('<a href="%2e%2e/private">Link</a>', "%2e%2e/private", "path escapes"),
        ('<a href="guide/%zz">Link</a>', "guide/%zz", "malformed"),
        ('<a href="https://[invalid/">Link</a>', "https://[invalid/", "malformed"),
        ('<a href="https://docs.example.test:bad/project/">Link</a>', ":bad", "malformed"),
        ('<a href="guide/\\bad">Link</a>', "bad", "malformed"),
        ('<base href="https://[invalid/">', "https://[invalid/", "malformed"),
    ],
)
def test_invalid_references_identify_source_and_target(
    site: Path, markup: str, target: str, reason: str
) -> None:
    (site / "index.html").write_text(markup)
    errors = check_doc_links.check_site(site, SITE_URL)
    assert len(errors) == 1
    assert errors[0].startswith("index.html:")
    assert target in errors[0]
    assert reason in errors[0]


def test_css_assets(site: Path) -> None:
    (site / "index.html").write_text('<link href="assets/style.css" rel="stylesheet">')
    (site / "assets/icons.svg").write_text('<svg><symbol id="icon"/></svg>')
    css = site / "assets/style.css"
    css.write_text("a {background: url('image.png')} b {mask: url(icons.svg#icon)}")
    assert check_doc_links.check_site(site, SITE_URL) == []
    css.write_text("a {mask: url(missing.svg)} b {background: url(missing.png)}")
    errors = check_doc_links.check_site(site, SITE_URL)
    assert len(errors) == 2
    assert all(error.startswith("assets/style.css:") for error in errors)


def test_empty_site_fails(tmp_path: Path) -> None:
    assert "no rendered HTML" in check_doc_links.check_site(tmp_path, SITE_URL)[0]


def test_original_invocation_still_checks_source(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(check_doc_links, "check_source_references", lambda: 7)
    assert check_doc_links.main([]) == 7


def test_cli_uses_configured_project_prefix(site: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (site / "index.html").write_text('<a href="/project/guide/#intro">Guide</a>')
    (site / "mkdocs.yml").write_text(f"site_url: {SITE_URL}\n")
    monkeypatch.setattr(check_doc_links, "REPO_ROOT", site)
    assert check_doc_links.main(["--site-dir", str(site)]) == 0


def test_cli_returns_failure_for_invalid_site(site: Path) -> None:
    (site / "index.html").write_text('<a href="missing/">Link</a>')
    assert check_doc_links.main(["--site-dir", str(site), "--site-url", SITE_URL]) == 1


def test_cli_rejects_invalid_site_url(site: Path) -> None:
    assert check_doc_links.main(["--site-dir", str(site), "--site-url", "relative/"]) == 2


@pytest.mark.parametrize("config", ["site_url: [", "[]", "site_url: null", "site_name: Docs"])
def test_cli_rejects_malformed_configuration(
    site: Path, monkeypatch: pytest.MonkeyPatch, config: str
) -> None:
    (site / "index.html").write_text("<h1>Home</h1>")
    (site / "mkdocs.yml").write_text(config)
    monkeypatch.setattr(check_doc_links, "REPO_ROOT", site)
    assert check_doc_links.main(["--site-dir", str(site)]) == 2


def test_documentation_workflow_validates_each_snapshot_before_upload() -> None:
    root = _SCRIPT_PATH.parents[1]
    workflow = yaml.safe_load((root / ".github/workflows/docs.yml").read_text())
    # PyYAML's YAML 1.1 loader interprets the Actions key "on" as boolean true.
    triggers = workflow.get("on", workflow.get(True))
    assert triggers["push"] == {"branches": ["docs-site"]}
    assert "scripts/check_doc_links.py" in triggers["pull_request"]["paths"]
    steps = workflow["jobs"]["build"]["steps"]
    commands = [step.get("run", "") for step in steps]
    build = commands.index("python -m mkdocs build --strict --site-dir site")
    validate = commands.index("python scripts/check_doc_links.py --site-dir site")
    upload = next(
        i
        for i, step in enumerate(steps)
        if "actions/upload-pages-artifact@" in step.get("uses", "")
    )
    assert build < validate < upload
