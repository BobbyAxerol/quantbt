"""Finite successor checks; no native, process launch or original source edits."""
import json

import pytest

from tools.q121_runtime.packet_native.context import Context
from tools.q121_runtime.packet_native.successor import FAILED, OLD, NEW, fixture_delta, unit_reuse


def test_fixture_delta_is_exact_and_cannot_change_runtime_or_other_assertions():
    before = b"start\n"+OLD+b"\nend"
    fixture_delta(before,before.replace(OLD,NEW))
    for after in (before,before.replace(OLD,NEW)+b"changed",before.replace(OLD,b"assert true")):
        with pytest.raises(ValueError,match="only approved"):
            fixture_delta(before,after)


def test_reuse_needs_every_original_pass_and_the_exact_failed_node():
    rows = [f"test module::n{i} ... ok" for i in range(476)]
    log = "\n".join((*rows,f"test {FAILED} ... FAILED","test result: FAILED. 476 passed; 1 failed; 0 ignored;"))
    assert len(unit_reuse(log)) == 476
    for value in (log.replace("module::n0 ... ok","module::n1 ... ok"),log.replace(FAILED,"other"),""):
        with pytest.raises(ValueError,match="exact retained"):
            unit_reuse(value)


def test_successor_uses_same_grant_and_targets_but_separate_receipts(tmp_path):
    old = Context(tmp_path)
    value = Context(tmp_path,generation="fixture-successor")
    assert value.grant_path == old.grant_path
    assert value.roots == old.roots and value.wheels == old.wheels
    assert value.lane != old.lane
    assert "toolchain" not in value.order and "rust-integrations" in value.order
    with pytest.raises(ValueError,match="unregistered"):
        value.command("toolchain")


def test_skip_roster_applies_only_to_library_not_unexecuted_integration_targets(tmp_path):
    value = Context(tmp_path,generation="fixture-successor")
    value.lane.mkdir(parents=True)
    (value.lane/"reuse.json").write_text(json.dumps(dict(
        passed_unit_nodes=[f"module::n{i}" for i in range(476)],integration_targets=["case_a","case_b"])))
    unit = value.command("rust-engine")
    integration = value.command("rust-integrations")
    assert "--lib" in unit and unit.count("--skip") == 476
    assert "--skip" not in integration and "--lib" not in integration
    assert integration.count("--test") == 2


def test_unregistered_generation_cannot_reuse_any_old_receipt(tmp_path):
    with pytest.raises(ValueError,match="generation"):
        Context(tmp_path,generation="retry-anything")
