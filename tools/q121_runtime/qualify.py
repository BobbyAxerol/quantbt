"""Bounded, serial local Q121 foundation commands with immutable receipts."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-03/attempt-001"
RESERVE, RSS = 5 * 1024**3, 2 * 1024**3


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pins(rust_only=False):
    scope = ["rust"] if rust_only else ["rust", "src", "tests/native_event", "tests/contracts", "tests/accounting_q12104", "tests/carry_q12105", "tests/products_q12106", "tests/options", "tests/test_q12105_funding_clock.py", "tools/q121_runtime"]
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z",
        "--", *scope], cwd=ROOT).decode().split("\0")
    return {name: digest(ROOT / name) for name in sorted(set(names)) if name and (ROOT / name).is_file()}


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def descendants(pid):
    pending, found = [pid], set()
    while pending:
        current = pending.pop()
        if current in found:
            continue
        found.add(current)
        try:
            pending.extend(map(int, Path(f"/proc/{current}/task/{current}/children").read_text().split()))
        except (FileNotFoundError, ProcessLookupError):
            pass
    return found


def owned_rss(pid):
    total = 0
    for child in descendants(pid):
        try:
            rows = Path(f"/proc/{child}/status").read_text().splitlines()
            total += next((int(row.split()[1]) * 1024 for row in rows if row.startswith("VmRSS:")), 0)
        except (FileNotFoundError, ProcessLookupError):
            pass
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--phase", choices=("q121-03", "q121-04", "q121-05", "q121-06"), default="q121-03")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--candidate", action="store_true")
    parser.add_argument("--candidate-revision", type=int, choices=(1,2,3,4), default=1)
    parser.add_argument("--rust-only", action="store_true", help="Pin only Rust build inputs; never claim a core source certificate")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.phase=="q121-03" and args.candidate_revision>3:
        raise ValueError("candidate revision not registered for Q121-03")
    global LANE
    LANE = ROOT / ".maturin" / args.phase / "attempt-001"
    if not args.name.replace("-", "").isalnum() or not 0 < args.timeout <= 900:
        raise ValueError("bounded command name/time required")
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        raise ValueError("explicit command required")
    LANE.mkdir(parents=True, exist_ok=True)
    free = os.statvfs(ROOT)
    if free.f_bavail * free.f_frsize < RESERVE + 4 * 1024**3 or free.f_favail < 10_000:
        raise ValueError("disk/inode admission failed")
    plan_path = ROOT / "docs/upgrades" / args.phase / "test_execution_plan.json"
    plan = json.loads(plan_path.read_text())
    output = LANE / args.name
    output.mkdir(exist_ok=False)
    source = pins(args.rust_only)
    save(output / "source-pins.json", source)
    save(output / "entry.json", {"captured_utc": datetime.now(timezone.utc).isoformat(),
        "command": command, "plan_sha256": digest(plan_path),
        "free_bytes": free.f_bavail * free.f_frsize, "free_inodes": free.f_favail, "limits": plan["limits"]})
    scratch = LANE / "scratch"
    (scratch / "pytest").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(scratch / "cargo"),
        CARGO_INCREMENTAL="0", PYO3_PYTHON="/root/bobby/pool_alpha/.venv/bin/python",
        OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", NUMBA_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1", JE_ARROW_MALLOC_CONF="background_thread:false",
        NUMBA_CACHE_DIR=str(scratch / "numba"), PYTHONDONTWRITEBYTECODE="1")
    env["Q121_QUALIFICATION_PHASE"] = args.phase
    env["HYPOTHESIS_STORAGE_DIRECTORY"] = str(scratch / "hypothesis")
    env["PYTHONPATH"] = str(ROOT / "src")
    if args.candidate:
        suffix = "" if args.candidate_revision == 1 else f"-v{args.candidate_revision}"
        env["PYTHONPATH"] = str(scratch / f"native-import{suffix}") + os.pathsep + env["PYTHONPATH"]
    started, peak, reason = time.monotonic(), 0, None
    with (output / "command.log").open("x") as log:
        process = subprocess.Popen(command, cwd=ROOT, env=env, start_new_session=True, stdout=log, stderr=subprocess.STDOUT)
        while process.poll() is None:
            peak = max(peak, owned_rss(process.pid))
            fs = os.statvfs(ROOT)
            if peak > RSS or time.monotonic() - started > args.timeout or fs.f_bavail * fs.f_frsize < RESERVE:
                reason = "RESOURCE_GUARD"
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                break
            time.sleep(.1)
        code = process.wait()
    unchanged = source == pins(args.rust_only)
    result = {"schema": f"quantbt.{args.phase.replace('-', '')}.command.v1", "command": command, "exit_code": code,
        "source_unchanged": unchanged, "observed_tree_peak_rss_bytes": peak,
        "source_scope": "RUST_ONLY" if args.rust_only else "RUST_PYTHON_TESTS_TOOLS",
        "wall_seconds": time.monotonic() - started, "stop_reason": reason,
        "log_sha256": digest(output / "command.log"), "source_pins_sha256": digest(output / "source-pins.json"),
        "child_high_water_rss_bytes": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024,
        "status": "PASS" if code == 0 and unchanged and reason is None else "FAIL_RETAINED",
        "publication": "NOT_AUTHORIZED"}
    save(output / "receipt.json", result)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
