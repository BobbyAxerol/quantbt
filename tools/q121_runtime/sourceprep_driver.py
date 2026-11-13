"""Finite source-only grant; no account, build, installation or optimizer path."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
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
import traceback

from .night_stage import ROOT, save, scratch_allocated
from .owner import runtime_owner
from .qualify import digest, owned_rss

STARTED = 1794584169
DEADLINE = STARTED + 1800
PHASE = ROOT / ".maturin/q121-16-8/attempt-001"
LANE = PHASE / "source-prep-01"
SCRATCH = PHASE / "scratch/source-prep-01"
LIMIT = 512 * 1024**2
TESTS = ("tests/tools/test_sourceprep_contracts.py", "tests/tools/test_sourceprep_pexec.py")
SOURCES = ("tools/q121_runtime/sourceprep_driver.py", "tools/q121_runtime/sourceprep_contracts.py",
    "tools/q121_runtime/sourceprep_pexec.py", *TESTS,
    "docs/upgrades/q121-16/SOURCE_PREPARATION_REGISTRATION.md",
    "examples/mode5_diagnostic_handoff.py", "examples/mode5_cross_mode_qualification.py")


def resources():
    fs = os.statvfs(ROOT)
    ram = next(int(x.split()[1]) * 1024 for x in Path("/proc/meminfo").read_text().splitlines()
               if x.startswith("MemAvailable:"))
    result = dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail, ram_available=ram,
                  retained_bytes=scratch_allocated(LANE), scratch_bytes=scratch_allocated(SCRATCH))
    if (time.time() >= DEADLINE or result["free_bytes"] < 5 * 1024**3 + 40 * 1024**2
            or result["free_inodes"] < 10000 or ram < LIMIT
            or result["retained_bytes"] > 8 * 1024**2 or result["scratch_bytes"] > 32 * 1024**2):
        raise RuntimeError("SOURCE_PREPARATION_RESOURCE_OR_DEADLINE_GUARD")
    return result


def entry():
    payload = json.loads((LANE / "entry.json").read_bytes())
    for name, expected in payload["pins"].items():
        if digest(ROOT / name) != expected:
            raise ValueError("SOURCE_PREPARATION_PIN_CHANGED: " + name)
    for item in payload["inputs"]:
        if digest(LANE / item["name"]) != item["sha256"]:
            raise ValueError("SOURCE_PREPARATION_INPUT_CHANGED")
    return payload


def seal():
    started = time.monotonic()
    resources()
    if LANE.exists() or SCRATCH.exists():
        raise ValueError("SOURCE_PREPARATION_CREATE_ONLY_NO_RETRY")
    subprocess.run(["git", "check-ignore", "-q", str(SCRATCH.relative_to(ROOT))], cwd=ROOT, check=True)
    LANE.mkdir(); SCRATCH.mkdir()
    save(LANE / "seal-intent.json", dict(started_utc="2026-11-13T15:36:09Z",
        deadline_utc="2026-11-13T16:06:09Z", source_only=True, resources=resources()))
    try:
        result = seal_inputs()
    except BaseException:
        save(LANE / "seal-receipt.json", dict(status="FAIL_RETAINED", seconds=time.monotonic() - started,
            traceback=traceback.format_exc(), new_financial_calls=0))
        raise
    save(LANE / "seal-receipt.json", dict(status="PASS", seconds=time.monotonic() - started,
        new_financial_calls=0))
    return result


def seal_inputs():
    sys.meta_path.insert(0, NoRuntime())
    sys.addaudithook(no_io)
    from .sourceprep_contracts import installed_roster, telemetry_plan
    from .sourceprep_pexec import build_spec, expected_trace, validate_spec
    old = ROOT / ".maturin/q121-16-8/attempt-001/night-n05-03/core-artifacts.json"
    if digest(old) != "7566b1fdc86d8e3646d3502c9c235d63d48327ae6d20b2ca68da9f2bbbd3e818":
        raise ValueError("EXACT_ORIGINAL_PRODUCER_SEAL_REQUIRED")
    original = json.loads(old.read_bytes())
    pins = dict(original["source_pins"])
    n04 = json.loads((ROOT / ".maturin/q121-16-7/attempt-001/night-n04-010/arms-final.json").read_bytes())
    pins.update({str(Path(name).relative_to(ROOT)): value for name, value in n04["pins"].items()})
    if any(digest(ROOT / name) != value for name, value in pins.items()):
        raise ValueError("ORIGINAL_N05_SOURCE_CHANGED")
    pins.update({name: digest(ROOT / name) for name in SOURCES})
    spec = build_spec()
    validate_spec(spec)
    pins.update(spec["source_proof"]["sha256"])
    if any(digest(ROOT / name) != value for name, value in pins.items()):
        raise ValueError("PEXEC_SOURCE_PROOF_CHANGED")
    expected = expected_trace(spec)
    if expected["status"] != "EXPECTED_SOURCE_ONLY":
        raise ValueError("PEXEC_SOURCE_EXPECTATION_HELD")
    for item in original["artifacts"].values():
        if digest(Path(item["path"])) != item["sha256"]:
            raise ValueError("CORE_ARTIFACT_CUSTODY_CHANGED")
    artifacts = {"telemetry-contract.json": telemetry_plan(), "pexec-request.json": spec,
        "pexec-expected.json": expected, "installed-roster.json": installed_roster(ROOT)}
    for name, value in artifacts.items():
        save(LANE / name, value)
    payload = dict(schema="quantbt.acceptance.source_preparation.v1", status="SEALED_NOT_EXECUTED",
        started_utc="2026-11-13T15:36:09Z", deadline_utc="2026-11-13T16:06:09Z", pins=pins,
        inputs=[dict(name=name, sha256=digest(LANE / name)) for name in artifacts],
        runtime_authorized=False, original_n04_n05_clocks_reset=False, resources=resources())
    save(LANE / "entry.json", payload)
    return dict(status="SEALED_SOURCE_ONLY", pins=len(pins), inputs=len(artifacts), finance=0)


class NoRuntime(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {"quantbt", "_quantbt_native", "quantbt_native", "optuna"}:
            raise RuntimeError("SOURCE_PREPARATION_EXECUTION_IMPORT_DENIED: " + fullname)
        return None


def no_io(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system", "os.posix_spawn"}:
        raise RuntimeError("SOURCE_PREPARATION_PROCESS_OR_NETWORK_DENIED")


def worker(kind):
    if kind not in {"collect", "pure", "architecture"}:
        raise ValueError("SOURCE_PREPARATION_EXPLICIT_WORKER_KIND")
    lock = (ROOT / ".maturin/q121-runtime-owner.lock").stat()
    inherited = False
    for path in Path("/proc/self/fd").iterdir():
        try:
            info = os.fstat(int(path.name))
        except OSError:
            continue
        inherited |= (info.st_dev, info.st_ino) == (lock.st_dev, lock.st_ino)
    if not inherited:
        raise ValueError("SOURCE_PREPARATION_INHERITED_OWNER_REQUIRED")
    entry()
    if any(name.split(".")[0] in {"quantbt", "_quantbt_native", "quantbt_native", "optuna"}
           for name in sys.modules):
        raise RuntimeError("SOURCE_PREPARATION_PRELOADED_RUNTIME_DENIED")
    sys.meta_path.insert(0, NoRuntime())
    sys.addaudithook(no_io)
    if kind == "architecture":
        sys.argv = [str(ROOT / "tools/check_module_architecture.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
        return 0
    import pytest
    args = ["-q", "-x", "--noconftest", "-p", "no:cacheprovider", *TESTS]
    if kind == "collect":
        args.append("--collect-only")
    else:
        args += ["--basetemp", str(SCRATCH / "pytest"), "--junitxml", str(LANE / "pure-junit.xml")]
    result = pytest.main(args)
    entry()
    return int(result)


def command(kind):
    resources(); entry()
    prior = list((LANE / "commands").glob("*/receipt.json"))
    rows = [json.loads(p.read_bytes()) for p in prior]
    if any(r["status"] != "PASS" for r in rows):
        raise ValueError("SOURCE_PREPARATION_FAIL_STOP_NO_SUCCESSOR")
    dependency = {"pure": "collect", "architecture": "pure"}.get(kind)
    if dependency and not (LANE / "commands" / dependency / "receipt.json").is_file():
        raise ValueError("SOURCE_PREPARATION_DEPENDENCY_MISSING")
    timeout = {"collect": 45, "pure": 90, "architecture": 45}[kind]
    if sum(r["seconds"] for r in rows) + timeout + 45 > 300 or time.time() + timeout + 30 >= DEADLINE:
        raise ValueError("SOURCE_PREPARATION_COMMAND_ADMISSION")
    out = LANE / "commands" / kind
    out.mkdir(parents=True)
    cmd = [sys.executable, "-B", "-m", "tools.q121_runtime.sourceprep_driver", "worker", "--kind", kind]
    save(out / "intent.json", dict(command=cmd, timeout=timeout, resources=resources()))
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", MPLBACKEND="Agg",
        TMPDIR=str(SCRATCH), MPLCONFIGDIR=str(SCRATCH / "mpl"))
    started, peak, error = time.monotonic(), 0, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="source-prep-01",
                       command=cmd, inherit_to_child=True) as owner:
        with (out / "console.log").open("x") as stream:
            child = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    resources(); peak = max(peak, owned_rss(os.getpid()))
                    if peak > LIMIT or time.monotonic() - started > timeout:
                        raise RuntimeError("SOURCE_PREPARATION_TIME_RSS_GUARD")
                    time.sleep(.1)
            except BaseException as exc:
                error = repr(exc)
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        try:
            entry(); resources()
        except BaseException as exc:
            error = error or repr(exc)
        result = dict(status="PASS" if code == 0 and error is None else "FAIL_RETAINED",
            seconds=time.monotonic() - started, exit_code=code, peak_owned_rss=peak,
            error=error, new_financial_calls=0, new_optimizer_proposals=0)
        save(out / "receipt.json", result)
    return result


def cleanup():
    from .cleanup import host_owners
    started = time.monotonic()
    resources()
    entry()
    if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH:
        raise ValueError("EXACT_SOURCE_PREPARATION_SCRATCH_REQUIRED")
    subprocess.run(["git", "check-ignore", "-q", str(SCRATCH.relative_to(ROOT))], cwd=ROOT, check=True)
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="source-prep-cleanup", command=[__file__]):
        pids, busy = host_owners([SCRATCH])
        if busy:
            raise ValueError("SOURCE_PREPARATION_SCRATCH_BUSY")
        protected = {str(p): digest(p) for p in LANE.rglob("*") if p.is_file()}
        before = shutil.disk_usage(ROOT).free
        removed = scratch_allocated(SCRATCH)
        if SCRATCH.exists():
            shutil.rmtree(SCRATCH)
        entry()
        if any(digest(Path(p)) != expected for p, expected in protected.items()):
            raise ValueError("SOURCE_PREPARATION_EVIDENCE_CHANGED")
        result = dict(status="PASS_CLEANUP_NOT_RUNTIME", host_pids_checked=pids, busy=busy,
            protected_files=len(protected), removed_allocated_bytes=removed,
            observed_free_delta_bytes=shutil.disk_usage(ROOT).free - before,
            scratch_remaining_bytes=scratch_allocated(SCRATCH), seconds=time.monotonic() - started)
        save(LANE / "cleanup.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "collect", "pure", "architecture", "worker", "cleanup"))
    parser.add_argument("--kind", choices=("collect", "pure", "architecture"))
    args = parser.parse_args()
    if args.action == "worker":
        raise SystemExit(worker(args.kind))
    result = seal() if args.action == "seal" else cleanup() if args.action == "cleanup" else command(args.action)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(int(result.get("status") == "FAIL_RETAINED"))
