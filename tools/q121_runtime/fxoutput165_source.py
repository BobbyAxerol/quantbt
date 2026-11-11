"""Bounded source-only successor; never opens retained financial/source payloads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from .campaign164_store import json_bytes, write_file
from .owner import runtime_owner
from .qualify import owned_rss, scratch_bytes

ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT / ".maturin/q121-16-5/attempt-001"
LANE = PHASE / "fx-output-source-01"
SCRATCH = PHASE / "scratch/fx-output-source-01"


def allowed_open(path, flags=0):
    """Directory traversal is not a payload read; file access stays scoped."""
    path = Path(path).resolve()
    allowed = (LANE, SCRATCH)
    return (not path.is_relative_to(ROOT / ".maturin")
            or any(path.is_relative_to(root) for root in allowed)
            or bool(flags & os.O_DIRECTORY) and any(root.is_relative_to(path) for root in allowed))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resources():
    disk = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    temporary = scratch_bytes(SCRATCH)
    retained = scratch_bytes(LANE)
    nonraw = scratch_bytes(PHASE) - scratch_bytes(PHASE / "one-day-source-01/archives") - temporary
    if (disk.f_bavail * disk.f_frsize < 5 * 1024**3 + 512 * 1024**2
            or disk.f_favail < 10_000 or ram < 512 * 1024**2
            or temporary > 64 * 1024**2 or retained > 8 * 1024**2 or nonraw > 96 * 1024**2):
        raise RuntimeError("FX_OUTPUT_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=disk.f_bavail * disk.f_frsize, free_inodes=disk.f_favail,
                ram_available_bytes=ram, scratch_bytes=temporary,
                retained_bytes=retained, phase_nonraw_bytes=nonraw)


def source_paths():
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others",
        "--exclude-standard", "-z", "--", "src/quantbt", "rust", "tools/q121_runtime",
        "tests/liquidity_q121165", "tests/test_q121_financial_transport_contract.py"], cwd=ROOT)
    return sorted({name for name in names.decode().split("\0")
                   if name and Path(name).suffix in {".py", ".rs", ".toml"}})


def historical_stats():
    return {str(p.relative_to(ROOT)): [p.stat().st_size, p.stat().st_mtime_ns]
            for p in PHASE.rglob("*") if p.is_file() and not p.is_relative_to(LANE)
            and not p.is_relative_to(PHASE / "scratch")}


def verify(entry):
    if source_paths() != sorted(entry["pins"]):
        raise ValueError("SOURCE_INVENTORY_CHANGED")
    for name, expected in entry["pins"].items():
        if digest(ROOT / name) != expected: raise ValueError("SOURCE_CHANGED:" + name)
    if historical_stats() != entry["historical_stat_identities"]:
        raise ValueError("HISTORICAL_FILE_STAT_CHANGED")


def seal(round_id):
    path = LANE / round_id
    if path.exists(): raise ValueError("EXCLUSIVE_ROUND_REQUIRED")
    originals = {}
    for p in sorted((LANE / "predecessor").rglob("*")):
        if not p.is_file(): continue
        name = str(p.relative_to(LANE / "predecessor"))
        original = subprocess.check_output(["git", "show", "f357512:" + name], cwd=ROOT)
        if hashlib.sha256(original).hexdigest() != digest(p):
            raise ValueError("PREDECESSOR_SOURCE_CUSTODY:" + name)
        originals[name] = dict(original=digest(p), current=digest(ROOT / name))
    paths = source_paths()
    tests = sorted(str(p.relative_to(ROOT)) for pattern in ("test_limited*.py", "test_fxoutput*.py")
                   for p in (ROOT / "tests/liquidity_q121165").glob(pattern))
    tests.append("tests/test_q121_financial_transport_contract.py")
    if not any("test_fxoutput_bound" in p for p in tests):
        raise ValueError("ALL_APPROVED_SOURCE_SLICES_REQUIRED")
    resources()
    path.mkdir()
    entry = dict(schema="quantbt.q121165.fx_output_source_entry.v1", baseline="f357512",
        pins={name: digest(ROOT / name) for name in paths}, predecessor_sources=originals,
        tests=tests, historical_stat_identities=historical_stats(), resources=resources(),
        command_seconds=180, cumulative_pure_seconds=600, native_calls_authorized=0,
        retained_payload_opens_authorized=0, rust_tests_authorized=False,
        old_normalized_charged_seconds=556.9901464398718,
        old_decompression_upper_debit=1_806_944_841)
    write_file(path, "entry.json", json_bytes(entry))
    return dict(status="SEALED_PURE_ONLY", pins=len(paths), test_files=len(tests),
                predecessor_files=len(originals))


def worker(round_id):
    from .cold165.guard import NativeDeny, audit, forbidden_module, STATE
    from .limited165.guard import ExecutionDeny
    path = LANE / round_id
    entry = json.loads((path / "entry.json").read_text())
    # Parent verifies inventory using git; the worker never spawns processes.
    for name, expected in entry["pins"].items():
        if digest(ROOT / name) != expected: raise ValueError("WORKER_SOURCE_CHANGED")
    if any(forbidden_module(name) for name in sys.modules): raise ValueError("NATIVE_ALREADY_LOADED")
    sys.meta_path.insert(0, NativeDeny(entry["pins"]))
    sys.addaudithook(audit)
    denied = []
    resolved_os_open = None
    original_os_open = os.open
    def scoped_os_open(file, flags, mode=0o777, *, dir_fd=None):
        nonlocal resolved_os_open
        old = resolved_os_open
        if isinstance(file, (str, bytes)):
            candidate = Path(os.fsdecode(file))
            if not candidate.is_absolute() and dir_fd is not None:
                candidate = Path(os.readlink(f"/proc/self/fd/{dir_fd}")) / candidate
            resolved_os_open = candidate.resolve()
        try:
            return original_os_open(file, flags, mode, dir_fd=dir_fd)
        finally:
            resolved_os_open = old
    os.open = scoped_os_open
    def no_retained_payload(event, args):
        if event == "open" and isinstance(args[0], (str, bytes)):
            p = resolved_os_open if resolved_os_open is not None else Path(os.fsdecode(args[0])).resolve()
            if not allowed_open(p, args[2] if type(args[2]) is int else 0):
                denied.append(str(p))
                raise RuntimeError("RETAINED_PAYLOAD_OPEN_NOT_AUTHORIZED")
    sys.addaudithook(no_retained_payload)
    guard = ExecutionDeny(ROOT).install()
    try:
        import pytest
        reports, roster = [], []
        class Capture:
            def pytest_collection_modifyitems(self, session, config, items):
                roster.extend(item.nodeid for item in items)
            def pytest_runtest_logreport(self, report):
                reports.append(dict(nodeid=report.nodeid, when=report.when, outcome=report.outcome))
        code = int(pytest.main(["-q", "-o", "addopts=", "-p", "no:cacheprovider",
            "--basetemp", str(SCRATCH / round_id), "--junitxml", str(path / "junit.xml"),
            *entry["tests"]], plugins=[Capture()]))
        if any(forbidden_module(name) for name in sys.modules): raise ValueError("NATIVE_IMPORT")
        state = guard.snapshot()
        origins = {name: str(Path(module.__file__).resolve().relative_to(ROOT))
                   for name, module in sys.modules.items()
                   if name.startswith("quantbt") and getattr(module, "__file__", None)}
        for origin in origins.values():
            if not origin.startswith("src/quantbt/") or digest(ROOT / origin) != entry["pins"][origin]:
                raise ValueError("CORE_ORIGIN_CHANGED")
        bad = [r for r in reports if r["outcome"] != "passed"]
        code = code or int(bool(bad) or bool(denied) or bool(guard.denied) or any(STATE.values()))
        write_file(path, "result.json", json_bytes(dict(status="PASS" if not code else "FAIL_RETAINED",
            cases=len(roster), roster=roster, reports=reports, bad_reports=bad, guard=state,
            core_origins=origins, native_imports=0, financial_calls=0, real_payload_opens=0,
            denied_payload_opens=denied, boundary_state=STATE)))
        return code
    finally:
        guard.close()
        os.open = original_os_open


def run(round_id):
    path = LANE / round_id
    entry = json.loads((path / "entry.json").read_text())
    if (path / "intent.json").exists(): raise ValueError("SPENT_ROUND_NO_RETRY")
    charged = sum(json.loads(p.read_text())["elapsed_seconds"] for p in LANE.glob("*/receipt.json"))
    timeout = min(180, 600 - charged)
    if timeout <= 0: raise ValueError("PURE_BUDGET_EXHAUSTED")
    verify(entry); resources()
    SCRATCH.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-B", "-m", "tools.q121_runtime.fxoutput165_source", "worker", "--round", round_id]
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src") + os.pathsep + str(ROOT),
        PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1",
        TMPDIR=str(SCRATCH))
    write_file(path, "intent.json", json_bytes(dict(command=cmd, timeout_seconds=timeout,
        entry_sha256=digest(path / "entry.json"), native_accounts=0, retained_decodes=0)))
    start, peak, failure = time.monotonic(), 0, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-FX-source",
                       command=cmd, inherit_to_child=True) as owner:
        with (path / "command.log").open("xb") as log:
            child = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    peak = max(peak, owned_rss(os.getpid()))
                    resources()
                    if peak > 2 * 1024**3 or time.monotonic() - start > timeout:
                        raise RuntimeError("PURE_TIME_OR_RSS_GUARD")
                    time.sleep(.25)
            except BaseException as error:
                failure = repr(error)
            finally:
                if child.poll() is None: os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        try: verify(entry); resources()
        except BaseException as error: failure = repr(error)
        row = dict(status="PASS" if not code and failure is None else "FAIL_RETAINED",
            returncode=code, failure=failure, elapsed_seconds=time.monotonic()-start,
            cumulative_pure_seconds=charged+time.monotonic()-start,
            peak_sampled_owned_rss_bytes=peak, log_sha256=digest(path / "command.log"))
        write_file(path, "receipt.json", json_bytes(row))
    return row


def cleanup(round_id):
    from .cleanup import host_owners
    entry = json.loads((LANE / round_id / "entry.json").read_text())
    if not (LANE / round_id / "receipt.json").is_file():
        raise ValueError("TERMINAL_WORKER_RECEIPT_REQUIRED")
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-FX-cleanup",
                       command=["fxoutput165_source", "cleanup", round_id]):
        verify(entry)
        before = resources()
        if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH:
            raise ValueError("UNREVIEWED_SCRATCH_ROOT")
        subprocess.run(["git", "check-ignore", "-q", str(SCRATCH.relative_to(ROOT))], cwd=ROOT, check=True)
        for p in SCRATCH.rglob("*"):
            if p.is_symlink() and not p.resolve().is_relative_to(SCRATCH):
                raise ValueError("EXTERNAL_SCRATCH_SYMLINK")
        checked, busy = host_owners([SCRATCH])
        if busy: raise ValueError("SCRATCH_OWNERS_ACTIVE:" + str(busy))
        protected = {str(p.relative_to(ROOT)): digest(p) for p in LANE.rglob("*") if p.is_file()}
        removed_bytes = scratch_bytes(SCRATCH)
        if SCRATCH.exists(): shutil.rmtree(SCRATCH)
        verify(entry)
        for name, expected in protected.items():
            if digest(ROOT / name) != expected: raise ValueError("EVIDENCE_CHANGED:" + name)
        after = resources()
        row = dict(status="PASS", host_pids_checked=checked, busy_pids=busy,
            protected_evidence_files=len(protected), protected_source_files=len(entry["pins"]),
            removed_paths=[str(SCRATCH.relative_to(ROOT))], removed_logical_bytes=removed_bytes,
            observed_free_delta_bytes=after["free_bytes"]-before["free_bytes"],
            before=before, after=after, preserved_evidence_pins=protected,
            historical_payload_integrity="STAT_ONLY_NO_FRESH_BYTE_HASH_OR_DECODE")
        write_file(LANE, "cleanup.json", json_bytes(row))
        return {k: v for k, v in row.items() if k != "preserved_evidence_pins"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "run", "worker", "cleanup"))
    parser.add_argument("--round", required=True)
    args = parser.parse_args()
    if len(args.round) != 2 or not args.round.isascii() or not args.round.isdecimal():
        raise ValueError("TWO_DIGIT_ROUND_REQUIRED")
    if args.action == "worker": return worker(args.round)
    result = (seal(args.round) if args.action == "seal" else
              cleanup(args.round) if args.action == "cleanup" else run(args.round))
    print(json.dumps(result, sort_keys=True))
    return int(result["status"] == "FAIL_RETAINED")


if __name__ == "__main__": raise SystemExit(main())
