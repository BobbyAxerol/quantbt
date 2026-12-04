"""One finite successor: preparation, exact installations, gated runtime, cleanup."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import traceback

from . import night168_package as p
from .night_stage import save, scratch_allocated
from .owner import runtime_owner
from .qualify import owned_rss

ROOT = p.ROOT
START = 1794585700
DEADLINE = START + 3600
PHASE = ROOT / ".maturin/q121-16-8/attempt-001"
LANE = PHASE / "runtime-successor-01"
SCRATCH = PHASE / "scratch/runtime-successor-01"
EXTERNAL = Path("/tmp/quantbt-q121-runtime-successor")
SOURCE = PHASE / "source-prep-01"
TESTS = ("tests/tools/test_runtime_driver.py", "tests/tools/test_runtime_pexec.py",
         "tests/tools/test_runtime_installed.py")
SOURCES = ("tools/q121_runtime/runtime_driver.py", "tools/q121_runtime/runtime_stage.py",
           "tools/q121_runtime/runtime_pexec.py", "tools/q121_runtime/runtime_installed.py",
           "docs/upgrades/q121-16/RUNTIME_SUCCESSOR_REGISTRATION.md", *TESTS)
ORDER = ("collect", "pure", "architecture", "stage-wheel", "stage-sdist",
         "identity-wheel", "identity-sdist", "pexec", "installed-wheel", "installed-sdist")
TIMEOUT = dict(zip(ORDER, (30, 90, 30, 45, 45, 30, 30, 30, 180, 180)))
WORKER_MODULE = "tools.q121_runtime.runtime_driver"
OUTPUT_ADMISSION = None


def resources(*, opening=False):
    fs = os.statvfs(ROOT)
    ram = next(int(x.split()[1]) * 1024 for x in Path("/proc/meminfo").read_text().splitlines()
               if x.startswith("MemAvailable:"))
    result = dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available=ram, retained_bytes=scratch_allocated(LANE),
        scratch_bytes=scratch_allocated(SCRATCH) + scratch_allocated(EXTERNAL))
    if (LANE / "entry.json").is_file():
        result["package_retained_bytes"] = result["retained_bytes"] + json.loads(
            (LANE / "entry.json").read_bytes())["prior_package_retained_bytes"]
        p.require(result["package_retained_bytes"] <= 512 * 1024**2, "RUNTIME_PACKAGE_RETENTION_GUARD")
    p.require(time.time() < DEADLINE, "RUNTIME_DEADLINE")
    p.require(result["free_bytes"] >= 5 * 1024**3 + 576 * 1024**2
        and result["free_inodes"] >= 10000 and ram >= (2560 if opening else 512) * 1024**2
        and result["retained_bytes"] <= 64 * 1024**2
        and result["scratch_bytes"] <= 512 * 1024**2, "RUNTIME_RESOURCE_GUARD")
    return result


def entry():
    result = json.loads((LANE / "entry.json").read_bytes())
    for name, expected in result["pins"].items():
        p.require(p.digest(ROOT / name) == expected, "RUNTIME_SOURCE_PIN_CHANGED: " + name)
    for name, expected in result["inputs"].items():
        p.require(p.digest(SOURCE / name) == expected, "RUNTIME_INPUT_CHANGED: " + name)
    for name, expected in result["artifacts"].items():
        p.require(p.digest(Path(name)) == expected, "RUNTIME_ARTIFACT_CHANGED")
    return result


def seal():
    p.require(Path(sys.executable).absolute() == ROOT / ".venv/bin/python", "EXACT_REPO_INTERPRETER")
    resources(opening=True)
    p.require(not LANE.exists() and not SCRATCH.exists() and not EXTERNAL.exists(),
              "RUNTIME_CREATE_ONLY_NO_RETRY")
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], check=True, cwd=ROOT)
    p.require(p.digest(SOURCE / "entry.json") ==
        "12f8721417cce8fd01a7b170a46b40ccaeaa45954c8b7dfa6c30dc86fff34932", "EXACT_SOURCE_PREPARATION_SEAL")
    original = json.loads((SOURCE / "entry.json").read_bytes())
    for item in original["inputs"]:
        p.require(p.digest(SOURCE / item["name"]) == item["sha256"], "FROZEN_SOURCE_INPUT_CHANGED")
    pins = dict(original["pins"])
    pins.update({n: p.digest(ROOT / n) for n in SOURCES})
    p.require(all(p.digest(ROOT / n) == h for n, h in pins.items()), "RUNTIME_FROZEN_SOURCE_DRIFT")
    inputs = {n: p.digest(SOURCE / n) for n in ("entry.json", "telemetry-contract.json",
        "pexec-request.json", "pexec-expected.json", "installed-roster.json")}
    producer = PHASE / "night-n05-03/core-artifacts.json"
    p.require(p.digest(producer) == "7566b1fdc86d8e3646d3502c9c235d63d48327ae6d20b2ca68da9f2bbbd3e818",
              "EXACT_ARTIFACT_PRODUCER")
    artifacts = {v["path"]: v["sha256"] for v in json.loads(producer.read_bytes())["artifacts"].values()}
    artifacts[str(p.NATIVE)] = p.NATIVE_SHA256
    artifacts[str(producer)] = p.digest(producer)
    p.require(all(p.digest(Path(n)) == h for n, h in artifacts.items()), "RUNTIME_ARTIFACT_CUSTODY")
    prior_retained = scratch_allocated(SOURCE) + sum(scratch_allocated(q)
        for n in (5, 6, 7, 8) for q in (ROOT / f".maturin/q121-16-{n}/attempt-001").glob("night-n0*-*"))
    p.require(prior_retained + 64 * 1024**2 <= 512 * 1024**2, "RUNTIME_PACKAGE_FORECAST")
    LANE.mkdir(); SCRATCH.mkdir(); EXTERNAL.mkdir()
    for name in ("home", "tmp", "cache"):
        (SCRATCH / name).mkdir()
    payload = dict(schema="quantbt.runtime_successor.v1", status="SEALED_NOT_EXECUTED",
        start_utc=datetime.fromtimestamp(START, timezone.utc).isoformat(),
        deadline_utc=datetime.fromtimestamp(DEADLINE, timezone.utc).isoformat(),
        pins=pins, inputs=inputs, artifacts=artifacts, resources=resources(), metadata_seconds_allowance=45,
        prior_package_retained_bytes=prior_retained,
        max_proposals=24, max_financial_invocations=47,
        cleanup_inventory=[str(SCRATCH), str(EXTERNAL / "wheel"), str(EXTERNAL / "sdist")])
    if OUTPUT_ADMISSION is not None:
        payload["output_admission"] = OUTPUT_ADMISSION
    save(LANE / "entry.json", payload)
    return dict(status="SEALED", pins=len(pins), financial_calls=0)


def environment():
    return dict(PATH=os.environ.get("PATH", os.defpath), HOME=str(SCRATCH / "home"),
        LANG="C.UTF-8", LC_ALL="C.UTF-8", XDG_CACHE_HOME=str(SCRATCH / "cache"),
        PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", MPLBACKEND="Agg",
        TMPDIR=str(SCRATCH / "tmp"), MPLCONFIGDIR=str(SCRATCH / "cache/matplotlib"),
        NUMBA_CACHE_DIR=str(SCRATCH / "cache/numba"),
        QUANTBT_RUNTIME_LANE=str(LANE), QUANTBT_RUNTIME_SCRATCH=str(SCRATCH),
        UV_OFFLINE="1", UV_NO_CONFIG="1", UV_PYTHON_DOWNLOADS="never", PIP_NO_INDEX="1")


def worker(kind):
    entry()
    lock = (ROOT / ".maturin/q121-runtime-owner.lock").stat()
    inherited = False
    for path in Path("/proc/self/fd").iterdir():
        try:
            info = os.fstat(int(path.name))
        except OSError:
            continue
        inherited |= (info.st_dev, info.st_ino) == (lock.st_dev, lock.st_ino)
    p.require(inherited, "RUNTIME_INHERITED_OWNER_REQUIRED")
    if kind in {"collect", "pure"}:
        from .sourceprep_driver import NoRuntime, no_io
        sys.meta_path.insert(0, NoRuntime())
        sys.addaudithook(no_io)
        import pytest
        args = ["-q", "-x", "--noconftest", "-p", "no:cacheprovider",
                *(str(ROOT / name) for name in TESTS)]
        args += ["--collect-only"] if kind == "collect" else ["--basetemp", str(SCRATCH / "pytest"),
            "--junitxml", str(LANE / "pure-junit.xml")]
        return int(pytest.main(args))
    if kind == "architecture":
        import runpy
        sys.argv = [str(ROOT / "tools/check_module_architecture.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
    else:
        from .runtime_stage import stage
        stage(kind.removeprefix("stage-"))
    return 0


def admission(kind, receipts, now):
    p.require(kind in ORDER, "RUNTIME_EXPLICIT_WORK_KIND")
    index = ORDER.index(kind)
    p.require(set(receipts) == set(ORDER[:index]), "RUNTIME_NO_RETRY_OR_MISSING_GATE")
    p.require(all(r["status"] == "PASS" for r in receipts.values()), "RUNTIME_FIRST_ERROR_STOP")
    remaining = sum(TIMEOUT[g] for g in ORDER[index:])
    p.require(sum(r["seconds"] for r in receipts.values()) + remaining + 135 <= 900,
              "RUNTIME_COMMAND_BUDGET")
    group = ORDER[:3] if index < 3 else ORDER[3:7] if index < 7 else (kind,)
    ceiling = 300 if index < 3 else 120 if index < 7 else TIMEOUT[kind]
    p.require(sum(receipts[g]["seconds"] for g in group if g in receipts) + TIMEOUT[kind] <= ceiling,
              "RUNTIME_COMPONENT_COMMAND_BUDGET")
    p.require(now + remaining + 135 < DEADLINE, "RUNTIME_WALL_ADMISSION")


def command(kind):
    entry(); resources()
    receipts = {d.parent.name: json.loads(d.read_bytes()) for d in (LANE / "commands").glob("*/receipt.json")}
    admission(kind, receipts, time.time())
    out = LANE / "commands" / kind
    p.require(not out.exists(), "RUNTIME_ATTEMPT_ALREADY_DEBITED")
    out.mkdir(parents=True)
    if kind.startswith("identity-") or kind.startswith("installed-") or kind == "pexec":
        action, _, target = kind.partition("-")
        target = target or "wheel"
        resultdir = LANE / ("output-" + kind); resultdir.mkdir()
        cmd = [sys.executable, "-I", "-B", str(ROOT / "tools/q121_runtime/runtime_installed.py"),
            "--action", action, "--target", str(EXTERNAL / target / "site"),
            "--output", str(resultdir), "--checkout", str(ROOT)]
    else:
        cmd = [sys.executable, "-B", "-m", WORKER_MODULE, "worker", "--kind", kind]
    save(out / "intent.json", dict(command=cmd, timeout=TIMEOUT[kind], resources=resources(),
        wall_started=time.time(), no_retry=True))
    started, peak, error, code = time.monotonic(), 0, None, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="runtime-successor-01",
                       command=cmd, inherit_to_child=True) as owner:
        with (out / "console.log").open("x") as stream:
            child = subprocess.Popen(cmd, cwd=SCRATCH, env=environment(), stdout=stream,
                stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    resources(); peak = max(peak, owned_rss(os.getpid()))
                    p.require(peak <= 2 * 1024**3 and time.monotonic() - started <= TIMEOUT[kind],
                              "RUNTIME_TIME_RSS_GUARD")
                    time.sleep(.1)
            except BaseException:
                error = traceback.format_exc()
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        try:
            entry(); resources()
        except BaseException:
            error = error or traceback.format_exc()
        result = dict(status="PASS" if code == 0 and error is None else "FAIL_RETAINED",
            seconds=time.monotonic() - started, exit_code=code, peak_owned_rss=peak, error=error)
        save(out / "receipt.json", result)
    return result


def cleanup():
    from .cleanup import host_owners
    started = time.monotonic()
    entry()
    roots = [SCRATCH, EXTERNAL / "wheel", EXTERNAL / "sdist"]
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="runtime-successor-cleanup", command=[__file__]):
        for path in roots:
            p.canonical(path)
        pids, busy = host_owners(roots)
        p.require(not busy, "RUNTIME_CLEANUP_BUSY")
        protected = {str(q): p.digest(q) for q in LANE.rglob("*") if q.is_file()}
        before = shutil.disk_usage(ROOT).free
        allocated_before = sum(scratch_allocated(q) for q in roots)
        preserved_partial = []
        preserved_bytes = 0
        held = []
        for kind in ("wheel", "sdist"):
            work = EXTERNAL / kind
            if work.exists() and not (LANE / ("installed-" + kind + ".json")).exists():
                size = scratch_allocated(work)
                if scratch_allocated(LANE) + size + 64 * 1024 <= 64 * 1024**2:
                    work.rename(LANE / ("partial-install-" + kind))
                    preserved_partial.append(kind)
                    preserved_bytes += size
                else:
                    held.append(str(work))
        for q in roots:
            if q.exists() and str(q) not in held:
                shutil.rmtree(q)
        if EXTERNAL.exists() and not held:
            EXTERNAL.rmdir()
        entry()
        p.require(all(p.digest(Path(q)) == h for q, h in protected.items()), "RUNTIME_CUSTODY_CHANGED")
        result = dict(status="HOLD_PARTIAL_INSTALL_CUSTODY" if held else "PASS_SCOPED_CLEANUP",
            host_pids_checked=pids, busy=busy, held_roots=held,
            preserved_partial_installations=preserved_partial,
            preserved_partial_bytes=preserved_bytes, protected_files=len(protected),
            removed_allocated_bytes=allocated_before - preserved_bytes - sum(scratch_allocated(Path(q)) for q in held),
            observed_free_delta_bytes=shutil.disk_usage(ROOT).free - before,
            scratch_remaining_bytes=sum(scratch_allocated(q) for q in roots), seconds=time.monotonic() - started)
        save(LANE / "cleanup.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "cleanup", "worker", *ORDER))
    parser.add_argument("--kind", choices=ORDER)
    args = parser.parse_args()
    if args.action == "worker":
        raise SystemExit(worker(args.kind))
    result = seal() if args.action == "seal" else cleanup() if args.action == "cleanup" else command(args.action)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(int(result.get("status") == "FAIL_RETAINED"))
