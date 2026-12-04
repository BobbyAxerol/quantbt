"""Instrumentation unit fixtures; no real subprocess, native import or account."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import pytest

from tools.q121_runtime import packet_a_source as source


@pytest.mark.parametrize("name", ["_quantbt_native", "_quantbt_native.extra", "quantbt_native", "optuna"])
def test_import_boundary_is_fail_sticky_per_guard_instance(name):
    guard = source.NoNative()
    with pytest.raises(RuntimeError,match="IMPORT_DENIED"):
        guard.find_spec(name)
    assert guard.denied == [name]


def test_cold_dependency_names_and_source_modules_are_not_runtime_imports():
    guard = source.NoNative()
    for name in ("numpy","pandas","quantbt.core.order_business"):
        assert guard.find_spec(name) is None
    assert guard.denied == []


def test_source_roster_and_deadline_are_fixed_and_runtime_not_admitted():
    assert datetime.fromtimestamp(source.DEADLINE,timezone.utc).isoformat() == "2026-11-13T19:54:01+00:00"
    assert type(source.TESTS) is tuple and len(source.TESTS) == len(set(source.TESTS)) == 6
    assert all(Path(name).name.startswith("test_") and name.endswith(".py") for name in source.TESTS)
    assert source.SCRATCH == source.LANE/"scratch"
    assert source.LANE.is_relative_to(source.ROOT/".maturin")


@pytest.mark.parametrize("failure_at", ["owner","resources","launch"])
def test_prelaunch_failures_keep_intent_receipt_and_cost_without_a_worker(monkeypatch,tmp_path,failure_at):
    lane = tmp_path/"synthetic-lane"
    scratch = lane/"scratch"
    monkeypatch.setattr(source,"LANE",lane)
    monkeypatch.setattr(source,"SCRATCH",scratch)
    monkeypatch.setattr(source,"DEADLINE",time.time()+3600)
    monkeypatch.setattr(source,"verify",lambda:None)
    called = []

    @contextmanager
    def owner(*args,**kwargs):
        called.append("owner")
        if failure_at == "owner":
            raise RuntimeError("synthetic owner failure")
        yield {"lock_fd":99}

    def resources():
        called.append("resources")
        if failure_at == "resources":
            raise RuntimeError("synthetic resources failure")

    def launch(*args,**kwargs):
        called.append("launch")
        raise RuntimeError("synthetic launch failure")

    monkeypatch.setattr(source,"runtime_owner",owner)
    monkeypatch.setattr(source,"resources",resources)
    monkeypatch.setattr(source.subprocess,"Popen",launch)
    result = source.command("pure")
    assert result["returncode"] == -1
    assert "synthetic " + failure_at + " failure" in result["guard_failure"]
    assert result["elapsed_seconds"] >= 0
    assert result["prior_debit_seconds"] == 30
    assert json.loads((lane/"commands/pure/receipt.json").read_text()) == result
    assert (lane/"commands/pure/intent.json").is_file()
    assert called.count("launch") == (1 if failure_at == "launch" else 0)
    with pytest.raises(RuntimeError,match="NO_AUTOMATIC_RETRY"):
        source.command("architecture")
