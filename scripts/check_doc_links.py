from __future__ import annotations

import argparse
import os
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

REPO_ROOT = Path(__file__).resolve().parents[1]
EXCLUDE_DIRS = {".git", ".venv", "__pycache__", ".ruff_cache"}

# Filenames that are referenced but intentionally outside this repo.
EXTERNAL_REFERENCES = {"SKILL.md"}


def repository_paths() -> list[Path]:
    """Walk once, pruning dependency and cache directories before descending."""
    paths = []
    for directory, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [name for name in dirs if name not in EXCLUDE_DIRS]
        paths.extend(
            Path(directory) / name for name in [*dirs, *files] if name not in EXCLUDE_DIRS
        )
    return paths


def iter_markdown_files() -> list[Path]:
    return [path for path in repository_paths() if path.suffix == ".md" and path.is_file()]


def resolve_reference(
    ref: str, *, paths_by_name: dict[str, list[Path]] | None = None
) -> tuple[bool, str | None]:
    if ref in EXTERNAL_REFERENCES:
        return True, None
    if "*" in ref:
        return True, None
    if ref.startswith("http://") or ref.startswith("https://"):
        return True, None
    if ref.startswith("/"):
        return True, None

    direct = (REPO_ROOT / ref).resolve()
    if direct.exists():
        return True, None

    name = Path(ref).name
    if name in EXTERNAL_REFERENCES:
        return True, None

    matches = paths_by_name.get(name, []) if paths_by_name is not None else [
        p for p in REPO_ROOT.rglob(name) if all(part not in EXCLUDE_DIRS for part in p.parts)
    ]
    if not matches:
        return False, "missing"

    if len(matches) == 1:
        return True, None

    preferred = [m for m in matches if "src" in m.parts]
    if len(preferred) == 1:
        return True, None

    return False, "ambiguous"


