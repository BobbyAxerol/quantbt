"""Exact Rust source/transport roster checks, without importing the extension."""
import hashlib
from pathlib import Path
from types import SimpleNamespace
import json
import subprocess

import pytest

from tools.q121_runtime import legacy167_transport_lane as lane
from tools.q121_runtime import controller_error_ingress as source


PREIMAGE_COMMIT = "142cbe8a6428b8ba951afc6bf9ae021660e36f80"


def historical_source(name):
    original, expected = lane.SOURCE[name]
    path = lane.PREIMAGES / name
    assert not path.is_symlink()
    if path.exists():
        raw = path.read_bytes()
    else:
        raw = subprocess.check_output(
            ["git", "show", f"{PREIMAGE_COMMIT}:{original}"], cwd=lane.ROOT,
        )
    assert hashlib.sha256(raw).hexdigest() == expected
    return raw.decode("utf-8")


def tokens(path):
    return source.rust._tokens(path.read_text())


def impl_body(path, name):
    values = tokens(path)
    found = []
    for i, token in enumerate(values[:-1]):
        if token.text == "impl" and values[i + 1].text == name:
            opening = next(j for j in range(i + 2, len(values)) if values[j].text == "{")
            _, end = source.rust._arguments(values, opening)
            found.append(values[opening + 1:end])
    assert len(found) == 1
    return found[0]


def test_offline_ffi_only_registration_and_test_binary_linkage():
    context = lane.Context()
    assert context.order == ("pure", "architecture", "rust-ffi", "verify-rust")
    command = context.compile_command()
    assert command[1:4] == ["rustc", "--offline", "--locked"]
    assert "--tests" in command and "--profile" in command and "test" in command
    assert command[-3:] == ["--", "-C", "link-arg=" + str(lane.LIBPYTHON)]
    assert context.command("rust-ffi")[-2:] == ["worker", "rust-ffi"]
    env = context.environment("rust-ffi", {})
    assert env["CARGO_BUILD_JOBS"] == env["RUST_TEST_THREADS"] == env["OMP_NUM_THREADS"] == "1"
    assert env["CARGO_PROFILE_TEST_DEBUG"] == env["CARGO_PROFILE_DEV_DEBUG"] == "0"
    assert env["CARGO_NET_OFFLINE"] == "true" and env["CARGO_INCREMENTAL"] == "0"
    assert env["RUSTFLAGS"] == env["CARGO_ENCODED_RUSTFLAGS"] == ""
    assert env["PYTHONPYCACHEPREFIX"] == str(context.roots[2] / "pycache")
    assert Path(env["CARGO_TARGET_DIR"]) == context.roots[1]
    for name in ("native-build", "stage", "surface", "remaining", "control", "study"):
        with pytest.raises(ValueError): context.command(name)


def test_preimages_and_import_roster_are_exact_and_outside_cleanup():
    context = lane.Context()
    for name in lane.SOURCE:
        path = lane.PREIMAGES / name
        historical_source(name)
        assert all(not path.is_relative_to(root) for root in context.roots)
    assert lane.TEST_IMPORTS == ("tests/q12116/__init__.py",)
    assert all((lane.ROOT / name).is_file() for name in lane.TEST_IMPORTS)


@pytest.mark.parametrize("name", ["score_columns", "as_dict", "row_from_score", "row_from_intrabar", "errors"])
def test_existing_score_and_dictionary_adaptation_bodies_are_unchanged(name):
    old = source.rust._tokens(historical_source("prepared_evaluation.rs"))
    current = tokens(lane.ROOT / "rust/native_event/src/prepared_evaluation.rs")
    assert source._canon(source._body(current, name)) == source._canon(source._body(old, name))
    if name == "score_columns":
        body = source._canon(source._body(current, name))
        assert body.count("PyArray1") == 10


def assert_direct(path, cls, method, adapter, route):
    owner = impl_body(path, cls)
    assert source._contains(owner, "#[pyo3(signature = (*, work_capture=None))] fn " + method)
    expected = """
        let request = self.inner.clone();
        execution_work_capture::run_direct(
            py, work_capture.as_deref(),
            || {
                execution_work_capture::WorkIdentity::direct(
                    self.inner.fingerprint_hex(),
                    quantbt_domain::execution_work::ExecutionWorkRouteV1::ROUTE,
                )
            },
            move |probe| match probe {
                Some(probe) => request.execute_observed(probe),
                None => request.execute(),
            },
            |result| ADAPTER(py, result),
        )
    """.replace("ROUTE", route).replace("ADAPTER", adapter)
    assert source._canon(source._body(owner, method)) == source._canon(source.rust._tokens(expected))


@pytest.mark.parametrize("cls,method,adapter,route", [
    ("NativeTargetExecutionRequestCore", "execute_typed", "direct_target_typed_output", "DirectTarget"),
    ("NativeTargetExecutionRequestCore", "execute", "direct_target_output_payload", "DirectTarget"),
    ("NativeSharedPortfolioTargetRequestCore", "execute", "shared_portfolio_target_output_payload", "SharedPortfolioTarget"),
])
def test_three_direct_methods_share_capture_delegate_and_keep_native_execution_exclusive(cls, method, adapter, route):
    assert_direct(lane.ROOT / "rust/native_event/src/lib.rs", cls, method, adapter, route)


