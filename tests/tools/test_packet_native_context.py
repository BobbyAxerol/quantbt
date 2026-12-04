"""Pure Packet A guards; no real child/native/financial command is launched."""
from dataclasses import FrozenInstanceError
import json
from pathlib import Path

import pytest

from tools.q121_runtime import dust164_candidate as candidate
from tools.q121_runtime.packet_native import context as config
from tools.q121_runtime.packet_native.context import Context, LIBPYTHON, ORDER, available_seconds, resources, spent
from tools.q121_runtime.packet_native.run import prerequisites, rust_results
from tools.q121_runtime.packet_native.register import verify


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value))


@pytest.fixture
def context(tmp_path):
    value = Context(tmp_path)
    put(value.lane/"grant.json",dict(owner_approved=True,started_at=1794604170,
        deadline=1794606870,command_seconds=1800,metadata_allowance_seconds=30,
        python_financial_calls_authorized=0))
    return value


def test_context_is_frozen_and_paths_are_one_registered_namespace(context):
    with pytest.raises(FrozenInstanceError):
        context.root = Path("/tmp")
    assert len(context.roots) == 4 and len(set(context.roots)) == 4
    assert all(path.is_relative_to(context.phase/"scratch") for path in context.roots)
    assert context.wheels.name == "native-wheel-packet-a-v1"
    assert context.lane.name == "packet-a-native-qualification-01"
    assert context.python == str(context.root/".venv/bin/python")


def test_relative_root_rejected():
    with pytest.raises(ValueError,match="canonical"):
        Context(Path("relative"))


@pytest.mark.parametrize("name",["reset","retry","finance","pilot","cargo-check","publish"])
def test_unregistered_command_or_environment_never_launches(context,name):
    with pytest.raises(ValueError,match="unregistered"):
        context.command(name)
    with pytest.raises(ValueError,match="unregistered"):
        context.environment(name,{})


def test_command_roster_is_offline_default_one_thread_without_study(context):
    assert len(ORDER) == len(set(ORDER)) == 9
    for name in ("rust-engine","rust-dependents","rust-ffi"):
        argv = context.command(name)
        assert "--offline" in argv and "--locked" in argv and argv[-1] == "--test-threads=1"
        assert not set(argv)&{"--features","--all-features","--no-default-features"}
    argv = context.command("rust-dependents")
    assert argv.count("-p") == 6
    build = context.command("native-build")
    assert build[:4] == [context.python,"-m","maturin","build"]
    assert build[build.index("--interpreter")+1] == context.python
    assert build[-1] == str(context.wheels.relative_to(context.root))


def test_ffi_link_and_target_never_enter_release_environment(context):
    inherited = dict(PATH="/usr/bin",RUSTFLAGS="unsafe",CARGO_ENCODED_RUSTFLAGS="unsafe",
        CARGO_BUILD_JOBS="99",PYO3_PYTHON="wrong",PYTEST_ADDOPTS="--override",
        PYTHONPATH="old-native",LD_PRELOAD="bad")
    ffi = context.environment("rust-ffi",inherited)
    release = context.environment("native-build",ffi)
    assert ffi["RUSTFLAGS"] == "-C link-arg="+str(LIBPYTHON)
    assert "CARGO_ENCODED_RUSTFLAGS" not in ffi
    assert ffi["CARGO_TARGET_DIR"] == str(context.roots[1])
    assert release["CARGO_TARGET_DIR"] == str(context.roots[0])
    assert release["RUSTFLAGS"] == release["CARGO_ENCODED_RUSTFLAGS"] == ""
    assert release["PYO3_PYTHON"] == context.python
    assert release["CARGO_BUILD_JOBS"] == release["RUST_TEST_THREADS"] == "1"
    assert release["CARGO_NET_OFFLINE"] == "true"
    assert "PYTEST_ADDOPTS" not in release and "LD_PRELOAD" not in release
    assert release["PYTHONPATH"] == str(context.root)


def test_surface_import_roots_put_staged_native_before_source_and_tools(context):
    value = context.environment("surface",{})
    assert value["PYTHONPATH"].split(":") == [str(context.roots[2]),str(context.root/"src"),str(context.root)]


