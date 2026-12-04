"""The V2 grant counts failures and refuses nonterminal predecessors."""
import json

import pytest

from tools.q121_runtime import observation164_qualify as guard


def record(root, name, seconds, status="PASS"):
    path = root / ("observation-v2-" + name)
    path.mkdir()
    (path / "entry.json").write_text("{}")
    if seconds is not None:
        (path / "receipt.json").write_text(json.dumps(dict(wall_seconds=seconds, status=status)))


def test_remaining_budget_counts_pass_fail_and_never_borrows_old_pilot_grant(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "LANE", tmp_path)
    record(tmp_path, "first", 400)
    record(tmp_path, "failed", 600, "FAIL_RETAINED")
    other = tmp_path / "pilot-sessions"
    other.mkdir()
    (other / "receipt.json").write_text('{"wall_seconds": 1}')
    assert guard.remaining_seconds() == 800
    record(tmp_path, "last", 800)
    assert guard.remaining_seconds() == 0


def test_nonterminal_predecessor_blocks_instead_of_assuming_zero_cost(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "LANE", tmp_path)
    record(tmp_path, "interrupted", None)
    with pytest.raises(ValueError, match="nonterminal previous owner"):
        guard.remaining_seconds()
