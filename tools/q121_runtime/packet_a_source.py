"""Packet A source-only qualification; no native loading, finance or builds."""
from __future__ import annotations

import hashlib
import importlib.abc
import json
import os
from pathlib import Path
import runpy
import shutil
import signal
import subprocess
import sys
import time
from types import ModuleType

from .owner import runtime_owner
from .qualify import owned_rss, retained_bytes, scratch_bytes

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16-5/attempt-001/packet-a-source-01"
SCRATCH = LANE / "scratch"
DEADLINE = 1794599641  # 2026-11-13 19:54:01 UTC, never reset.
PRIOR_COMMAND_SECONDS = 0.0
TESTS = (
    "tests/test_order_business_contract.py",
    "tests/test_order_protective_expiry_contract.py",
    "tests/test_order_report_frontier_contract.py",
    "tests/test_q121_financial_transport_contract.py",
    "tests/test_q121_recorded_contract.py",
    "tests/test_packet_a_source_guard.py",
)
PROTECTED = (
    "docs/upgrades/q121-16-5/parent_package_expected_traces.json",
    "upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md",
    ".maturin/q121-16-8/attempt-001/runtime-actual-05/entry.json",
    ".maturin/q121-16-5/attempt-001/native-wheel-fx-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl",
    ".maturin/q121-16-8/attempt-001/night-n05-03/artifacts-core/quantbt_engine-1.2.1-py3-none-any.whl",
    ".maturin/q121-16-8/attempt-001/night-n05-03/artifacts-core/quantbt_engine-1.2.1.tar.gz",
    ".maturin/q121-16-8/attempt-001/night-n05-03/artifacts-sdist-wheel/quantbt_engine-1.2.1-py3-none-any.whl",
    ".maturin/q121-16-8/attempt-001/night-n05-03/core-artifacts.json",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def resources():
    info = os.statvfs(ROOT)
    free = info.f_bavail * info.f_frsize
    available = next(int(row.split()[1])*1024 for row in Path("/proc/meminfo").read_text().splitlines()
                     if row.startswith("MemAvailable:"))
    if (free < 5*1024**3 + 96*1024**2 or info.f_favail < 10000
            or available < 512*1024**2 or scratch_bytes(SCRATCH) > 64*1024**2
            or retained_bytes(LANE) > 32*1024**2):
        raise RuntimeError("PACKET_A_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=free, free_inodes=info.f_favail, ram_available_bytes=available)


def verify():
    entry = json.loads((LANE / "entry.json").read_bytes())
    changed = [name for name, expected in entry["pins"].items()
               if not (ROOT/name).is_file() or digest(ROOT/name) != expected]
    if changed:
        raise RuntimeError("PACKET_A_SEALED_SOURCE_CHANGED: " + repr(changed))
    return entry


def seal():
    if LANE.exists():
        raise RuntimeError("PACKET_A_ENTRY_EXISTS_NO_OVERWRITE")
    if subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT).returncode:
        raise RuntimeError("PACKET_A_LANE_MUST_BE_IGNORED")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", *TESTS, "tools/q121_runtime/packet_a_source.py",
        "tools/q121_runtime/owner.py", "tools/q121_runtime/qualify.py", "tools/q121_runtime/cleanup.py",
        "tools/q121_runtime/request164/boundary.py", "tools/q121_runtime/cold164/boundary.py",
        "tools/check_module_architecture.py", "contracts/module_ownership.json",
        "docs/upgrades/q121-16-5/PACKET_A_SOURCE_REGISTRATION.md",
        "docs/upgrades/q121-16-5/PACKET_A_RESPONSE_CONTRACT.md"], cwd=ROOT).decode().split("\0")
    paths = sorted({name for name in (*names, *PROTECTED) if name and (ROOT/name).is_file()})
    pins = {name: digest(ROOT/name) for name in paths}
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    prior = json.loads((ROOT/PROTECTED[2]).read_bytes())["pins"]
    delta = {name: dict(historical=expected, current=digest(ROOT/name))
             for name, expected in prior.items() if (ROOT/name).is_file() and digest(ROOT/name) != expected}
    changed = subprocess.check_output(["git","diff","--name-only","--","src","rust","tests","tools"],
                                      cwd=ROOT,text=True).splitlines()
    before = {name: hashlib.sha256(subprocess.check_output(["git","show",f"HEAD:{name}"],cwd=ROOT)).hexdigest()
              for name in changed}
    LANE.mkdir(parents=True)
    save(LANE/"entry.json", dict(schema="quantbt.packet_a.source.v1", base_commit=base,
        started_utc="2026-11-13T18:54:01Z", deadline_utc="2026-11-13T19:54:01Z",
        pins=pins, historical_source_invalidation=delta, source_before_sha256=before, resources=resources(),
        limits=dict(wall_seconds=3600, command_seconds=600, rss_bytes=512*1024**2,
                    retained_bytes=32*1024**2, scratch_bytes=64*1024**2),
        compile_native_finance_authorized=False,
        metadata_command_allowance_seconds=30, tests=list(TESTS)))
    return dict(status="SEALED_SOURCE_ONLY", pins=len(pins), invalidated_historical_pins=len(delta))


