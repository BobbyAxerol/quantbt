"""Hash/path/phase and financial denials without native or library execution."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.q121_runtime.controller_native.bootstrap import BootstrapGuard, FinanceGuard
from tools.q121_runtime.controller_native.successor import Context, ORDER, START, DEADLINE
from tools.q121_runtime.qualify import digest


def library(tmp_path):
    path = tmp_path / "libllvmlite.so"
    path.write_bytes(b"synthetic-no-executable-code")
    return path.resolve()


def test_only_exact_hash_library_during_bootstrap(tmp_path):
    path = library(tmp_path)
    guard = BootstrapGuard(path, digest(path))
    guard.audit("ctypes.dlopen", (str(path),))
    assert guard.loads == [dict(path=str(path), sha256=digest(path))]
    assert not guard.denied
    guard.close()
    with pytest.raises(RuntimeError, match="IO_DENIED"):
        guard.audit("ctypes.dlopen", (str(path),))


@pytest.mark.parametrize("kind", ("other", "relative", "alias", "bytes", "hash_mutation"))
def test_no_path_or_hash_bypass(tmp_path, kind):
    path = library(tmp_path)
    guard = BootstrapGuard(path, digest(path))
    choices = dict(other=str(path.with_name("other.so")), relative=path.name,
                   alias=str(path.parent / "sub" / ".." / path.name), bytes=bytes(str(path), "utf8"))
    if kind == "hash_mutation":
        path.write_bytes(b"mutated")
    arg = str(path) if kind == "hash_mutation" else choices[kind]
    with pytest.raises(RuntimeError, match="IO_DENIED"):
        guard.audit("ctypes.dlopen", (arg,))
    assert not guard.loads


def test_wrong_initial_hash_or_relative_library_rejected(tmp_path):
    path = library(tmp_path)
    with pytest.raises(ValueError, match="LIBRARY_IDENTITY"):
        BootstrapGuard(path, "0" * 64)
    with pytest.raises(ValueError, match="LIBRARY_IDENTITY"):
        BootstrapGuard(Path("relative.so"), "0" * 64)


@pytest.mark.parametrize("event", ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system", "os.posix_spawn"))
@pytest.mark.parametrize("closed", (False, True))
def test_network_and_process_forbidden_in_both_phases(tmp_path, event, closed):
    path = library(tmp_path)
    guard = BootstrapGuard(path, digest(path))
    if closed:
        guard.close()
    with pytest.raises(RuntimeError, match="IO_DENIED"):
        guard.audit(event, ())


@pytest.mark.parametrize("name", ("run_financial_account_v1", "from_financial_request", "run_financial_replay"))
@pytest.mark.parametrize("kind", ("call", "c_call"))
def test_finance_cannot_execute_during_bootstrap_or_metadata(name, kind):
    guard = FinanceGuard()
    frame = SimpleNamespace(f_code=SimpleNamespace(co_name=name))
    with pytest.raises(RuntimeError, match="FINANCIAL_CALL_NOT_AUTHORIZED"):
        guard.profile(frame, kind, SimpleNamespace(__name__=name))
    assert guard.denied == [name]


def test_successor_cannot_build_run_rust_or_finance():
    context = Context()
    assert ORDER == ("pure", "stage", "surface", "architecture")
    assert DEADLINE - START == 1200
    for name in ("native-build", "rust-engine", "rust-ffi", "pilot", "remaining"):
        with pytest.raises(ValueError, match="unregistered successor"):
            context.command(name)
    assert context.lane != context.prior
    assert context.wheels == context.prior / "wheels"


def test_none_handle_does_not_admit_a_named_library(tmp_path):
    path = library(tmp_path)
    guard = BootstrapGuard(path, digest(path))
    guard.close()
    guard.audit("ctypes.dlopen", (None,))
    assert not guard.loads and not guard.denied
