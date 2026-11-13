"""Finite source-only recovery; all command costs and prior failures retained."""
import argparse
import ast
import hashlib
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
import xml.etree.ElementTree as ET

from .night_stage import ROOT, save, scratch_allocated
from .owner import runtime_owner
from .qualify import owned_rss

START, DEADLINE = 1794587377, 1794588577
PHASE = ROOT / ".maturin/q121-16-8/attempt-001"
LANE = PHASE / "runtime-bounds-source-01"
SCRATCH = PHASE / "scratch/runtime-bounds-source-01"
OLD = PHASE / "runtime-successor-01"
TIMEOUT = dict(diagnose=10, refined=10, collect=10, pure=30, architecture=10)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resources():
    fs = os.statvfs(ROOT)
    ram = next(int(x.split()[1]) * 1024 for x in Path("/proc/meminfo").read_text().splitlines()
               if x.startswith("MemAvailable:"))
    state = dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail, ram_available=ram,
        retained_bytes=scratch_allocated(LANE) + scratch_allocated(OLD), scratch_bytes=scratch_allocated(SCRATCH))
    if (time.time() >= DEADLINE or state["free_bytes"] < 5 * 1024**3 + 576 * 1024**2
            or state["free_inodes"] < 10000 or ram < 512 * 1024**2
            or state["retained_bytes"] > 64 * 1024**2 or state["scratch_bytes"] > 512 * 1024**2):
        raise ValueError("BOUND_SOURCE_RESOURCE_OR_DEADLINE")
    return state


def prepare():
    resources()
    if LANE.exists() or SCRATCH.exists():
        raise ValueError("CREATE_ONLY_NO_RETRY")
    LANE.mkdir(); SCRATCH.mkdir()
    source = ROOT / "tools/q121_runtime/runtime_pexec.py"
    prior = json.loads((OLD / "entry.json").read_bytes())
    if digest(source) != prior["pins"]["tools/q121_runtime/runtime_pexec.py"]:
        raise ValueError("ORIGINAL_FAILURE_SOURCE_CHANGED")
    payload = source.read_bytes()
    from .campaign164_store import write_file
    write_file(LANE, "original-runtime-pexec.py", payload)
    save(LANE / "registration.json", dict(start=START, deadline=DEADLINE, resources=resources(),
        prior_commit="6eba15d", original_source_sha256=hashlib.sha256(payload).hexdigest(),
        no_finance=True, cleanup_inventory=[str(SCRATCH)]))
    return dict(status="PRESERVED_SOURCE_ONLY", new_finance=0)


def pins():
    old = json.loads((OLD / "entry.json").read_bytes())
    result = dict(old["pins"])
    result.pop("tools/q121_runtime/runtime_pexec.py")
    result.pop("tests/tools/test_runtime_pexec.py")
    if any(digest(ROOT / n) != h for n, h in result.items()):
        raise ValueError("UNRELATED_FROZEN_SOURCE_CHANGED")
    for name in ("tools/q121_runtime/bound_source_driver.py", "tools/q121_runtime/runtime_pexec.py",
                 "tools/q121_runtime/runtime_boundfix.py", "tests/tools/test_runtime_boundfix.py",
                 "tests/tools/test_runtime_pexec.py",
                 "docs/upgrades/q121-16/BOUND_RECOVERY_REGISTRATION.md"):
        path = ROOT / name
        if path.is_file():
            result[name] = digest(path)
    return result


def roster():
    """Preserve the old test bytes before its unexecuted assertion is corrected."""
    from .campaign164_store import write_file
    path = ROOT / "tests/tools/test_runtime_pexec.py"
    original = json.loads((OLD / "entry.json").read_bytes())["pins"][str(path.relative_to(ROOT))]
    if digest(path) != original:
        raise ValueError("ORIGINAL_FAILED_TEST_BYTES_REQUIRED")
    write_file(LANE, "original-runtime-pexec-test.py", path.read_bytes())
    tests = [row for row in (OLD / "commands/collect/console.log").read_text().splitlines()
             if row.startswith("tests/tools/") and "::" in row]
    cases = ET.parse(OLD / "pure-junit.xml").getroot().findall(".//testcase")
    passed = {c.attrib["classname"].replace(".", "/") + ".py::" + c.attrib["name"]
              for c in cases if c.find("failure") is None and c.find("error") is None}
    if len(tests) != 63 or len(passed) != 17 or not passed <= set(tests):
        raise ValueError("EXACT_PRIOR_TEST_ROSTER_REQUIRED")
    ast_pins = {}
    for node in passed:
        filename, name = node.split("::", 1)
        name = name.split("[", 1)[0]
        tree = ast.parse((ROOT / filename).read_bytes())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        ast_pins[node] = hashlib.sha256(ast.dump(fn, include_attributes=False).encode()).hexdigest()
    save(LANE / "remaining-tests.json", dict(reused_nodes=sorted(passed), reused_ast_pins=ast_pins,
        remaining_nodes=[str(ROOT / n.split("::", 1)[0]) + "::" + n.split("::", 1)[1]
                         for n in tests if n not in passed]))
    return dict(status="EXACT_ROSTER_PRESERVED", reused=17, remaining=46)


