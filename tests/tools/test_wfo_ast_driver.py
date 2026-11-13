"""Pure runner controls; no financial or native imports/executions."""
import json

import pytest

from tools.q121_runtime import wfo_ast_driver as driver


def receipt(root, kind, status="PASS"):
    path = root / kind
    path.mkdir()
    (path / "receipt.json").write_text(json.dumps(dict(status=status, seconds=.1)))


def test_collect_accepts_empty_command_history(tmp_path):
    assert driver.prerequisites(tmp_path, "collect") == []


@pytest.mark.parametrize("kind", ["pure", "analyze", "architecture", "guards", "final_architecture"])
def test_missing_prerequisite_is_blocked(tmp_path, kind):
    with pytest.raises(ValueError, match="MISSING_PREREQUISITE_PASS"):
        driver.prerequisites(tmp_path, kind)


def test_pure_requires_passed_collection(tmp_path):
    receipt(tmp_path, "collect")
    assert len(driver.prerequisites(tmp_path, "pure")) == 1


def test_intent_without_receipt_blocks_later_work(tmp_path):
    path = tmp_path / "collect"
    path.mkdir()
    (path / "intent.json").write_text("{}")
    with pytest.raises(ValueError, match="INCOMPLETE_PRIOR_COMMAND"):
        driver.prerequisites(tmp_path, "pure")


def test_any_prior_failure_blocks_work(tmp_path):
    receipt(tmp_path, "collect", "FAIL_RETAINED")
    with pytest.raises(ValueError, match="FIRST_NEW_FAILURE_STOP"):
        driver.prerequisites(tmp_path, "pure")


def test_postcheck_converts_pin_exception_to_retained_error(monkeypatch):
    def broken():
        raise ValueError("UNRELATED_SOURCE_CHANGED")
    monkeypatch.setattr(driver, "pins", broken)
    assert "UNRELATED_SOURCE_CHANGED" in driver.postcheck({})


def test_postcheck_retains_changed_and_matching_pin_states(monkeypatch):
    monkeypatch.setattr(driver, "pins", lambda: {"source": "new"})
    assert driver.postcheck({"source": "old"}) == "SOURCE_CHANGED_DURING_COMMAND"
    assert driver.postcheck({"source": "new"}) is None
