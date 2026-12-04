"""Grant/identity and no-retry controls without native execution."""
import json
from pathlib import Path

import pytest

from tools.q121_runtime.controller_native.context import (
    Context, DEADLINE, ORDER, START, WITNESSES, available_seconds, spent,
)
from tools.q121_runtime.controller_native.run import prerequisites, rust_results
from tools.q121_runtime.controller_native.register import verify


def context(tmp_path):
    return Context(root=tmp_path.resolve())


def receipt(c, name, status="PASS", seconds=1):
    folder = c.lane / "commands" / name
    folder.mkdir(parents=True)
    (folder / "entry.json").write_text("{}")
    (folder / "receipt.json").write_text(json.dumps(dict(status=status, wall_seconds=seconds)))


def test_fixed_grant_clock_is_45_minutes():
    assert DEADLINE - START == 2700
    assert START == 1794661699


@pytest.mark.parametrize("name", ORDER)
def test_roster_has_no_financial_or_network_command(tmp_path, name):
    c = context(tmp_path)
    command = c.command(name)
    assert not any(item in command for item in ("develop", "install", "publish", "--all-features", "--features"))
    if name.startswith("rust-") or name == "native-build":
        assert "--offline" in command and "--locked" in command
    if name == "native-build":
        assert "--release" in command


def test_unknown_command_rejects_before_any_output(tmp_path):
    c = context(tmp_path)
    with pytest.raises(ValueError, match="unregistered command"):
        c.command("pilot")
    assert not c.lane.exists()


def test_generation_and_relative_root_fail_closed(tmp_path):
    with pytest.raises(ValueError, match="unregistered generation"):
        Context(root=tmp_path.resolve(), generation="successor")
    with pytest.raises(ValueError, match="canonical"):
        Context(root=Path("relative"))


def test_pending_intent_cannot_be_retried(tmp_path):
    c = context(tmp_path)
    folder = c.lane / "commands/pure"
    folder.mkdir(parents=True)
    (folder / "entry.json").write_text("{}")
    with pytest.raises(ValueError, match="nonterminal"):
        spent(c)


def test_failed_command_blocks_all_launches_but_permits_cleanup_debit(tmp_path):
    c = context(tmp_path)
    receipt(c, "pure", "FAIL_RETAINED", 4.5)
    with pytest.raises(ValueError, match="successor approval"):
        prerequisites(c, "toolchain")
    assert spent(c, permit_failure=True) == 34.5


def test_order_and_additive_cost_are_not_reset(tmp_path):
    c = context(tmp_path)
    with pytest.raises(ValueError, match="unqualified predecessor"):
        prerequisites(c, "rust-engine")
    receipt(c, "pure", seconds=2)
    receipt(c, "toolchain", seconds=3)
    prerequisites(c, "rust-engine")
    assert spent(c) == 35
    assert available_seconds(c, now=START) == 900
    assert available_seconds(c, now=DEADLINE - 65) == 5


def test_environment_strips_injected_flags_and_keeps_one_thread(tmp_path):
    c = context(tmp_path)
    inherited = dict(PATH="/usr/bin", CARGO_BUILD_JOBS="8", RUSTFLAGS="--cfg evil",
                     PYTHONPATH="/tmp/untrusted", LD_PRELOAD="evil", PYO3_PYTHON="other")
    env = c.environment("native-build", inherited)
    assert env["CARGO_NET_OFFLINE"] == "true"
    assert env["CARGO_BUILD_JOBS"] == "1" and env["RUSTFLAGS"] == ""
    assert env["PYTHONPATH"] == str(c.root) and "LD_PRELOAD" not in env
    assert env["PYO3_PYTHON"] == c.python and env["OMP_NUM_THREADS"] == "1"
    ffi = c.environment("rust-ffi", inherited)
    assert "libpython3.12.so.1.0" in ffi["RUSTFLAGS"]
    assert "CARGO_ENCODED_RUSTFLAGS" not in ffi
    assert c.environment("native-build", inherited)["RUSTFLAGS"] == ""


def test_staging_has_fresh_distinct_scratch_paths(tmp_path):
    c = context(tmp_path)
    assert len(set(c.roots)) == 4
    assert all(p.is_relative_to(c.lane / "scratch") for p in c.roots)
    assert not c.wheels.is_relative_to(c.lane / "scratch")
    assert str(c.roots[2]) in c.environment("surface", {})["PYTHONPATH"]


def test_all_nine_named_rust_witnesses_are_required_once():
    text = "\n".join(f"test module::{name} ... ok" for name in WITNESSES)
    text += "\ntest result: ok. 9 passed; 0 failed; 0 ignored;"
    assert rust_results(text, WITNESSES)["passed"] == 9
    with pytest.raises(ValueError, match="missing/duplicated"):
        rust_results(text.replace(WITNESSES[0], "other"), WITNESSES)
    with pytest.raises(ValueError, match="missing/duplicated"):
        rust_results(text + f"\ntest module::{WITNESSES[0]} ... ok", WITNESSES)
    with pytest.raises(ValueError, match="summaries missing"):
        rust_results("error: could not compile", WITNESSES)


def sealed_fixture(c):
    c.lane.mkdir(parents=True)
    source = c.root / "source.txt"
    source.write_text("locked")
    from tools.q121_runtime.qualify import digest
    grant = dict(started_at=START, deadline=DEADLINE, python_financial_calls_authorized=0)
    seal = dict(grant=grant, commands={name: c.command(name) for name in ORDER},
                pins={"source.txt": digest(source)}, absolute_pins={})
    (c.lane / "grant.json").write_text(json.dumps(grant))
    (c.lane / "seal.json").write_text(json.dumps(seal))
    return source, seal


def test_seal_rejects_source_mutation(tmp_path):
    c = context(tmp_path)
    source, _ = sealed_fixture(c)
    verify(c)
    source.write_text("changed")
    with pytest.raises(ValueError, match="SOURCE_PIN_CHANGED"):
        verify(c)


def test_seal_rejects_grant_and_command_mutation(tmp_path):
    c = context(tmp_path)
    _, seal = sealed_fixture(c)
    changed = {**seal["grant"], "deadline": DEADLINE + 1}
    (c.lane / "grant.json").write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="GRANT_OR_COMMAND_CHANGED"):
        verify(c)
    (c.lane / "grant.json").write_text(json.dumps(seal["grant"]))
    seal["commands"]["native-build"].append("--all-features")
    (c.lane / "seal.json").write_text(json.dumps(seal))
    with pytest.raises(ValueError, match="GRANT_OR_COMMAND_CHANGED"):
        verify(c)
