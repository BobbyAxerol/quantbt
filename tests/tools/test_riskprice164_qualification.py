"""Pure qualification-owner tests; no native or financial execution."""
from contextlib import contextmanager
import json
from types import SimpleNamespace

import pytest

from tools.q121_runtime import dust164_candidate as artifact
from tools.q121_runtime.riskprice164 import run
from tools.q121_runtime.riskprice164 import cleanup


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def test_additive_budget_includes_failed_commands(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "LANE", tmp_path)
    for name, seconds, status in [("a", 2.5, "FAIL_RETAINED"), ("b", 3.5, "PASS")]:
        put(tmp_path/f"commands/{name}/entry.json", {})
        put(tmp_path/f"commands/{name}/receipt.json", dict(wall_seconds=seconds, status=status))
    assert run.spent() == 6.0
    put(tmp_path/"commands/c/entry.json", {})
    with pytest.raises(ValueError, match="nonterminal"):
        run.spent()


def test_identical_pin_manifests_share_storage_but_keep_command_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "LANE", tmp_path)
    a, b = tmp_path/"a.json", tmp_path/"b.json"
    run.pin_set(a, {"source": "sha"})
    run.pin_set(b, {"source": "sha"})
    assert a.read_bytes() == b.read_bytes()
    assert a.stat().st_ino == b.stat().st_ino
    with pytest.raises(FileExistsError):
        run.pin_set(a, {"source": "sha"})


def test_forecast_is_required_before_retained_limit_is_reached(monkeypatch):
    monkeypatch.setattr(run.os, "statvfs", lambda _: SimpleNamespace(f_bavail=10*1024**3, f_frsize=1, f_favail=100000))
    monkeypatch.setattr(run.q, "scratch_bytes", lambda _: 0)
    monkeypatch.setattr(run.q, "retained_bytes", lambda _: 128*1024**2-100)
    assert run.resources(forecast=100)["retained_bytes"] == 128*1024**2-100
    with pytest.raises(ValueError, match="admission"):
        run.resources(forecast=101)


def test_explicit_successor_wheel_directory_cannot_reuse_old_build_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(artifact, "ROOT", tmp_path)
    monkeypatch.setattr(artifact, "WHEELS", tmp_path/"old")
    monkeypatch.setattr(artifact.q, "pins", lambda **_: {"rust/a.rs": "source"})
    folder = tmp_path/"build"
    put(folder/"rust-pins.json", {"rust/a.rs": "source"})
    value = dict(status="PASS", source_unchanged=True,
        rust_pins_sha256=artifact.q.digest(folder/"rust-pins.json"),
        command=[run.PYTHON, "-m", "maturin", "build", "--offline", "--locked", "--release",
                 "--manifest-path", "rust/native_event/Cargo.toml", "--interpreter", run.PYTHON, "--out", "successor"])
    put(folder/"receipt.json", value)
    assert artifact.build_identity(folder/"receipt.json", wheel_directory=tmp_path/"successor") == value
    with pytest.raises(ValueError, match="build/source"):
        artifact.build_identity(folder/"receipt.json")


def test_explicit_staging_context_rejects_missing_member_without_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(artifact, "ROOT", tmp_path)
    monkeypatch.setattr(artifact, "build_identity", lambda *_, **__: None)
    wheel = tmp_path/"new.whl"
    wheel.write_bytes(b"custody fixture, not a native wheel")
    receipt = tmp_path/"successor.json"
    put(receipt, dict(build_receipt="build/receipt.json", wheel="new.whl",
        wheel_sha256=artifact.q.digest(wheel), files={"_quantbt_native/a.so": "missing"}))
    with pytest.raises(ValueError, match="no installed fallback"):
        artifact.verify_candidate(receipt_path=receipt, target=tmp_path/"new-target", wheel_directory=tmp_path/"new-wheels")


@pytest.mark.parametrize("sealed,changed", [(False, False), (True, False), (True, True)])
def test_strict_successor_build_seals_exact_output_bytes(tmp_path, monkeypatch, sealed, changed):
    monkeypatch.setattr(artifact, "ROOT", tmp_path)
    monkeypatch.setattr(artifact.q, "pins", lambda **_: {"rust/a.rs": "source"})
    folder, wheels = tmp_path/"build", tmp_path/"successor"
    wheels.mkdir()
    wheel = wheels/"candidate.whl"
    wheel.write_bytes(b"original output, not a native wheel")
    put(folder/"rust-pins.json", {"rust/a.rs": "source"})
    value = dict(status="PASS", source_unchanged=True,
        rust_pins_sha256=artifact.q.digest(folder/"rust-pins.json"),
        command=[run.PYTHON, "-m", "maturin", "build", "--offline", "--locked", "--release",
                 "--manifest-path", "rust/native_event/Cargo.toml", "--interpreter", run.PYTHON, "--out", "successor"])
    if sealed:
        value["output_wheels"] = {"successor/candidate.whl":artifact.q.digest(wheel)}
    put(folder/"receipt.json", value)
    if changed:
        wheel.write_bytes(b"substituted output")
    if sealed and not changed:
        assert artifact.build_identity(folder/"receipt.json", wheel_directory=wheels, require_output_seal=True) == value
    else:
        with pytest.raises(ValueError, match="sealed build output"):
            artifact.build_identity(folder/"receipt.json", wheel_directory=wheels, require_output_seal=True)


