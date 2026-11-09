"""Serial, source-bound local qualification for the approved observation V2 grant."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from . import qualify as q
from .owner import runtime_owner

ROOT = q.ROOT
LANE = ROOT / ".maturin/q121-16-4/attempt-001"
SCRATCH = LANE / "scratch"
GIB = 1024**3


def source_pins(*, rust_only=False, python_only=False):
    pins = q.pins(rust_only=rust_only)
    if python_only:
        pins = {k: v for k, v in pins.items() if not k.startswith("rust/")}
    if not rust_only:
        for path in ("tests/tools/test_observation164_qualification.py",
                     "tests/tools/test_observation164_candidate.py"):
            pins[path] = q.digest(ROOT / path)
    return pins


def remaining_seconds():
    spent = 0.0
    for entry in sorted(LANE.glob("observation-v2-*/entry.json")):
        receipt = entry.parent / "receipt.json"
        if not receipt.exists():
            raise ValueError(f"nonterminal previous owner: {entry.parent.name}")
        spent += json.loads(receipt.read_text())["wall_seconds"]
    return 1800 - spent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--rust-only", action="store_true")
    parser.add_argument("--python-only", action="store_true", help="Cold contracts only; no native certificate")
    parser.add_argument("--candidate", action="store_true")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not args.name.replace("-", "").isalnum() or not command or not 0 < args.timeout <= 900:
        raise ValueError("explicit bounded command/name required")
    if command[0] not in {"cargo", "/root/bobby/pool_alpha/.venv/bin/python"}:
        raise ValueError("unregistered command executable")
    if args.python_only and (args.rust_only or args.candidate):
        raise ValueError("cold Python scope cannot certify/import native")
    LANE.mkdir(parents=True, exist_ok=True)
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121-16-4-observation-v2",
                       command=command, inherit_to_child=True) as owner:
        remaining = remaining_seconds()
        if remaining <= 0:
            raise ValueError("aggregate correctness/build grant exhausted")
        fs = os.statvfs(ROOT)
        if fs.f_bavail * fs.f_frsize < 6 * GIB or fs.f_favail < 10_000:
            raise ValueError("disk/inode admission failed")
        if q.retained_bytes(LANE) >= 64 * 1024**2 or q.scratch_bytes(SCRATCH) > 4 * GIB:
            raise ValueError("retained/scratch admission failed")
        out = LANE / ("observation-v2-" + args.name)
        out.mkdir(exist_ok=False)
        q.LANE = LANE
        pins = source_pins(rust_only=args.rust_only, python_only=args.python_only)
        q.save(out / "source-pins.json", pins)
        admission = ROOT / "docs/upgrades/q121-16-4/OBSERVATION_BUDGET_V2_ADMISSION.md"
        q.save(out / "entry.json", dict(command=command, admission_sha256=q.digest(admission),
            free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
            aggregate_remaining_seconds=remaining, timeout_seconds=min(args.timeout, remaining)))
        temporary = SCRATCH / "observation-v2-pytest"
        temporary.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1",
            CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(SCRATCH / "observation-v2-cargo"),
            CARGO_INCREMENTAL="0", PYO3_PYTHON="/root/bobby/pool_alpha/.venv/bin/python",
            RUST_TEST_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1", NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1",
            NUMBA_CACHE_DIR=str(temporary / "numba"), TMPDIR=str(temporary),
            MPLCONFIGDIR=str(temporary / "matplotlib"),
            HYPOTHESIS_STORAGE_DIRECTORY=str(temporary / "hypothesis"))
        if args.candidate:
            candidate = json.loads((LANE / "native-candidate-observation-v2.json").read_text())
            build_path = ROOT / candidate["build_receipt"]
            build = json.loads(build_path.read_text())
            if (build["status"] != "PASS" or not build["source_unchanged"]
                    or json.loads((build_path.parent / "source-pins.json").read_text()) != q.pins(rust_only=True)
                    or q.digest(ROOT / candidate["wheel"]) != candidate["wheel_sha256"]):
                raise ValueError("candidate/source custody differs")
            target = SCRATCH / "observation-v2-import"
            for name, sha in candidate["files"].items():
                if q.digest(target / name) != sha:
                    raise ValueError("candidate member differs")
            env["PYTHONPATH"] = str(target) + os.pathsep + env["PYTHONPATH"]
            env["Q121_OBSERVATION_V2_NATIVE_ROOT"] = str(target)
            env["QUANTBT_REPAIR_NATIVE_SHA256"] = next(v for k, v in candidate["files"].items() if k.endswith(".so"))
        started, peak, scratch_peak, reason = time.monotonic(), 0, 0, None
        with (out / "command.log").open("x") as log:
            process = subprocess.Popen(command, cwd=ROOT, env=env, start_new_session=True,
                stdout=log, stderr=subprocess.STDOUT, pass_fds=(owner["lock_fd"],))
            try:
                while process.poll() is None:
                    peak = max(peak, q.owned_rss(process.pid))
                    scratch_peak = max(scratch_peak, q.scratch_bytes(SCRATCH))
                    fs = os.statvfs(ROOT)
                    if (peak > 2 * GIB or scratch_peak > 4 * GIB
                            or q.retained_bytes(LANE) > 64 * 1024**2
                            or fs.f_bavail * fs.f_frsize < 5 * GIB
                            or time.monotonic() - started > min(args.timeout, remaining)):
                        reason = "RESOURCE_GUARD"
                        break
                    time.sleep(.1)
            except BaseException as error:
                reason = "OWNER_INTERRUPTED:" + type(error).__name__
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                code = process.wait()
        unchanged = pins == source_pins(rust_only=args.rust_only, python_only=args.python_only)
        receipt = dict(command=command, exit_code=code, wall_seconds=time.monotonic()-started,
            source_unchanged=unchanged, source_pins_sha256=q.digest(out / "source-pins.json"),
            source_scope="PYTHON_COLD_ONLY" if args.python_only else "RUST_ONLY" if args.rust_only else "FULL_AFFECTED_SOURCE",
            observed_tree_peak_rss_bytes=peak, observed_scratch_peak_bytes=scratch_peak,
            stop_reason=reason, log_sha256=q.digest(out / "command.log"),
            status="PASS" if code == 0 and unchanged and reason is None else "FAIL_RETAINED")
        q.save(out / "receipt.json", receipt)
        print(json.dumps(receipt, sort_keys=True))
        return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
