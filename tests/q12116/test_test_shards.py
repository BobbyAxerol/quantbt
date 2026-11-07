"""Partial case receipts cannot justify dropping unexecuted test identities."""
import importlib.util
from pathlib import Path
import pytest


def load(monkeypatch):
    runtime = Path(__file__).resolve().parents[2] / "tools/q121_runtime"
    monkeypatch.syspath_prepend(str(runtime))
    spec = importlib.util.spec_from_file_location("_resume16_unit", runtime / "resume16_tests.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_resume_preserves_order_budget_and_completed_cases(monkeypatch):
    m = load(monkeypatch)
    assert m.remaining_shards(["a", "b", "c", "d"], {"b"}, 2) == [["a", "c"], ["d"]]
    assert m.remaining_shards(["a"], {"a"}) == []


@pytest.mark.parametrize("ordered,completed", [(["a", "a"], set()), (["a"], {"foreign"})])
def test_unknown_or_duplicate_ids_never_disappear(monkeypatch, ordered, completed):
    with pytest.raises(ValueError, match="duplicate/foreign"):
        load(monkeypatch).remaining_shards(ordered, completed)