def worker(kind):
    from .sourceprep_driver import NoRuntime, no_io
    sys.meta_path.insert(0, NoRuntime())
    sys.addaudithook(no_io)
    if kind in {"diagnose", "refined"}:
        from .runtime_boundfix import diagnose, refined
        save(LANE / ("diagnosis.json" if kind == "diagnose" else "refined.json"),
             diagnose() if kind == "diagnose" else refined())
        return 0
    if kind == "architecture":
        sys.argv = [str(ROOT / "tools/check_module_architecture.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
        return 0
    import pytest
    suite = json.loads((LANE / "remaining-tests.json").read_bytes())
    args = ["-q", "-x", "--noconftest", "-p", "no:cacheprovider", *suite["remaining_nodes"],
        str(ROOT / "tests/tools/test_runtime_boundfix.py")]
    args += ["--collect-only"] if kind == "collect" else ["--basetemp", str(SCRATCH / "pytest"),
        "--junitxml", str(LANE / "pure-junit.xml")]
    return int(pytest.main(args))


def command(kind):
    resources()
    receipts = [json.loads(q.read_bytes()) for q in (LANE / "commands").glob("*/receipt.json")]
    if any(r["status"] != "PASS" for r in receipts):
        raise ValueError("FIRST_NEW_FAILURE_STOPS")
    if sum(r["seconds"] for r in receipts) + TIMEOUT[kind] + 40 > 120:
        raise ValueError("COMMAND_BUDGET_WITH_METADATA_CLEANUP")
    source = pins()
    out = LANE / "commands" / kind
    out.mkdir(parents=True)
    cmd = [sys.executable, "-B", "-m", "tools.q121_runtime.bound_source_driver", "worker", "--kind", kind]
    save(out / "intent.json", dict(command=cmd, pins=source, timeout=TIMEOUT[kind], resources=resources()))
    started, peak, error = time.monotonic(), 0, None
    env = dict(PATH=os.environ.get("PATH", os.defpath), PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", TMPDIR=str(SCRATCH))
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="bound-source-only",
                       command=cmd, inherit_to_child=True) as owner:
        with (out / "console.log").open("x") as stream:
            child = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    resources(); peak = max(peak, owned_rss(os.getpid()))
                    if peak > 2 * 1024**3 or time.monotonic() - started > TIMEOUT[kind]:
                        raise ValueError("SOURCE_TIME_RSS_GUARD")
                    time.sleep(.1)
            except BaseException:
                error = traceback.format_exc()
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        if any(digest(ROOT / n) != h for n, h in source.items()):
            error = error or "SOURCE_MUTATED_DURING_COMMAND"
        result = dict(status="PASS" if code == 0 and error is None else "FAIL_RETAINED", exit_code=code,
            error=error, seconds=time.monotonic() - started, peak_owned_rss=peak, financial_calls=0)
        save(out / "receipt.json", result)
    return result


def cleanup():
    from .cleanup import host_owners
    started = time.monotonic()
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="bound-source-cleanup", command=[__file__]):
        if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH:
            raise ValueError("EXACT_REGISTERED_SCRATCH_REQUIRED")
        pids, busy = host_owners([SCRATCH])
        if busy:
            raise ValueError("SCRATCH_BUSY")
        protected = {str(p): digest(p) for p in LANE.rglob("*") if p.is_file()}
        source = pins(); before = shutil.disk_usage(ROOT).free
        removed = scratch_allocated(SCRATCH)
        shutil.rmtree(SCRATCH)
        if any(digest(Path(n)) != h for n, h in protected.items()) or source != pins():
            raise ValueError("CUSTODY_CHANGED")
        result = dict(status="PASS_CLEANUP_NOT_RUNTIME", host_pids_checked=pids, busy=busy,
            protected_files=len(protected), removed_allocated_bytes=removed,
            observed_free_delta_bytes=shutil.disk_usage(ROOT).free - before,
            scratch_remaining_bytes=scratch_allocated(SCRATCH), seconds=time.monotonic() - started)
        save(LANE / "cleanup.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "roster", "worker", "cleanup", *TIMEOUT))
    parser.add_argument("--kind", choices=TIMEOUT)
    args = parser.parse_args()
    if args.action == "worker":
        raise SystemExit(worker(args.kind))
    result = prepare() if args.action == "prepare" else roster() if args.action == "roster" else cleanup() if args.action == "cleanup" else command(args.action)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(int(result.get("status") == "FAIL_RETAINED"))
