"""Source-only native owner admission; Rust fixture execution is a later gate."""
from hashlib import sha256
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from tools.q121_runtime import legacy167_target_lane as lane


PREIMAGE_COMMIT = "daa02af5d3c83479c4d3040df580d4198d21a178"


def test_only_registered_source_and_offline_rust_commands_no_python_finance_or_wheel():
    context = lane.Context()
    assert context.order == ("pure", "architecture", "rust-owners", "rust-regression", "verify-rust")
    for name in context.order:
        command = context.command(name)
        assert command and not any(value in {"maturin", "build", "stage", "surface", "study"} for value in command)
        if name.startswith("rust-"):
            assert command[1] == "test" and "--offline" in command and "--locked" in command
            assert command[-2:] == ["--", "--test-threads=1"]
            assert "--lib" in command and context.rss_limit(name) == 2 * 1024**3
        else:
            assert context.rss_limit(name) == 512 * 1024**2
    for name in ("native-build", "rust-ffi", "control", "stage", "remaining"):
        with pytest.raises(ValueError): context.command(name)


def test_compiler_environment_keeps_one_thread_offline_local_scratch_and_no_debug_symbols():
    context = lane.Context()
    env = context.environment("rust-owners", {})
    assert env["CARGO_BUILD_JOBS"] == env["OMP_NUM_THREADS"] == "1"
    assert env["CARGO_INCREMENTAL"] == "0" and env["CARGO_NET_OFFLINE"] == "true"
    assert env["CARGO_PROFILE_DEV_DEBUG"] == env["CARGO_PROFILE_TEST_DEBUG"] == "0"
    assert Path(env["CARGO_TARGET_DIR"]).is_relative_to(context.lane / "scratch")
    assert env["RUSTFLAGS"] == "" and env["CARGO_ENCODED_RUSTFLAGS"] == ""


def test_preimages_match_original_source_and_are_not_cleanup_scratch():
    context = lane.Context()
    assert lane.PREIMAGES.is_relative_to(context.lane.parent)
    assert not lane.PREIMAGES.is_relative_to(context.lane)
    for name, (original, expected) in lane.SOURCE.items():
        path = lane.PREIMAGES / name
        assert not path.is_symlink()
        if path.exists():
            raw = path.read_bytes()
        else:
            raw = subprocess.check_output(
                ["git", "show", f"{PREIMAGE_COMMIT}:{original}"], cwd=lane.ROOT,
            )
        assert sha256(raw).hexdigest() == expected
        assert all(not path.is_relative_to(root) for root in context.roots)


def test_named_owner_witness_roster_requires_both_new_modules_and_unique_nonignored_names():
    rows = lane.rust_witnesses()
    assert set(rows) == set(lane.WITNESS_FILES)
    names = [name for group in rows.values() for name in group]
    assert names and len(names) == len(set(names))
    for file, values in rows.items():
        assert len(values) >= 5
        assert all(value.startswith(lane.WITNESS_FILES[file]) for value in values)
    assert lane.TEST_IMPORTS == ("tests/q12116/__init__.py",)
    assert all((lane.ROOT / name).is_file() for name in lane.TEST_IMPORTS)


def test_all_admitted_crates_and_exact_scratch_caps_are_discoverable():
    context = lane.Context()
    owners = context.command("rust-owners")
    regression = context.command("rust-regression")
    assert [owners[i + 1] for i, value in enumerate(owners) if value == "-p"] == ["quantbt-domain", "quantbt-execution"]
    assert [regression[i + 1] for i, value in enumerate(regression) if value == "-p"] == [
        "quantbt-engine", "quantbt-strategy-ir", "quantbt-batch", "quantbt-portfolio", "quantbt-package"]


def test_source_per_command_and_cumulative_limits_are_enforced_without_resetting_rust_budget(tmp_path, monkeypatch):
    context = SimpleNamespace(lane=tmp_path)
    monkeypatch.setattr(lane, "spent", lambda _: 200)
    monkeypatch.setattr(lane, "verify", lambda _: {"deadline": 3000})
    monkeypatch.setattr(lane.time, "time", lambda: 1000)
    assert lane.available(context, "rust-owners") == 900
    for name in ("pure", "architecture", "verify-rust"):
        assert lane.available(context, name) == 180
    folder = tmp_path / "commands" / "pure"
    folder.mkdir(parents=True)
    lane.q.save(folder / "receipt.json", {"wall_seconds": 580})
    assert lane.available(context, "verify-rust") == -10
    assert lane.available(context, "rust-regression") == 900
    monkeypatch.setattr(lane, "spent", lambda _: 1765)
    assert lane.available(context, "rust-regression") == 5


@pytest.mark.parametrize("mutation", ["none", "hash", "status", "exit", "source", "command", "symlink"])
def test_rust_log_verifier_authenticates_both_receipted_executions(tmp_path, mutation):
    context = SimpleNamespace(lane=tmp_path, command=lane.Context().command)
    for name in ("rust-owners", "rust-regression"):
        folder = tmp_path / "commands" / name
        folder.mkdir(parents=True)
        log = folder / "command.log"
        log.write_text("test result: ok. 1 passed; 0 failed; 0 ignored;\n")
        receipt = dict(status="PASS", exit_code=0, source_unchanged=True,
            command=context.command(name), log_sha256=lane.q.digest(log))
        if name == "rust-regression":
            if mutation == "hash": log.write_text("modified successful-looking log")
            elif mutation == "status": receipt["status"] = "FAIL_RETAINED"
            elif mutation == "exit": receipt["exit_code"] = 1
            elif mutation == "source": receipt["source_unchanged"] = False
            elif mutation == "command": receipt["command"] = context.command("rust-owners")
            elif mutation == "symlink":
                log.rename(folder / "other.log")
                log.symlink_to(folder / "other.log")
        lane.q.save(folder / "receipt.json", receipt)
    if mutation == "none":
        assert set(lane.rust_logs(context)) == {"rust-owners", "rust-regression"}
    else:
        with pytest.raises(ValueError, match="unchanged successful receipted logs"):
            lane.rust_logs(context)
