"""Focused controller schema and actual cumulative-scratch boundary controls."""
import ast
import inspect
from pathlib import Path

import pytest

from tools.q121_runtime import runtime_cold as c


def test_seal_status_matches_unchanged_installed_worker():
    tree = ast.parse(inspect.getsource(c.seal))
    statuses = [k.value.value for call in ast.walk(tree) if isinstance(call, ast.Call)
                for k in call.keywords if k.arg == "status" and isinstance(k.value, ast.Constant)]
    assert "SEALED_NOT_EXECUTED" in statuses
    source = (c.a.ROOT / "tools/q121_runtime/runtime_installed.py").read_text()
    assert 'entry["status"] == "SEALED_NOT_EXECUTED"' in source


def test_all_held_scratch_is_in_live_guard(monkeypatch):
    monkeypatch.setattr(c, "original_resources", lambda **kw: dict(scratch_bytes=100,
        combined_successor_retained_bytes=0))
    monkeypatch.setattr(c.d, "SCRATCH", Path("/new/current/scratch"))
    amounts = {c.a.PHASE / "scratch/runtime-actual-03": 200,
               c.a.PHASE / "scratch/runtime-actual-04": 300}
    monkeypatch.setattr(c.d, "scratch_allocated", lambda p: amounts.get(p, 0))
    result = c.resources()
    assert result["predecessor_scratch_bytes"] == 500 and result["scratch_bytes"] == 600


def test_old_scratch_cannot_bypass_unchanged_cap(monkeypatch):
    monkeypatch.setattr(c, "original_resources", lambda **kw: dict(scratch_bytes=1,
        combined_successor_retained_bytes=0))
    monkeypatch.setattr(c.d, "SCRATCH", Path("/new/current/scratch"))
    monkeypatch.setattr(c.d, "scratch_allocated", lambda p:
        512 * 1024**2 if p == c.a.PHASE / "scratch/runtime-actual-03" else 0)
    with pytest.raises(Exception, match="COLD_COMBINED_SCRATCH"):
        c.resources()


def test_cleanup_includes_all_predecessor_scratch():
    source = inspect.getsource(c.seal)
    assert 'scratch/runtime-actual-03' in source and 'scratch/runtime-actual-04' in source
    assert 'str(d.SCRATCH)' in source
