"""One finite WFO source-only window; no financial launch or retry surface."""
import argparse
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

from .night_stage import ROOT, save, scratch_allocated
from .owner import runtime_owner
from .qualify import owned_rss

START, DEADLINE = 1794588360, 1794590160
PHASE = ROOT / ".maturin/q121-16-8/attempt-001"
LANE, SCRATCH = PHASE / "wfo-source-01", PHASE / "scratch/wfo-source-01"
OLD = PHASE / "runtime-bounds-source-01"
SOURCES = ("tools/q121_runtime/runtime_installed.py", "tools/q121_runtime/runtime_dtype.py",
    "tools/q121_runtime/runtime_wfo_bounds.py", "tools/q121_runtime/wfo_source_driver.py",
    "tests/tools/test_runtime_installed.py", "tests/tools/test_runtime_dtype.py",
    "tests/tools/test_runtime_wfo_bounds.py", "docs/upgrades/q121-16/WFO_SOURCE_REGISTRATION.md")
TESTS = tuple(n for n in SOURCES if n.startswith("tests/"))
TIMEOUT = dict(collect=20, pure=60, analyze=15, architecture=15)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resources():
    fs = os.statvfs(ROOT)
    ram = next(int(x.split()[1]) * 1024 for x in Path("/proc/meminfo").read_text().splitlines()
               if x.startswith("MemAvailable:"))
    prior = sum(scratch_allocated(PHASE / n) for n in ("runtime-successor-01", "runtime-bounds-source-01"))
    result = dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available=ram, retained_bytes=prior + scratch_allocated(LANE), scratch_bytes=scratch_allocated(SCRATCH))
    if (time.time() >= DEADLINE or result["free_bytes"] < 5 * 1024**3 + 576 * 1024**2
            or result["free_inodes"] < 10000 or ram < 512 * 1024**2
            or result["retained_bytes"] > 64 * 1024**2 or result["scratch_bytes"] > 512 * 1024**2):
        raise ValueError("WFO_SOURCE_RESOURCE_OR_DEADLINE")
    return result


def prepare():
    resources()
    if LANE.exists() or SCRATCH.exists():
        raise ValueError("CREATE_ONLY_NO_RETRY")
    previous = json.loads((OLD / "commands/pure/intent.json").read_bytes())["pins"]
    if any(digest(ROOT / n) != h for n, h in previous.items()):
        raise ValueError("QUALIFIED_PREDECESSOR_SOURCE_CHANGED")
    LANE.mkdir(); SCRATCH.mkdir()
    from .campaign164_store import write_file
    for name in ("tools/q121_runtime/runtime_installed.py", "tests/tools/test_runtime_installed.py"):
        write_file(LANE, "original-" + Path(name).name, (ROOT / name).read_bytes())
    save(LANE / "registration.json", dict(start=START, deadline=DEADLINE, resources=resources(),
        prior_pins=previous, no_finance=True, cleanup_inventory=[str(SCRATCH)]))
    return dict(status="PRESERVED_SOURCE_ONLY", native_calls=0)


def pins():
    previous = dict(json.loads((LANE / "registration.json").read_bytes())["prior_pins"])
    for name in ("tools/q121_runtime/runtime_installed.py", "tests/tools/test_runtime_installed.py"):
        previous.pop(name)
    if any(digest(ROOT / n) != h for n, h in previous.items()):
        raise ValueError("UNRELATED_SOURCE_CHANGED")
    previous.update({n: digest(ROOT / n) for n in SOURCES})
    return previous


