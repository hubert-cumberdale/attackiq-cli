from pathlib import Path

import pytest
from scenario_course.canary import MARKER, run_canary


def test_exact_evidence_and_repeatable_cleanup(tmp_path):
    for _ in range(2):
        result = run_canary("lesson", parent=tmp_path)
        assert result.matched
        assert result.bytes_written == len(MARKER)
        assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("label", ["../escape", "", "UPPER", "x" * 33, None, 123])
def test_invalid_label_creates_nothing(tmp_path, label):
    with pytest.raises(ValueError):
        run_canary(label, parent=tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_cleanup_after_read_failure(tmp_path, monkeypatch):
    def fail(_path):
        raise OSError("synthetic read failure")

    monkeypatch.setattr(Path, "read_bytes", fail)
    with pytest.raises(OSError):
        run_canary("lesson", parent=tmp_path)
    assert list(tmp_path.iterdir()) == []