@pytest.mark.parametrize("before,after", [
    ("work_capture.as_deref()", "None"),
    ("#[pyo3(signature = (*, work_capture=None))]", ""),
    ("direct_target_typed_output(py, result)", "direct_target_output_payload(py, result)"),
])
def test_direct_source_proof_rejects_disabled_capture_missing_signature_or_wrong_adapter(tmp_path, before, after):
    text = (lane.ROOT / "rust/native_event/src/lib.rs").read_text()
    owner, marker, target = text.partition("impl NativeTargetExecutionRequestCore {")
    assert marker
    signature = "    #[pyo3(signature = (*, work_capture=None))]\n    fn execute_typed("
    prefix, marker, remainder = target.partition(signature)
    assert marker
    body, close, suffix = remainder.partition("\n    }\n")
    method = signature + body + close
    assert close and method.count(before) == 1
    path = tmp_path / "source.rs"
    path.write_text(owner + "impl NativeTargetExecutionRequestCore {" + prefix + method.replace(before, after, 1) + suffix)
    with pytest.raises(AssertionError):
        assert_direct(path, "NativeTargetExecutionRequestCore", "execute_typed", "direct_target_typed_output", "DirectTarget")


def test_lexer_source_proof_rejects_missing_or_duplicate_impls_and_ignores_comments(tmp_path):
    path = tmp_path / "source.rs"
    path.write_text("// impl Owner { fn execute() {} }\nimpl Owner { fn execute() { actual(); } }")
    assert source._canon(source._body(impl_body(path, "Owner"), "execute")) == ("actual", "(", ")", ";")
    with pytest.raises(AssertionError): impl_body(path, "Other")
    path.write_text(path.read_text() + "\nimpl Owner { fn other() {} }")
    with pytest.raises(AssertionError): impl_body(path, "Owner")


def test_named_witnesses_are_nonignored_and_cover_both_new_test_modules():
    rows = lane.rust_witnesses()
    assert set(rows) == set(lane.WITNESS_FILES)
    flat = [name for names in rows.values() for name in names]
    assert len(flat) == len(set(flat))
    assert all(len(names) >= 5 for names in rows.values())


@pytest.mark.parametrize("mutation", ["none", "hash", "status", "exit", "source", "command", "symlink"])
def test_ffi_receipt_authentication_fails_closed(tmp_path, mutation):
    context = SimpleNamespace(lane=tmp_path, command=lane.Context().command)
    folder = tmp_path / "commands/rust-ffi"
    folder.mkdir(parents=True)
    log = folder / "command.log"
    log.write_text("test result: ok. 1 passed; 0 failed; 0 ignored;\n")
    receipt = dict(status="PASS", exit_code=0, source_unchanged=True,
        command=context.command("rust-ffi"), log_sha256=lane.q.digest(log))
    if mutation == "hash": log.write_text("modified successful-looking log")
    elif mutation == "status": receipt["status"] = "FAIL_RETAINED"
    elif mutation == "exit": receipt["exit_code"] = 1
    elif mutation == "source": receipt["source_unchanged"] = False
    elif mutation == "command": receipt["command"] = ["other"]
    elif mutation == "symlink":
        log.rename(folder / "other.log")
        log.symlink_to(folder / "other.log")
    lane.q.save(folder / "receipt.json", receipt)
    if mutation == "none": assert "1 passed" in lane.authenticated_ffi_log(context)
    else:
        with pytest.raises(ValueError, match="unchanged successful receipted FFI log"):
            lane.authenticated_ffi_log(context)


@pytest.mark.parametrize("invalid", ["none", "missing-files", "dependency-version"])
def test_installed_python_dependency_manifest_closes_active_requirements(tmp_path, monkeypatch, invalid):
    manifests = {}
    for name in ("numpy", "pytest", "dep"):
        path = tmp_path / (name + ".py")
        path.write_text("# retained dependency fixture\n")
        manifests[name] = SimpleNamespace(version="2.0", files=(Path(path.name),),
            locate_file=lambda entry: tmp_path / entry, requires=[])
    manifests["pytest"].requires = ["dep>=1", "inactive>=1; python_version<'0'"]
    if invalid == "missing-files": manifests["pytest"].files = None
    if invalid == "dependency-version": manifests["dep"].version = "0.5"
    monkeypatch.setattr(lane, "distribution", lambda name: manifests[name])
    if invalid != "none":
        with pytest.raises(ValueError, match="file manifest|declared requirement"): lane.python_dependencies()
    else:
        data = lane.python_dependencies()
        assert set(data["versions"]) == {"numpy", "pytest", "dep"}
        assert data["pins"] == {str(tmp_path / (name + ".py")): lane.q.digest(tmp_path / (name + ".py")) for name in manifests}


@pytest.mark.parametrize("invalid", ["none", "duplicate", "not-test", "foreign-source", "outside", "not-executable", "symlink"])
def test_cargo_test_artifact_qualification_rejects_unbound_executables(tmp_path, invalid):
    scratch = tmp_path / "ffi"
    scratch.mkdir()
    binary = scratch / "native-unit"
    binary.write_text("synthetic never-executed metadata fixture")
    binary.chmod(0o700)
    row = dict(reason="compiler-artifact", target=dict(name="_quantbt_native", src_path=str(lane.ROOT / "rust/native_event/src/lib.rs")),
        profile=dict(test=True), executable=str(binary))
    if invalid == "not-test": row["profile"]["test"] = False
    elif invalid == "foreign-source": row["target"]["src_path"] = "foreign.rs"
    elif invalid == "outside": row["executable"] = str(tmp_path / "outside")
    elif invalid == "not-executable": binary.chmod(0o600)
    elif invalid == "symlink":
        binary.rename(scratch / "target")
        binary.symlink_to(scratch / "target")
    context = SimpleNamespace(roots=(None, scratch))
    transcript = json.dumps(row) + "\n"
    if invalid == "duplicate": transcript *= 2
    if invalid == "none": assert lane.test_artifact(context, transcript)[1] == binary
    else:
        with pytest.raises(ValueError, match="one Cargo-authenticated|origin differs"):
            lane.test_artifact(context, transcript)
