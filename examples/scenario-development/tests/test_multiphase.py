from pathlib import Path

import pytest
from scenario_course.canary import MARKER
from scenario_course.multiphase import run_multiphase, run_step


def test_all_steps_and_cleanup(tmp_path):
    result = run_multiphase("lesson", len(MARKER), parent=tmp_path)
    assert result.successful
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("label,size", [("../bad", 18), ("lesson", True), ("lesson", 0)])
def test_invalid_preflight_skips_dependent_work(tmp_path, label, size):
    result = run_multiphase(label, size, parent=tmp_path)
    assert vars(result) == {
        "preflight": "failed",
        "action": "skipped",
        "evidence": "skipped",
        "cleanup": "ok",
    }
    assert not result.successful
    assert list(tmp_path.iterdir()) == []


def test_partial_success_is_failure_and_still_cleans(tmp_path):
    result = run_multiphase("lesson", len(MARKER) - 1, parent=tmp_path)
    assert result.action == "ok"
    assert result.evidence == "failed"
    assert result.cleanup == "ok"
    assert not result.successful
    assert list(tmp_path.iterdir()) == []


def test_action_failure_still_cleans(tmp_path, monkeypatch):
    def fail(_path, _data):
        raise OSError("synthetic write failure")

    monkeypatch.setattr(Path, "write_bytes", fail)
    result = run_multiphase("lesson", len(MARKER), parent=tmp_path)
    assert result.action == "failed"
    assert result.evidence == "skipped"
    assert result.cleanup == "ok"
    assert list(tmp_path.iterdir()) == []


def test_unexpected_exception_propagates_after_cleanup(tmp_path):
    calls = []

    def runner(name, operation):
        calls.append(name)
        if name == "evidence":
            raise RuntimeError("synthetic unexpected failure")
        return run_step(name, operation)

    with pytest.raises(RuntimeError):
        run_multiphase("lesson", len(MARKER), parent=tmp_path, runner=runner)
    assert calls == ["preflight", "action", "evidence", "cleanup"]
    assert list(tmp_path.iterdir()) == []


def test_cleanup_failure_prevents_success(tmp_path):
    def runner(name, operation):
        successful = run_step(name, operation)
        return successful and name != "cleanup"

    result = run_multiphase("lesson", len(MARKER), parent=tmp_path, runner=runner)
    assert result.cleanup == "failed"
    assert not result.successful
    assert list(tmp_path.iterdir()) == []
