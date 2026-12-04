"""Pure final-grant tests: no endpoint, native or account import."""
import json
from pathlib import Path

import pytest

from tools.q121_runtime.final164 import control as c


def test_exact_current_authority_and_old_custody():
    entry=c.entry()
    assert entry["maximum_account_attempts"]==160
    assert len(entry["original_intents"])==63
    assert entry["next_phase"] is False
    assert c.WHEEL_SHA=="b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b"


def test_resource_forecast_cannot_hide_unbounded_retention():
    with pytest.raises(ValueError,match="resource admission"):
        c.resources(forecast=128*1024**2)


def test_missing_gate_cannot_admit_an_account():
    with pytest.raises(ValueError,match="gate missing"):
        c.require_gate("unexecuted-and-not-authorized")


def test_stage_inventory_is_exact_and_account_free():
    from tools.q121_runtime.pilot164.artifact import verified_members
    candidate,members,count,pins=verified_members(owner=c)
    assert count==6 and pins==303
    assert candidate["wheel_sha256"]==c.WHEEL_SHA
    assert sum(len(raw) for raw in members.values())<32*1024**2


def test_no_old_account_is_in_the_new_ledger():
    old=json.loads(c.ENTRY.read_text())["original_intents"]
    assert all(not (c.ROOT/n).is_relative_to(c.LANE) for n in old)


def test_entry_pins_every_new_assertion_file():
    data=c.entry()
    for path in (c.ROOT/"tests/final_q121164").glob("*.py"):
        assert str(path.relative_to(c.ROOT)) in data["source_pins"]


@pytest.mark.parametrize("args",(
    ["tests/test_not_admitted.py"], ["--pyargs=private_alpha"], ["-k=shortcut"],
    ["tests/tools/test_final164_control.py","--basetemp=/tmp/unregistered"],
    ["tests/tools/test_final164_control.py","--junitxml=/tmp/unregistered.xml"],
))
def test_unadmitted_pytest_paths_and_switches_are_rejected(args):
    with pytest.raises(ValueError):
        c.validate_args("pure",args,"pure-01")


def test_explicit_pure_output_paths_are_bounded():
    assert c.validate_args("pure",["tests/tools/test_final164_control.py",
        "--basetemp="+str(c.SCRATCH/"pure-01"),
        "--junitxml="+str(c.LANE/"commands/pure-01/junit.xml")],"pure-01")==[
            "tests/tools/test_final164_control.py"]


def test_probe_cannot_be_used_to_run_a_test():
    with pytest.raises(ValueError):
        c.validate_args("probe",["tests/tools/test_final164_control.py"],"probe-01")