def test_launch_error_returns_failure_for_terminal_receipt(tmp_path, monkeypatch):
    def failed_launch(*_, **__):
        raise FileNotFoundError("missing executable")
    monkeypatch.setattr(run.subprocess, "Popen", failed_launch)
    result = run.run_child(["missing"], {}, 3, tmp_path, 1)
    assert result["exit_code"] is None
    assert result["stop_reason"] == "LAUNCH_OR_EXECUTION_ERROR:FileNotFoundError"
    assert (tmp_path/"command.log").exists()


def test_terminal_source_verifier_exception_cannot_produce_pass(monkeypatch):
    def invalid_pins(**_):
        raise ValueError("source changed")
    monkeypatch.setattr(run, "pins", invalid_pins)
    monkeypatch.setattr(run, "resources", lambda: {})
    unchanged, reason, outputs, final = run.terminal_checks({})
    assert not unchanged and reason == "TERMINAL_CUSTODY:ValueError"
    assert outputs == {} and final == {}


def test_terminal_resource_burst_cannot_produce_pass(monkeypatch):
    monkeypatch.setattr(run, "pins", lambda **_: {})
    def burst():
        raise ValueError("retained cap exceeded at process exit")
    monkeypatch.setattr(run, "resources", burst)
    unchanged, reason, _outputs, final = run.terminal_checks({})
    assert unchanged and reason == "FINAL_RESOURCE_GUARD:ValueError"
    assert final is None


def cleanup_fixture(tmp_path, monkeypatch):
    parent, lane = tmp_path/"phase", tmp_path/"phase/lane"
    roots = tuple(parent/"scratch"/n for n in ("cargo", "import", "pytest"))
    lane.mkdir(parents=True)
    for root in roots:
        root.mkdir(parents=True)
        (root/"reproducible").write_text("temporary")
    @contextmanager
    def owner(*_, **__):
        yield {}
    for name, value in dict(ROOT=tmp_path, PARENT=parent, LANE=lane, ROOTS=roots,
            CANDIDATE=parent/"absent.json", runtime_owner=owner,
            host_owners=lambda _: (10, []), spent=lambda:0.0,
            pin_set=put).items():
        monkeypatch.setattr(cleanup, name, value)
    monkeypatch.setattr(cleanup.subprocess, "run", lambda *_, **__: None)
    monkeypatch.setattr(cleanup.subprocess, "check_output", lambda *_, **__: b"")
    monkeypatch.setattr(cleanup.q, "retained_bytes", lambda _: 0)
    return lane, roots


def test_cleanup_failed_preflight_keeps_all_scratch_and_terminal_receipt(tmp_path, monkeypatch):
    lane, roots = cleanup_fixture(tmp_path, monkeypatch)
    def incomplete_budget():
        raise ValueError("nonterminal command")
    monkeypatch.setattr(cleanup, "spent", incomplete_budget)
    assert cleanup.main() == 1
    receipt = json.loads((lane/"cleanup/receipt.json").read_text())
    assert receipt["status"] == "FAIL_RETAINED" and receipt["cleanup_error"] == "ValueError"
    assert receipt["attempted_paths"] == receipt["removed_paths"] == []
    assert all((root/"reproducible").exists() for root in roots)


def test_cleanup_partial_failure_records_exact_attempted_and_removed_paths(tmp_path, monkeypatch):
    lane, roots = cleanup_fixture(tmp_path, monkeypatch)
    original = cleanup.shutil.rmtree
    def interrupted(root):
        if root == roots[1]:
            raise OSError("simulated interruption")
        original(root)
    monkeypatch.setattr(cleanup.shutil, "rmtree", interrupted)
    assert cleanup.main() == 1
    receipt = json.loads((lane/"cleanup/receipt.json").read_text())
    assert receipt["cleanup_error"] == "OSError"
    assert receipt["attempted_paths"] == ["phase/scratch/cargo", "phase/scratch/import"]
    assert receipt["removed_paths"] == ["phase/scratch/cargo"]
    assert not roots[0].exists() and roots[1].exists() and roots[2].exists()
