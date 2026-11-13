"""Fail-stop source-only collection/tests with durable costs and exact cleanup."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from .owner import runtime_owner
from .qualify import owned_rss, scratch_bytes

ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT / ".maturin/q121-16-5/attempt-001"
CONTEXT = os.environ.get("Q121165_ACTUAL_CONTEXT", "original")
if CONTEXT == "original":
    SUCCESSOR, LANE_NAME = None, "actual-output-source-01"
else:
    if CONTEXT == "night-n01-03":
        from . import night165_final_context as SUCCESSOR
    elif CONTEXT == "night-n01-02":
        from . import night165_successor_context as SUCCESSOR
    elif CONTEXT == "night-n01-01":
        from . import night165_context as SUCCESSOR
    elif CONTEXT == "g-bounds-qualification-01":
        from . import bound165_qualification_context as SUCCESSOR
    elif CONTEXT == "g-bounds-diagnostic-01":
        from . import bound165_diagnostic_context as SUCCESSOR
    elif CONTEXT == "g-bounds-source-01":
        from . import bound165_source_context as SUCCESSOR
    elif CONTEXT == "g-invocation-successor-01":
        from . import combined165_invocation_context as SUCCESSOR
    elif CONTEXT == "g-combined-closure-01":
        from . import combined165_closure_context as SUCCESSOR
    elif CONTEXT == "g-combined-source-01":
        from . import combined165_context as SUCCESSOR
    elif CONTEXT == "checkpoint-reader-assertion-successor-01":
        from . import checkpoint165_assertion_context as SUCCESSOR
    elif CONTEXT == "checkpoint-reader-source-01":
        from . import checkpoint165_reader_context as SUCCESSOR
    elif CONTEXT == "checkpoint-schema-successor-01":
        from . import checkpoint165_schema_context as SUCCESSOR
    elif CONTEXT == "checkpoint-inventory-preflight-01":
        from . import checkpoint165_context as SUCCESSOR
    elif CONTEXT == "commit-fixture-successor-01":
        from . import actual165_commit_context as SUCCESSOR
    else:
        from . import actual165_dtype_context as SUCCESSOR
    if CONTEXT != SUCCESSOR.NAME: raise ValueError("UNREGISTERED_ACTUAL_CONTEXT")
    LANE_NAME = SUCCESSOR.LANE
LANE = PHASE / LANE_NAME
SCRATCH = PHASE / "scratch" / LANE_NAME
TESTS = tuple("tests/liquidity_q121165/" + name for name in (
    "test_actual_fx_lowering.py", "test_actual_source_audit.py", "test_actual_wire.py",
    "test_actual_cash_only.py",
    "test_limited_adapter.py", "test_limited_packets.py", "test_fxoutput_ledger.py", "test_fxoutput_bound.py"))
if SUCCESSOR is not None: TESTS += ("tests/liquidity_q121165/test_actual_dtype_context.py",)
if SUCCESSOR is not None: TESTS += getattr(SUCCESSOR, "EXTRA_TESTS", ())
if SUCCESSOR is not None: TESTS = getattr(SUCCESSOR, "TESTS", TESTS)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if (getattr(SUCCESSOR, "COMPRESSED_RESULTS", False)
            and path.name in {"result.json", "closure_certificates.json"}):
        raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
        with path.with_name(path.name+".gz").open("xb") as stream:
            stream.write(gzip.compress(raw, mtime=0))
            stream.flush(); os.fsync(stream.fileno())
        return
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def load(path):
    compressed = path.with_name(path.name+".gz")
    if path.exists() and compressed.exists():
        raise ValueError("AMBIGUOUS_METADATA_ENCODING")
    value = json.loads(gzip.decompress(compressed.read_bytes())) if compressed.exists() else json.loads(path.read_text())
    if "manifest_reference" in value:
        from .compact165_manifest import expand
        return expand(value, ROOT)
    return value


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_pins():
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src/quantbt", "rust", "tools/q121_runtime", "tests/liquidity_q121165", "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "docs/upgrades/q121-16-5/ACTUAL_OUTPUT_SOURCE_REGISTRATION.md"], cwd=ROOT).decode().split("\0")
    if SUCCESSOR is not None:
        names.extend(getattr(SUCCESSOR, "REGISTRATIONS", (SUCCESSOR.REGISTRATION,)))
    return {n: digest(ROOT / n) for n in sorted(set(names)) if n and (ROOT / n).is_file()}


def historical():
    return {str(p.relative_to(ROOT)): [s.st_size, s.st_mtime_ns, s.st_ino, s.st_dev]
            for p in PHASE.rglob("*") if p.is_file() and not p.is_relative_to(LANE)
            and not p.is_relative_to(SCRATCH) for s in [p.stat()]}


def resources(*, enforce=True):
    d = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch, retained = scratch_bytes(SCRATCH), scratch_bytes(LANE)
    if SUCCESSOR is not None:
        retained += sum(scratch_bytes(PHASE / name) for name in
                       getattr(SUCCESSOR, "PREDECESSORS", (SUCCESSOR.PREDECESSOR,)))
    nonraw = scratch_bytes(PHASE) - scratch_bytes(PHASE / "one-day-source-01/archives") - scratch
    valid = not (d.f_bavail * d.f_frsize < 5 * 1024**3 + 512 * 1024**2 or d.f_favail < 10_000
            or ram < 512 * 1024**2 or scratch > getattr(SUCCESSOR, "SCRATCH_BYTES", 64 * 1024**2)
            or retained > getattr(SUCCESSOR, "RETAINED_BYTES", 4 * 1024**2) or nonraw > 96 * 1024**2)
    if enforce and not valid:
        raise RuntimeError("ACTUAL_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=d.f_bavail * d.f_frsize, free_inodes=d.f_favail, available_ram_bytes=ram,
                scratch_bytes=scratch, retained_bytes=retained, phase_nonraw_bytes=nonraw, limits_passed=valid)


def verify(*, enforce_resources=True):
    entry = load(LANE / "entry.json")
    if source_pins() != entry["pins"] or historical() != entry["historical_stat_identities"]:
        raise ValueError("SOURCE_OR_HISTORICAL_CUSTODY_CHANGED")
    if any(digest(ROOT / n) != h for n, h in entry.get("predecessor_evidence_pins", {}).items()):
        raise ValueError("PREDECESSOR_EVIDENCE_CHANGED")
    resources(enforce=enforce_resources)
    return entry


def seal():
    start = time.monotonic()
    if LANE.exists() or SCRATCH.exists(): raise ValueError("EXCLUSIVE_NEW_LANE_REQUIRED")
    before, pins = resources(), source_pins()
    if hasattr(SUCCESSOR, "admit_resources"):
        SUCCESSOR.admit_resources(before)
    original = load(PHASE / "fx-regression-guard-successor-01/seal.json")["pins"]
    protected = {n: h for n, h in original.items() if n.startswith(("src/", "rust/"))}
    if any(pins.get(n) != h for n, h in protected.items()): raise ValueError("PRODUCTION_RUST_CHANGED")
    if any(not (ROOT / name.split("::", 1)[0]).is_file() for name in TESTS): raise ValueError("MISSING_REGISTERED_TEST")
    successor = {} if SUCCESSOR is None else SUCCESSOR.predecessor(ROOT, PHASE, pins, digest)
    subprocess.run(["git", "check-ignore", "-q", str(SCRATCH.relative_to(ROOT))], cwd=ROOT, check=True)
    LANE.mkdir()
    entry = dict(schema="quantbt.q121165.actual_source_pure.v1", baseline="60ad403", pins=pins,
        production_pins=len(protected), historical_stat_identities=historical(), tests=TESTS,
        source_payload_reads=0, native_calls_authorized=0,
        command_seconds=getattr(SUCCESSOR, "COMMAND_SECONDS", 300),
        total_seconds=getattr(SUCCESSOR, "TOTAL_SECONDS", 600),
        grant_seconds=getattr(SUCCESSOR, "GRANT_SECONDS", 600),
        scratch_inventory=[str(SCRATCH.relative_to(ROOT))], resources=before,
        preparation_seconds=time.monotonic() - start)
    entry.update(successor)
    if hasattr(SUCCESSOR, "prepare_sealed"):
        entry["input_reuse"] = SUCCESSOR.prepare_sealed(LANE, entry)
    if SUCCESSOR is not None and hasattr(SUCCESSOR, "pack_entry"):
        entry = SUCCESSOR.pack_entry(entry, ROOT)
        entry["otherentryfields"]["preparation_seconds"] = time.monotonic() - start
    save(LANE / "entry.json", entry)
    return dict(status="SEALED_PURE_ONLY", source_pins=len(pins), tests=len(TESTS), resources=before)


def worker(action):
    from .cold165.guard import NativeDeny, audit, forbidden_module, STATE
    from .fxnative165.read_guard import RetainedReadGuard
    from .limited165.guard import ExecutionDeny
    entry = load(LANE / "entry.json")
    for n, h in entry["pins"].items():
        if digest(ROOT / n) != h: raise ValueError("WORKER_SOURCE_CHANGED")
    if any(forbidden_module(n) for n in sys.modules): raise ValueError("NATIVE_ALREADY_LOADED")
    sys.meta_path.insert(0, NativeDeny(entry["pins"]))
    sys.addaudithook(audit)
    io_guard = RetainedReadGuard(ROOT / ".maturin", (LANE, SCRATCH)).install()
    execution = ExecutionDeny(ROOT).install()
    try:
        if action == "diagnostic":
            result = SUCCESSOR.diagnostic(LANE)
            code = 0
        elif action == "architecture":
            from tools.check_module_architecture import validate_architecture
            violations = validate_architecture()
            code = int(bool(violations))
            result = dict(status="PASS" if not code else "FAIL_RETAINED", violations=violations)
        else:
            import pytest
            reports, roster, journals = [], [], []
            journal_controls = None
            if action == "tests" and getattr(SUCCESSOR, "DURABLE_NODE_RESULTS", False):
                from .node165_journal import self_check
                journal_controls = self_check(SCRATCH / "journal-controls")
            class Capture:
                def pytest_collection_modifyitems(self, session, config, items):
                    roster.extend(i.nodeid for i in items)
                    if action == "tests" and roster != load(LANE / "collect/result.json")["roster"]:
                        raise RuntimeError("SEALED_COLLECTION_DRIFT")
                    if action == "tests" and getattr(SUCCESSOR, "DURABLE_NODE_RESULTS", False):
                        from .node165_journal import NodeJournal
                        journals.append(NodeJournal(LANE / action / "nodes.jsonl", roster,
                            entry_sha256=digest(LANE / "entry.json"),
                            collection_sha256=digest(LANE / "collect/result.json.gz")))
                def pytest_runtest_logreport(self, report):
                    reports.append(dict(nodeid=report.nodeid, when=report.when, outcome=report.outcome))
                    if journals:
                        journals[0].append(report.nodeid, report.when, report.outcome)
            argv = ["-q", "-x", "-o", "addopts=", "-p", "no:cacheprovider", "--basetemp", str(SCRATCH / action),
                    "--junitxml", str(LANE / action / "junit.xml"), *entry["tests"]]
            if action == "collect": argv.insert(0, "--collect-only")
            try:
                code = int(pytest.main(argv, plugins=[Capture()]))
            finally:
                for journal in journals:
                    journal.close()
            bad = [r for r in reports if r["outcome"] != "passed"]
            code = code or int(bool(bad))
            result = dict(status="PASS" if not code else "FAIL_RETAINED", cases=len(roster), roster=roster,
                          reports=reports, bad_reports=bad, tests_executed=action == "tests")
            if journals:
                result["durable_progress"] = journals[0].reconcile(reports, require_complete=not code)
                result["journal_controls"] = journal_controls
            if getattr(SUCCESSOR, "COMPRESS_JUNIT", False):
                from .node165_journal import compress_junit
                result["junit"] = compress_junit(LANE / action / "junit.xml")
            if action == "tests" and not code and hasattr(SUCCESSOR, "after_tests"):
                result["preparation"] = SUCCESSOR.after_tests(LANE)
        state = execution.snapshot()
        if any(forbidden_module(n) for n in sys.modules) or io_guard.denied or execution.denied or any(STATE.values()):
            raise ValueError("PURE_BOUNDARY_VIOLATED")
        result.update(native_imports=0, financial_calls=0, retained_payload_opens=0,
                      boundary_state=STATE, execution_guard=state, denied_io=io_guard.denied)
        save(LANE / action / "result.json", result)
        return code
    finally:
        execution.close()


def spent():
    entry = load(LANE / "entry.json")
    return (entry["preparation_seconds"] + entry.get("carried_upper_seconds", 0)
            + sum(load(p)["seconds"] for p in LANE.glob("*/receipt.json")))


def run(action):
    entry = verify()
    if action in {"collect", "tests", "architecture"} and hasattr(SUCCESSOR, "gate_admission"):
        SUCCESSOR.gate_admission(LANE)
    previous = [load(p) for p in LANE.glob("*/receipt.json")]
    if any(r["status"] != "PASS" for r in previous) or (LANE / action).exists(): raise ValueError("FAIL_STOP_NO_RETRY")
    if action not in {"collect", "diagnostic"} and not (LANE / "collect/receipt.json").exists(): raise ValueError("COLLECT_FIRST")
    if action == "architecture" and not (LANE / "tests/receipt.json").exists(): raise ValueError("TESTS_FIRST")
    charged = spent()
    new_charge = charged - entry.get("carried_upper_seconds", 0)
    timeout = min(entry["command_seconds"], entry["total_seconds"] - charged - 30,
                  entry.get("grant_seconds", entry["total_seconds"]) - new_charge - 30)
    if timeout <= 0: raise ValueError("BUDGET_EXHAUSTED")
    out = LANE / action; out.mkdir()
    SCRATCH.mkdir(exist_ok=True)
    cmd = [sys.executable, "-B", "-m", "tools.q121_runtime.actual165_control", "worker", "--action", action]
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src") + os.pathsep + str(ROOT), PYTHONDONTWRITEBYTECODE="1",
        PYTHONNOUSERSITE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", TMPDIR=str(SCRATCH),
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    save(out / "intent.json", dict(command=cmd, timeout_seconds=timeout, entry_sha256=digest(LANE / "entry.json")))
    start, peak, error = time.monotonic(), 0, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121165-actual-pure",
                       command=cmd, inherit_to_child=True) as owner:
        with (out / "command.log").open("x") as log:
            child = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                     start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    peak = max(peak, owned_rss(os.getpid())); resources()
                    if peak > getattr(SUCCESSOR, "RSS_BYTES", 2 * 1024**3) or time.monotonic() - start > timeout:
                        raise RuntimeError("TIME_RSS_GUARD")
                    time.sleep(.1)
            except BaseException as failure:
                error = repr(failure)
            finally:
                if child.poll() is None: os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        try: verify(enforce_resources=False)
        except BaseException as failure: error = repr(failure)
        final_resources = resources(enforce=False)
        if not final_resources["limits_passed"]: error = error or "ACTUAL_SOURCE_RESOURCE_GUARD"
        result = dict(status="PASS" if not code and error is None else "FAIL_RETAINED", returncode=code,
                      error=error, seconds=time.monotonic() - start, peak_owned_rss_bytes=peak,
                      log_sha256=digest(out / "command.log"), resources=final_resources)
        save(out / "receipt.json", result)
    return result


def cleanup():
    import shutil
    from .cleanup import host_owners
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121165-actual-cleanup", command=[__file__]):
        entry = verify(enforce_resources=False); before = resources(enforce=False)
        if not any(LANE.glob("*/receipt.json")): raise ValueError("WORKER_TERMINAL_REQUIRED")
        if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH: raise ValueError("SCRATCH_IDENTITY")
        subprocess.run(["git", "check-ignore", "-q", str(SCRATCH.relative_to(ROOT))], cwd=ROOT, check=True)
        pids, busy = host_owners([SCRATCH])
        if busy: raise ValueError("HOST_SCRATCH_OWNERS")
        protected = {str(p.relative_to(ROOT)): digest(p) for p in LANE.rglob("*") if p.is_file()}
        logical = scratch_bytes(SCRATCH)
        if SCRATCH.exists(): shutil.rmtree(SCRATCH)
        verify(enforce_resources=False)
        if any(digest(ROOT / n) != h for n, h in protected.items()): raise ValueError("EVIDENCE_CHANGED")
        after = resources(enforce=False)
        result = dict(status="PASS", host_pids_checked=pids, busy=busy, source_pins=len(entry["pins"]),
            protected_evidence_files=len(protected), removed_paths=[str(SCRATCH.relative_to(ROOT))],
            removed_logical_bytes=logical, observed_free_delta_bytes=after["free_bytes"] - before["free_bytes"],
            resources=after, historical_payload_integrity="STAT_ONLY_NO_PAYLOAD_OPEN", charged_seconds_before_cleanup=spent())
        save(LANE / "cleanup.json", result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("seal", "collect", "tests", "architecture", "diagnostic", "worker", "cleanup"))
    parser.add_argument("--action", choices=("collect", "tests", "architecture", "diagnostic"))
    args = parser.parse_args()
    if args.command == "worker": return worker(args.action)
    value = seal() if args.command == "seal" else cleanup() if args.command == "cleanup" else run(args.command)
    print(json.dumps(value, sort_keys=True))
    return int(value["status"] == "FAIL_RETAINED")


if __name__ == "__main__": raise SystemExit(main())
