"""Pure qualification contracts; no extension, account, Cargo or payload decode."""
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
from types import MappingProxyType

import pytest

from tools.q121_runtime.fxnative165 import capture, context, run


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def test_context_has_only_owner_approved_paths_and_is_immutable():
    c = context.Context()
    assert c.lane == context.PHASE / "fx-native-qualification-01"
    assert c.roots == tuple(context.PHASE / "scratch" / ("fx-native-" + n) for n in ("cargo", "import", "pytest"))
    assert c.wheels == context.PHASE / "native-wheel-fx-v1"
    with pytest.raises(FrozenInstanceError):
        c.key = "other"
    with pytest.raises(ValueError, match="unregistered"):
        context.Context("carry-price-fee-v1")


def test_roster_has_no_arbitrary_shell_or_retry(monkeypatch):
    monkeypatch.setattr(run, "C", context.Context("fx-v1"))
    with pytest.raises(ValueError, match="unregistered"):
        run.command("cargo test online")
    for name in ("rust-engine", "rust-dependents"):
        argv = run.command(name)
        assert {"--offline", "--locked", "--test-threads=1"} <= set(argv)
    build = run.command("native-build")
    assert build[:4] == [context.PYTHON, "-m", "maturin", "build"]
    assert {"--offline", "--locked", "--release"} <= set(build)
    assert not set(build) & {"--features", "--all-features", "--no-default-features"}


def test_child_environment_scrubs_conflicting_context_and_keeps_one_thread(monkeypatch):
    for key in ("Q121_RISK_PRICE_QUALIFICATION", "QUANTBT_OLD", "RUSTUP_TOOLCHAIN", "CARGO_PROFILE_RELEASE_DEBUG", "PYTEST_PLUGINS", "PYTHONHOME"):
        monkeypatch.setenv(key, "untrusted")
    monkeypatch.setenv("RUSTFLAGS", "--cfg profiling")
    env = run.environment("pure")
    assert env[context.ENV] == context.CONTEXT.key
    for key in ("CARGO_BUILD_JOBS", "RUST_TEST_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        assert env[key] == "1"
    assert env["RUSTFLAGS"] == env["CARGO_ENCODED_RUSTFLAGS"] == env["RUSTDOCFLAGS"] == ""
    assert env["CARGO_NET_OFFLINE"] == "true"
    assert "Q121_RISK_PRICE_QUALIFICATION" not in env
    assert "RUSTUP_TOOLCHAIN" not in env and "CARGO_PROFILE_RELEASE_DEBUG" not in env
    assert "PYTEST_PLUGINS" not in env and "PYTHONHOME" not in env


def test_spent_charges_failures_and_blocks_new_work(tmp_path):
    for name, seconds, status in (("a", 2.5, "PASS"), ("b", 4.25, "FAIL_RETAINED")):
        put(tmp_path / "commands" / name / "entry.json", {})
        put(tmp_path / "commands" / name / "receipt.json", dict(wall_seconds=seconds, status=status))
    assert run.spent(tmp_path, permit_failure=True) == 6.75
    with pytest.raises(ValueError, match="prior failure"):
        run.spent(tmp_path)


def test_nonterminal_intent_is_not_a_fresh_budget(tmp_path):
    put(tmp_path / "commands/a/entry.json", {})
    with pytest.raises(ValueError, match="nonterminal"):
        run.spent(tmp_path)


def test_bad_source_seal_prevents_launch(tmp_path, monkeypatch):
    class Context:
        lane = tmp_path
        order = context.Context("fx-v1").order
    monkeypatch.setattr(run, "C", Context())
    put(tmp_path / "seal.json", {"pins": {"original": "sha"}})
    monkeypatch.setattr(run, "source_pins", lambda: {"changed": "sha"})
    with pytest.raises(ValueError, match="changed after seal"):
        run.verify_seal()


def test_predecessor_must_pass(tmp_path, monkeypatch):
    class Context:
        lane = tmp_path
        order = context.Context("fx-v1").order
    monkeypatch.setattr(run, "C", Context())
    with pytest.raises(ValueError, match="predecessor"):
        run.predecessors("rust-engine")
    put(tmp_path / "commands/pure/receipt.json", {"status": "FAIL_RETAINED"})
    with pytest.raises(ValueError, match="predecessor"):
        run.predecessors("rust-engine")
    put(tmp_path / "commands/pure/receipt.json", {"status": "PASS"})
    run.predecessors("rust-engine")


def test_call_output_is_saved_before_researcher_assertions(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, "CAPTURE_ROOT", tmp_path)
    monkeypatch.setenv("Q121_FX_CAPTURE_ROOT", str(tmp_path))
    assert capture.invoke("pure-fixture", lambda: {"amount": 89996}) == {"amount": 89996}
    assert json.loads((tmp_path / "call-000-result.json").read_text())["output"] == {"amount": 89996}
    assert (tmp_path / "call-000-intent.json").exists()


def test_call_failure_retains_partial_without_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, "CAPTURE_ROOT", tmp_path)
    monkeypatch.setenv("Q121_FX_CAPTURE_ROOT", str(tmp_path))
    def fail():
        error = ValueError("fixture failure")
        error.quantbt_financial_partial = {"committed_amount": 89996}
        raise error
    with pytest.raises(ValueError, match="fixture failure"):
        capture.invoke("pure-failure", fail)
    saved = json.loads((tmp_path / "call-000-result.json").read_text())
    assert saved["status"] == "RAISED" and saved["partial"] == {"committed_amount": 89996}


def test_new_calls_have_hard_cap_and_no_truncation(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, "CAPTURE_ROOT", tmp_path)
    monkeypatch.setenv("Q121_FX_CAPTURE_ROOT", str(tmp_path))
    for index in range(64):
        (tmp_path / f"call-{index:03d}-intent.json").write_text("{}")
    with pytest.raises(ValueError, match="CAP_EXHAUSTED"):
        capture.invoke("over-cap", lambda: pytest.fail("must not run"))
    assert len(list(tmp_path.glob("call-*-intent.json"))) == 64


def test_capture_preserves_immutable_mapping_values():
    assert capture.encode(MappingProxyType({"amount": 89996})) == {"amount": 89996}


def test_capture_cannot_redirect_counter_to_a_new_absolute_path(tmp_path, monkeypatch):
    monkeypatch.setenv("Q121_FX_CAPTURE_ROOT", str(tmp_path))
    with pytest.raises(ValueError, match="explicit immutable"):
        capture.directory()


def test_successor_context_cannot_launch_rust_or_build(monkeypatch):
    c = context.Context("fx-public-v2")
    monkeypatch.setattr(run, "C", c)
    assert c.target != context.Context("fx-v1").target
    assert c.wheels == context.Context("fx-v1").wheels
    assert c.scratch_cap == 512 * 1024**2 and len(c.roots) == 2
    assert c.order == ("pure", "collect", "stage", "identity", "fx", "regression", "architecture")
    assert run.command("collect")[-1] == "tools.q121_runtime.fxnative165.collect"
    for name in ("native-build", "rust-engine", "rust-dependents"):
        with pytest.raises(ValueError, match="unregistered"):
            run.command(name)
