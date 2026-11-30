"""The worked examples must stay copyable as their reusable sources evolve."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT.parents[1] / "docs/playbooks/scenario-development"


@pytest.mark.parametrize(
    "chapter,source",
    [
        ("local-canary.md", "scenario_course/canary.py"),
        ("local-canary.md", "tests/test_canary.py"),
        ("bounded-http.md", "scenario_course/bounded_http.py"),
        ("bounded-http.md", "scenario_course/fixture.py"),
        ("bounded-http.md", "tests/test_http.py"),
        ("multi-phase.md", "scenario_course/multiphase.py"),
        ("multi-phase.md", "tests/test_multiphase.py"),
        ("packaging.md", "wizard/main_single.py"),
        ("packaging.md", "wizard/single_phase.py"),
        ("packaging.md", "wizard/main_multi.py"),
        ("packaging.md", "wizard/multi_phase.py"),
    ],
)
def test_complete_source_matches_course(chapter, source):
    code = (ROOT / source).read_text().rstrip()
    assert f"```python\n{code}\n```" in (DOCS / chapter).read_text()