class SiteHTMLParser(HTMLParser):
    """Collect browser link targets and anchors without fetching any URLs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: set[str] = set()
        self.references: list[str] = []
        self.base_href: str = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        for name in ("id", "name") if tag == "a" else ("id",):
            value = attributes.get(name)
            if value:
                self.anchors.add(value)
        if tag == "base":
            self.base_href = attributes.get("href") or ""
        for name in (
            ("href", "src", "poster", "data") if tag == "object" else ("href", "src", "poster")
        ):
            value = attributes.get(name)
            if value is not None and value not in self.references:
                self.references.append(value)

    handle_startendtag = handle_starttag


def check_site(site_dir: Path, site_url: str) -> list[str]:
    """Validate rendered local pages, assets, and fragments under the project URL."""
    root = site_dir.resolve()
    pages = sorted(root.rglob("*.html"))
    if not root.is_dir() or not pages:
        return [f"{site_dir}: no rendered HTML pages found"]
    if not isinstance(site_url, str):
        raise ValueError("site URL must be a string")
    project = urlsplit(site_url)
    if (
        project.scheme not in {"http", "https"}
        or not project.netloc
        or project.query
        or project.fragment
        or project.username is not None
        or not project.path.endswith("/")
    ):
        raise ValueError("site URL must be an absolute HTTP(S) URL ending in /")
    project_port = project.port or (443 if project.scheme == "https" else 80)
    prefix = unquote(project.path)
    parsed: dict[Path, SiteHTMLParser] = {}
    for page in pages:
        parser = SiteHTMLParser()
        parser.feed(page.read_text(encoding="utf-8"))
        parser.close()
        parsed[page] = parser

    def validate(ref: str, base_url: str) -> str | None:
        try:
            if re.search(r"[\x00-\x1f\x7f\\]", ref) or re.search(r"%(?![0-9a-fA-F]{2})", ref):
                return "malformed URL reference"
            target = urlsplit(urljoin(base_url, ref))
            # Accessing port also rejects malformed numeric ports.
            target_port = target.port or (443 if target.scheme == "https" else 80)
            if (
                target.scheme not in {"http", "https"}
                or target.hostname != project.hostname
                or target_port != project_port
            ):
                return None
            path = unquote(target.path, errors="strict")
            if not path.startswith(prefix):
                return "outside project URL prefix"
            local = (root / path[len(prefix) :]).resolve()
            if not local.is_relative_to(root):
                return "path escapes rendered site"
            if local.is_dir():
                local /= "index.html"
            if not local.is_file():
                return "missing path"
            fragment = unquote(target.fragment, errors="strict")
            # Non-HTML fragments (e.g. SVG fonts and PDF views) have different semantics.
            if fragment and local.suffix.lower() == ".html":
                if local not in parsed:
                    parser = SiteHTMLParser()
                    parser.feed(local.read_text(encoding="utf-8"))
                    parsed[local] = parser
                # Browsers allow text-fragment directives after an ordinary anchor.
                anchor = fragment.split(":~:text=", 1)[0]
                if anchor and anchor not in parsed[local].anchors:
                    return "missing fragment"
        except (ValueError, OSError, UnicodeError):
            return "malformed or unreadable target"
        return None

    errors: list[str] = []
    for page in pages:
        page_url = urljoin(site_url, page.relative_to(root).as_posix())
        parser = parsed[page]
        try:
            base_url = urljoin(page_url, parser.base_href)
        except ValueError:
            errors.append(f"{page.relative_to(root)}: {parser.base_href!r}: malformed base URL")
            continue
        for ref in parser.references:
            reason = validate(ref, base_url)
            if reason:
                errors.append(f"{page.relative_to(root)}: {ref!r}: {reason}")
    # Stylesheets can introduce assets that are not referenced directly by HTML.
    for stylesheet in sorted(root.rglob("*.css")):
        base_url = urljoin(site_url, stylesheet.relative_to(root).as_posix())
        css = re.sub(r"/\*.*?\*/", "", stylesheet.read_text(encoding="utf-8"), flags=re.S)
        for match in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", css, re.I):
            ref = match.group(2).strip()
            reason = validate(ref, base_url)
            if reason:
                errors.append(f"{stylesheet.relative_to(root)}: {ref!r}: {reason}")
    return errors


def check_source_references() -> int:
    pattern = re.compile(r"`([^`]+\.(?:md|py|yaml))`")
    missing: list[str] = []
    ambiguous: list[str] = []
    paths = repository_paths()
    paths_by_name: dict[str, list[Path]] = {}
    for path in paths:
        paths_by_name.setdefault(path.name, []).append(path)

    for doc in paths:
        if doc.suffix != ".md" or not doc.is_file():
            continue
        text = doc.read_text()
        for ref in pattern.findall(text):
            ok, reason = resolve_reference(ref, paths_by_name=paths_by_name)
            if not ok and reason == "missing":
                missing.append(f"{doc.relative_to(REPO_ROOT)}: {ref}")
            elif not ok and reason == "ambiguous":
                ambiguous.append(f"{doc.relative_to(REPO_ROOT)}: {ref}")

    if missing:
        print("Missing referenced files:")
        for item in missing:
            print(f"- {item}")
    if ambiguous:
        print("Ambiguous references:")
        for item in ambiguous:
            print(f"- {item}")

    if missing or ambiguous:
        return 1

    print("All referenced files exist.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check source references or rendered site links.")
    parser.add_argument(
        "--site-dir", type=Path, help="Validate a built site instead of source refs."
    )
    parser.add_argument("--site-url", help="Override site_url from mkdocs.yml for rendered checks.")
    args = parser.parse_args(argv)
    if args.site_dir is None:
        if args.site_url:
            parser.error("--site-url requires --site-dir")
        return check_source_references()
    try:
        site_url = args.site_url
        if site_url is None:
            import yaml

            try:
                config = yaml.safe_load((REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
            except yaml.YAMLError as exc:
                raise ValueError("invalid MkDocs YAML configuration") from exc
            if not isinstance(config, dict):
                raise ValueError("MkDocs configuration must be a mapping")
            site_url = config["site_url"]
        errors = check_site(args.site_dir, site_url)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Rendered site check setup failed: {exc}")
        return 2
    if errors:
        print("Invalid rendered site references:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("All rendered local page, asset, and fragment references exist.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