@pytest.mark.parametrize("field,value",[("owner_approved",False),("started_at",0),("deadline",1794606871),
    ("command_seconds",1801),("python_financial_calls_authorized",1)])
def test_expired_or_different_grant_cannot_be_inferred(context,field,value):
    path = context.lane/"grant.json"
    grant = json.loads(path.read_text()); grant[field] = value
    path.write_text(json.dumps(grant))
    with pytest.raises(ValueError,match="grant mismatch"):
        context.grant()


def test_budget_preserves_failed_cost_and_never_retries_nonterminal(context):
    folder = context.lane/"commands/pure"
    put(folder/"entry.json",{})
    with pytest.raises(ValueError,match="nonterminal"):
        spent(context)
    put(folder/"receipt.json",dict(status="FAIL_RETAINED",wall_seconds=7.25))
    assert spent(context,permit_failure=True) == 37.25
    with pytest.raises(ValueError,match="successor"):
        spent(context)
    with pytest.raises(ValueError,match="successor"):
        prerequisites(context,"toolchain")


def test_predecessors_and_remaining_time_have_hard_exit_reserve(context):
    with pytest.raises(ValueError,match="predecessor"):
        prerequisites(context,"toolchain")
    assert available_seconds(context,now=1794606860) == -50
    assert available_seconds(context,now=1794604170) == 900
    put(context.lane/"commands/pure/entry.json",{})
    put(context.lane/"commands/pure/receipt.json",dict(status="PASS",wall_seconds=900))
    assert available_seconds(context,now=1794604170) == 810
    prerequisites(context,"toolchain")


def test_source_hash_guard_rejects_changed_or_missing_content(context):
    path = context.root/"source.py"
    path.write_text("frozen")
    put(context.lane/"seal.json",dict(pins={"source.py":candidate.q.digest(path)},
        grant_sha256=candidate.q.digest(context.lane/"grant.json")))
    assert verify(context)["pins"]
    path.write_text("changed")
    with pytest.raises(ValueError,match="SEALED_INPUT_CHANGED"):
        verify(context)
    path.unlink()
    with pytest.raises(ValueError,match="SEALED_INPUT_CHANGED"):
        verify(context)


def test_aggregate_scratch_cap_is_not_a_per_target_allowance(context,monkeypatch):
    monkeypatch.setattr(config.q,"scratch_bytes",lambda path:2*1024**3 if path in context.roots else 0)
    with pytest.raises(ValueError,match="RESOURCE_GUARD"):
        resources(context)


def test_rust_result_parser_needs_actual_named_success_once():
    log = "test module::witness ... ok\ntest result: ok. 2 passed; 0 failed; 0 ignored;\n"
    assert rust_results(log,("witness",))["passed"] == 2
    for value in ("",log.replace("witness","other"),log+"test other::witness ... ok\n"):
        with pytest.raises(ValueError):
            rust_results(value,("witness",))


def test_shared_stage_build_identity_accepts_only_explicit_matching_interpreter(tmp_path,monkeypatch):
    monkeypatch.setattr(candidate,"ROOT",tmp_path)
    monkeypatch.setattr(candidate.q,"pins",lambda **kwargs:{"rust/a.rs":"frozen"})
    folder = tmp_path/"build"
    put(folder/"rust-pins.json",{"rust/a.rs":"frozen"})
    python = "/registered/interpreter"
    put(folder/"receipt.json",dict(status="PASS",source_unchanged=True,
        rust_pins_sha256=candidate.q.digest(folder/"rust-pins.json"),
        command=[python,"-m","maturin","build","--offline","--locked","--release",
            "--manifest-path","rust/native_event/Cargo.toml","--interpreter",python,"--out","wheels"]))
    assert candidate.build_identity(folder/"receipt.json",wheel_directory=tmp_path/"wheels",python=python)
    with pytest.raises(ValueError,match="build/source"):
        candidate.build_identity(folder/"receipt.json",wheel_directory=tmp_path/"wheels",python="wrong")