def worker(kind):
    from .sourceprep_driver import NoRuntime, no_io
    sys.meta_path.insert(0, NoRuntime())
    sys.addaudithook(no_io)
    if kind == "analyze":
        from .runtime_wfo_bounds import analyze
        from .runtime_installed import fixture_bounds
        value = analyze(ROOT, ROOT / "src")
        value["runtime_reservations_not_proof"] = fixture_bounds(ROOT, ROOT / "src")
        save(LANE / "field-bounds.json", value)
        return 0
    if kind == "architecture":
        sys.argv = [str(ROOT / "tools/check_module_architecture.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
        return 0
    import pytest
    args = ["-q", "-x", "--noconftest", "-p", "no:cacheprovider", *(str(ROOT / n) for n in TESTS)]
    args += ["--collect-only"] if kind == "collect" else ["--basetemp", str(SCRATCH / "pytest"),
        "--junitxml", str(LANE / "pure-junit.xml")]
    return int(pytest.main(args))


def command(kind):
    resources(); source = pins()
    receipts = [json.loads(p.read_bytes()) for p in (LANE / "commands").glob("*/receipt.json")]
    if any(r["status"] != "PASS" for r in receipts):
        raise ValueError("FIRST_NEW_FAILURE_STOP")
    if sum(r["seconds"] for r in receipts) + TIMEOUT[kind] + 50 > 180:
        raise ValueError("WFO_SOURCE_COMMAND_BUDGET")
    if time.time() + TIMEOUT[kind] + 60 >= DEADLINE:
        raise ValueError("WFO_SOURCE_WALL_ADMISSION")
    out = LANE / "commands" / kind; out.mkdir(parents=True)
    cmd = [sys.executable, "-B", "-m", "tools.q121_runtime.wfo_source_driver", "worker", "--kind", kind]
    save(out / "intent.json", dict(command=cmd, pins=source, timeout=TIMEOUT[kind], resources=resources()))
    env = dict(PATH=os.environ.get("PATH", os.defpath), PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", TMPDIR=str(SCRATCH))
    started, peak, error = time.monotonic(), 0, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="wfo-source-only", command=cmd,
                       inherit_to_child=True) as owner:
        with (out / "console.log").open("x") as stream:
            child = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    resources(); peak = max(peak, owned_rss(os.getpid()))
                    if peak > 2 * 1024**3 or time.monotonic() - started > TIMEOUT[kind]:
                        raise ValueError("WFO_SOURCE_TIME_RSS_GUARD")
                    time.sleep(.1)
            except BaseException:
                error = traceback.format_exc()
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        if source != pins():
            error = error or "SOURCE_CHANGED_DURING_COMMAND"
        result = dict(status="PASS" if code == 0 and error is None else "FAIL_RETAINED", exit_code=code,
            error=error, seconds=time.monotonic() - started, peak_owned_rss=peak, financial_calls=0)
        save(out / "receipt.json", result)
    return result


def cleanup():
    from .cleanup import host_owners
    started = time.monotonic()
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="wfo-source-cleanup", command=[__file__]):
        if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH:
            raise ValueError("EXACT_REGISTERED_SCRATCH_REQUIRED")
        pids, busy = host_owners([SCRATCH])
        if busy:
            raise ValueError("SCRATCH_BUSY")
        protected = {str(p): digest(p) for p in LANE.rglob("*") if p.is_file()}
        source, before = pins(), shutil.disk_usage(ROOT).free
        removed = scratch_allocated(SCRATCH); shutil.rmtree(SCRATCH)
        if source != pins() or any(digest(Path(p)) != h for p, h in protected.items()):
            raise ValueError("WFO_SOURCE_CUSTODY_CHANGED")
        result = dict(status="PASS_CLEANUP_NOT_RUNTIME", host_pids_checked=pids, busy=busy,
            protected_files=len(protected), removed_allocated_bytes=removed,
            observed_free_delta_bytes=shutil.disk_usage(ROOT).free - before,
            scratch_remaining_bytes=scratch_allocated(SCRATCH), seconds=time.monotonic() - started)
        save(LANE / "cleanup.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "worker", "cleanup", *TIMEOUT))
    parser.add_argument("--kind", choices=TIMEOUT)
    args = parser.parse_args()
    if args.action == "worker":
        raise SystemExit(worker(args.kind))
    result = prepare() if args.action == "prepare" else cleanup() if args.action == "cleanup" else command(args.action)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(int(result.get("status") == "FAIL_RETAINED"))
