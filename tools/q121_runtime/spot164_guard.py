"""Bounded serial Stage1 owner; PURE tests/preflight confer no financial gate."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from . import qualify as q
from .owner import runtime_owner

ROOT = q.ROOT
PARENT = ROOT / ".maturin/q121-16-4/attempt-001"
LANE = PARENT / "stage1-pure"
SCRATCH = PARENT / "scratch/stage1-pure-pytest"
ADMISSION = ROOT / "docs/upgrades/q121-16-4/stage1_pure_admission.json"
PYTHON = "/root/bobby/pool_alpha/.venv/bin/python"
LIMITS = {"maximum_total_seconds": 600, "maximum_rss_bytes": 2 * 1024**3,
          "maximum_scratch_bytes": 64 * 1024**2, "maximum_entire_phase_retained_bytes": 128 * 1024**2}


def validate_grant(grant):
    if grant["status"] != "OWNER_APPROVED_CODE_AND_PURE_GATES_ONLY":
        raise ValueError("explicit Stage1 PURE grant required")
    for key, ceiling in LIMITS.items():
        if type(grant[key]) is not int or not 0 < grant[key] <= ceiling:
            raise ValueError("unapproved PURE ceiling: " + key)
    for key in ("maximum_workers", "numeric_threads"):
        if type(grant[key]) is not int or grant[key] != 1:
            raise ValueError("serial one-thread PURE grant required")
    for key in ("maximum_native_sessions", "maximum_network_requests", "maximum_native_restorations", "maximum_builds"):
        if type(grant[key]) is not int or grant[key] != 0:
            raise ValueError("Stage1 permits zero native/network/build operations")
    if (grant["allowed_roles"] != ["tests", "preflight"] or grant["evidence_root"] != str(LANE.relative_to(ROOT))
            or grant["scratch_roots"] != [str(SCRATCH.relative_to(ROOT))]):
        raise ValueError("unregistered PURE roles/evidence/scratch roots")
    for key, floor in (("minimum_disk_reserve_bytes", 5 * 1024**3),
                       ("incremental_peak_forecast_bytes", 512 * 1024**2),
                       ("minimum_available_ram_bytes", 512 * 1024**2), ("minimum_free_inodes", 10_000)):
        if type(grant[key]) is not int or grant[key] < floor:
            raise ValueError("unapproved PURE resource floor: " + key)
    return grant


def used_seconds():
    used = 0.
    commands_dir = LANE / "commands"
    for output in sorted(commands_dir.iterdir()) if commands_dir.exists() else ():
        entry = output / "entry.json"
        if output.is_symlink() or not output.is_dir() or entry.is_symlink() or not entry.is_file():
            raise ValueError("nonterminal prior PURE owner; missing entry")
        receipt = entry.with_name("receipt.json")
        if not receipt.is_file() or receipt.is_symlink():
            raise ValueError("nonterminal prior PURE owner; no automatic retry")
        cost = json.loads(receipt.read_bytes())["wall_seconds"]
        if type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0:
            raise ValueError("unknown prior PURE cost")
        used += cost
    return used


def roster():
    paths = sorted((ROOT / "tests/tools").glob("test_spot164_*.py"))
    if not paths or any(p.is_symlink() or not p.is_file() for p in paths):
        raise ValueError("nonempty real fixed PURE test roster required")
    return [str(p.relative_to(ROOT)) for p in paths]


def source_pins():
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z",
        "--", "src", "rust", "tools", "tests", str(ADMISSION.relative_to(ROOT))], cwd=ROOT).decode().split("\0")
    paths = sorted(set(filter(None, names)) | {str(ADMISSION.relative_to(ROOT))})
    if any((ROOT / p).is_symlink() or not (ROOT / p).is_file() for p in paths):
        raise ValueError("missing/symlinked PURE source pin")
    return {p: q.digest(ROOT / p) for p in paths}


def financial_custody():
    snapshot = {}
    for name, count in (("native-session-intents", 16), ("traded-financing/native-session-intents", 4),
                        ("long-campaign/native-session-intents", 9)):
        folder = PARENT / name
        paths = sorted(folder.iterdir()) if folder.is_dir() and not folder.is_symlink() else []
        if len(paths) != count or any(p.is_symlink() or not p.is_file() or p.suffix != ".json" for p in paths):
            raise ValueError("historical financial intent count changed: " + name)
        snapshot[name] = {p.name: q.digest(p) for p in paths}
    staging = (PARENT / "scratch/observation-v2-import",
               ROOT / ".maturin/q121-16-3/attempt-001/scratch/native-import-v5")
    if any(p.exists() or p.is_symlink() for p in staging):
        raise ValueError("PURE qualification requires absent native staging")
    return snapshot


def resources(grant):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch, retained = q.scratch_bytes(SCRATCH), q.retained_bytes(PARENT)
    if (fs.f_bavail * fs.f_frsize < grant["minimum_disk_reserve_bytes"] + grant["incremental_peak_forecast_bytes"]
            or fs.f_favail < grant["minimum_free_inodes"] or ram < grant["minimum_available_ram_bytes"]
            or scratch > grant["maximum_scratch_bytes"] or retained > grant["maximum_entire_phase_retained_bytes"]):
        raise ValueError("Stage1 PURE resource guard")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                available_ram_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def commands(role, out):
    if role not in ("tests", "preflight"):
        raise ValueError("unregistered PURE role")
    return [PYTHON, "-B", "-s", "-m", "tools.q121_runtime.spot164_pure", "--role", role,
            "--entry", str(out / "entry.json"), "--boundary", str(out / "boundary.json")]


def environment():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "Q121_", "QUANTBT_"))}
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
               PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", Q121_STAGE1_PURE_OWNER="APPROVED_SERIAL_GUARD",
               TMPDIR=str(SCRATCH), NUMBA_CACHE_DIR=str(SCRATCH / "numba"),
               MPLCONFIGDIR=str(SCRATCH / "matplotlib"), HYPOTHESIS_STORAGE_DIRECTORY=str(SCRATCH / "hypothesis"))
    env.update({k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                               "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS", "ARROW_NUM_THREADS")})
    return env


def run(args, lock_fd):
    grant = validate_grant(json.loads(ADMISSION.read_bytes()))
    prior = used_seconds()
    if prior >= grant["maximum_total_seconds"]:
        raise ValueError("aggregate PURE budget exhausted")
    start = time.monotonic()
    initial, custody, pins, tests = resources(grant), financial_custody(), source_pins(), roster()
    if args.role == "preflight":
        previous = [json.loads(p.read_bytes()) | dict(path=p) for p in (LANE / "commands").glob("*/entry.json")]
        previous = sorted((p for p in previous if p["role"] == "tests"), key=lambda p: p["captured_utc"])
        if not previous:
            raise ValueError("passing same-source PURE tests required before preflight")
        test_dir = previous[-1]["path"].parent
        test_result = json.loads((test_dir / "receipt.json").read_bytes())
        if (test_result["status"] != "PASS" or not test_result["source_unchanged"]
                or json.loads((test_dir / "source-pins.json").read_bytes()) != pins):
            raise ValueError("passing same-source PURE tests required before preflight")
    out = LANE / "commands" / args.name
    out.mkdir(parents=True, exist_ok=False)
    q.save(out / "source-pins.json", pins)
    entry = dict(role=args.role, command=commands(args.role, out), captured_utc=datetime.now(timezone.utc).isoformat(),
                 pure_boundary_required=True, test_roster=tests, source_pins_sha256=q.digest(out / "source-pins.json"),
                 admission_sha256=q.digest(ADMISSION), financial_intents=custody, initial_resources=initial,
                 prior_wall_seconds=prior, remaining_seconds=grant["maximum_total_seconds"] - prior,
                 pytest_basetemp=str(SCRATCH / (args.name + "-fixtures")), junit_path=str(out / "junit.xml"),
                 preflight_output=str(out / "gate.json"), financial_gate="NOT_AUTHORIZED")
    q.save(out / "entry.json", entry)
    code, peak, scratch_peak, reason, child = None, 0, 0, None, None
    try:
        if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH:
            raise ValueError("unsafe registered PURE scratch")
        SCRATCH.mkdir(parents=True, exist_ok=True)
        with (out / "command.log").open("x") as log:
            child = subprocess.Popen(entry["command"], cwd=ROOT, env=environment(), stdout=log,
                stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(lock_fd,))
            try:
                while child.poll() is None:
                    peak = max(peak, q.owned_rss(os.getpid()))
                    scratch_peak = max(scratch_peak, resources(grant)["scratch_bytes"])
                    if peak > grant["maximum_rss_bytes"] or prior + time.monotonic() - start >= grant["maximum_total_seconds"]:
                        raise ValueError("PURE RSS/aggregate wall guard")
                    time.sleep(.1)
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGTERM)
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
    except BaseException as error:
        reason = type(error).__name__ + ":" + str(error)
    checks, terminal = {}, {}
    try:
        checks = dict(source_unchanged=source_pins() == pins, financial_intents_unchanged=financial_custody() == custody,
                      roster_unchanged=roster() == tests)
        terminal = resources(grant)
        boundary = json.loads((out / "boundary.json").read_bytes())
        if boundary["violation_count"] != 0:
            raise ValueError("PURE boundary failed, including caught denied attempts")
        if boundary["status"] != "PASS_PURE_BOUNDARY":
            raise ValueError("PURE child failed; inspect command result, not a denied-operation claim")
        result_path = out / ("junit.xml" if args.role == "tests" else "gate.json")
        if result_path.is_symlink() or not result_path.is_file():
            raise ValueError("missing PURE role output")
    except BaseException as error:
        reason = reason or type(error).__name__ + ":" + str(error)
    elapsed = time.monotonic() - start
    if prior + elapsed > grant["maximum_total_seconds"]:
        reason = reason or "aggregate PURE budget exceeded"
    receipt = dict(status="PASS" if code == 0 and reason is None and all(checks.values()) else "FAIL_RETAINED",
        exit_code=code, wall_seconds=elapsed, stop_reason=reason, **checks, terminal=terminal,
        peak_tree_rss_bytes=peak, peak_scratch_bytes=max(scratch_peak, terminal.get("scratch_bytes", 0)),
        source_pins_sha256=q.digest(out / "source-pins.json"), entry_sha256=q.digest(out / "entry.json"),
        boundary_sha256=q.digest(out / "boundary.json") if (out / "boundary.json").is_file() else None,
        log_sha256=q.digest(out / "command.log") if (out / "command.log").is_file() else None,
        single_owner_lock=".maturin/q121-runtime-owner.lock", financial_gate="NOT_AUTHORIZED", publication="NOT_AUTHORIZED")
    q.save(out / "receipt.json", receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["status"] == "PASS" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", choices=("tests", "preflight"), required=True)
    args = parser.parse_args()
    if not args.name.isascii() or not args.name.replace("-", "").isalnum():
        raise ValueError("safe fresh PURE command name required")
    def interrupted(_number, _frame):
        raise InterruptedError("PURE owner interrupted")
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121-16-4-stage1-pure",
                           command=sys.argv, inherit_to_child=True) as owner:
            return run(args, owner["lock_fd"])
    finally:
        signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    raise SystemExit(main())