class NoNative(importlib.abc.MetaPathFinder):
    def __init__(self):
        self.denied = []

    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {"_quantbt_native", "quantbt_native", "optuna"}:
            self.denied.append(fullname)
            raise RuntimeError("PACKET_A_NATIVE_OR_OPTIMIZER_IMPORT_DENIED: " + fullname)
        return None


IO_DENIALS = []


def no_runtime_io(event, args):
    if (event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system", "os.posix_spawn"}
            or event == "ctypes.dlopen" and args and args[0] is not None):
        IO_DENIALS.append(event)
        raise RuntimeError("PACKET_A_RUNTIME_IO_DENIED")


def worker(kind, *, deselected=()):
    verify()
    boundary = NoNative()
    sys.meta_path.insert(0, boundary)
    sys.addaudithook(no_runtime_io)
    if kind == "architecture":
        sys.argv = [str(ROOT/"tools/check_module_architecture.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
        return 0
    # Import real cold modules without executing the package's eager engine facade.
    for name, relative in (("quantbt", ""), ("quantbt.core", "core"),
                           ("quantbt.contracts", "contracts"), ("quantbt.backends", "backends")):
        package = ModuleType(name)
        package.__path__ = [str(ROOT/"src/quantbt"/relative)]
        sys.modules[name] = package
    import pytest
    class Nodes:
        def __init__(self):
            self.rows = []
            self.directory = LANE/"nodes"

        def pytest_runtest_logreport(self, report):
            self.rows.append(dict(nodeid=report.nodeid, when=report.when,
                                  outcome=report.outcome, seconds=report.duration))
            save(self.directory/f"{len(self.rows):05d}.json", self.rows[-1])
    nodes = Nodes()
    code = pytest.main(["-q", "-x", "--noconftest", "-p", "no:cacheprovider",
        "--basetemp", str(SCRATCH/"pytest"), "--junitxml", str(LANE/"pure-junit.xml"),
        *[argument for node in deselected for argument in ("--deselect",node)], *TESTS], plugins=[nodes])
    verify()
    if boundary.denied or IO_DENIALS:
        save(LANE/"boundary-failure.json", dict(imports=boundary.denied, io=IO_DENIALS))
        raise RuntimeError("PACKET_A_BOUNDARY_DENIAL_RETAINED")
    save(LANE/"pure-nodes.json", dict(exitstatus=int(code), results=nodes.rows,
        native_imports=0, financial_accounts=0, rust_tests="NOT_RUN"))
    return int(code)


def command(kind, *, worker_module="tools.q121_runtime.packet_a_source"):
    if kind not in {"pure", "architecture"}:
        raise ValueError("PACKET_A_EXPLICIT_COMMAND_ONLY")
    verify()
    previous = [json.loads(path.read_bytes()) for path in LANE.glob("commands/*/receipt.json")]
    if any(row["returncode"] or row["guard_failure"] for row in previous):
        raise RuntimeError("PACKET_A_FAILURE_RETAINED_NO_AUTOMATIC_RETRY")
    if kind == "architecture" and not (LANE/"commands/pure/receipt.json").is_file():
        raise RuntimeError("PACKET_A_PURE_REQUIRED")
    timeout = 180 if kind == "pure" else 60
    debit = 30 + PRIOR_COMMAND_SECONDS + sum(row["elapsed_seconds"] for row in previous)
    if debit + timeout > 600 or time.time() + timeout + 30 >= DEADLINE:
        raise RuntimeError("PACKET_A_COMMAND_BUDGET")
    out = LANE/"commands"/kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, "-B", "-m", worker_module, "worker", kind]
    save(out/"intent.json", dict(command=argv, timeout=timeout, prior_debit_seconds=debit))
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT), TMPDIR=str(SCRATCH),
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for name in ("PYTEST_ADDOPTS","PYTEST_PLUGINS"):
        env.pop(name,None)
    start, peak, failure = time.monotonic(), 0, None
    child, code = None, -1
    try:
        with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="Q121-Packet-A-source",
                           command=argv, inherit_to_child=True) as owner:
            resources()
            with (out/"command.log").open("xb") as log:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(owner["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, owned_rss(os.getpid()))
                    resources()
                    if peak > 512*1024**2 or time.monotonic()-start >= timeout:
                        raise RuntimeError("PACKET_A_RSS_OR_TIME_GUARD")
                    time.sleep(0.05)
                code = child.wait()
            verify()
            resources()
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGKILL)
            code = child.wait()
    receipt = dict(name=kind, returncode=code, guard_failure=failure,
        elapsed_seconds=time.monotonic()-start, prior_debit_seconds=debit,
        peak_owned_rss_bytes=peak, log_sha256=digest(out/"command.log") if (out/"command.log").exists() else None,
        native_imports=0, financial_accounts=0, rust_tests="NOT_RUN")
    save(out/"receipt.json", receipt)
    return receipt


def cleanup():
    from .cleanup import host_owners
    start = time.monotonic()
    verify()
    before = resources()
    if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH:
        raise RuntimeError("PACKET_A_CLEANUP_PATH")
    if any(path.is_symlink() for path in SCRATCH.rglob("*")):
        raise RuntimeError("PACKET_A_CLEANUP_SYMLINK")
    files = {str(path.relative_to(ROOT)):digest(path) for path in SCRATCH.rglob("*") if path.is_file()}
    if subprocess.run(["git","check-ignore","-q",str(SCRATCH.relative_to(ROOT))],cwd=ROOT).returncode:
        raise RuntimeError("PACKET_A_SCRATCH_NOT_IGNORED")
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="Q121-Packet-A-cleanup",command="scratch cleanup"):
        checked,busy = host_owners([SCRATCH])
        if busy:
            raise RuntimeError("PACKET_A_SCRATCH_BUSY: " + repr(busy))
        allocated = scratch_bytes(SCRATCH)
        if SCRATCH.exists():
            shutil.rmtree(SCRATCH)
        verify()
    after = resources()
    result = dict(status="PASS_HOST_VERIFIED_CLEANUP",host_pids_checked=checked,busy=busy,
        files=files,scratch_file_allocated_bytes_removed=allocated,scratch_after_bytes=scratch_bytes(SCRATCH),
        observed_free_delta_bytes=after["free_bytes"]-before["free_bytes"],
        elapsed_seconds=time.monotonic()-start,retained_bytes=retained_bytes(LANE),
        protected_source_artifacts_unchanged=True,native_accounts=0)
    save(LANE/"cleanup.json",result)
    return result


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        raise SystemExit(worker(sys.argv[2]))
    result = seal() if sys.argv[1] == "seal" else cleanup() if sys.argv[1] == "cleanup" else command(sys.argv[1])
    print(json.dumps(result, sort_keys=True))
    if result.get("returncode") or result.get("guard_failure"):
        raise SystemExit(1)
