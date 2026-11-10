"""Source-bound serial qualification, separate from Stage3 market-pilot grants."""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import time

from . import qualify as q
from .owner import runtime_owner

ROOT = q.ROOT
PARENT = ROOT / ".maturin/q121-16-4/attempt-001"
LANE = PARENT / "pending-dust-native"
SCRATCH = PARENT / "scratch"
TARGET = SCRATCH / "pending-dust-import"
ADMISSION = ROOT / "docs/upgrades/q121-16-4/STAGE3_DUST_NATIVE_ADMISSION.md"
PYTHON = "/root/bobby/pool_alpha/.venv/bin/python"
GIB = 1024**3
ROOTS = tuple(SCRATCH / ("pending-dust-" + name) for name in ("cargo", "import", "pytest"))


def pins(rust_only=False):
    result = q.pins(rust_only=rust_only)
    for name in ("dust164_qualify.py", "dust164_candidate.py", "dust164_consumer.py"):
        path = ROOT / "tools/q121_runtime" / name
        result[str(path.relative_to(ROOT))] = q.digest(path)
    if not rust_only:
        path = ROOT / "tests/tools/test_dust164_qualification.py"
        result[str(path.relative_to(ROOT))] = q.digest(path)
    result[str(ADMISSION.relative_to(ROOT))] = q.digest(ADMISSION)
    return result


def spent_seconds():
    spent = 0.0
    for entry in LANE.glob("commands/*/entry.json"):
        receipt = entry.parent / "receipt.json"
        if not receipt.is_file():
            raise ValueError("previous qualification command is nonterminal")
        spent += json.loads(receipt.read_text())["wall_seconds"]
    return spent


def check_resources():
    fs = os.statvfs(ROOT)
    ram = next(int(line.split()[1]) * 1024 for line in open("/proc/meminfo")
               if line.startswith("MemAvailable:"))
    if (fs.f_bavail * fs.f_frsize < 9 * GIB or fs.f_favail < 10000
            or ram < 512 * 1024**2 or q.retained_bytes(PARENT) >= 128 * 1024**2
            or q.scratch_bytes(SCRATCH) > 4 * GIB):
        raise ValueError("pending-dust qualification resource admission failed")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                available_ram_bytes=ram)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--rust-only", action="store_true")
    parser.add_argument("--candidate", action="store_true")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if (not args.name.replace("-", "").isalnum() or not command
            or not 0 < args.timeout <= 900 or command[0] not in {"cargo", PYTHON}
            or (args.rust_only and args.candidate)):
        raise ValueError("explicit bounded qualification command/scope required")
    if command[0] == "cargo" and not {"test", "--offline", "--locked"} <= set(command):
        raise ValueError("Rust qualification requires locked offline tests")
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock",
                       phase="q121-16-4-pending-dust-native", command=command,
                       inherit_to_child=True) as owner:
        LANE.mkdir(parents=True, exist_ok=True)
        remaining = 1800 - spent_seconds()
        if remaining <= 0:
            raise ValueError("pending-dust aggregate qualification budget exhausted")
        resources = check_resources()
        out = LANE / "commands" / args.name
        out.mkdir(parents=True, exist_ok=False)
        source = pins(args.rust_only)
        q.save(out / "source-pins.json", source)
        q.save(out / "rust-pins.json", q.pins(rust_only=True))
        q.save(out / "entry.json", dict(command=command, scope="RUST" if args.rust_only else "AFFECTED",
               admission_sha256=q.digest(ADMISSION), remaining_seconds=remaining, **resources))
        temp = ROOTS[2]
        temp.mkdir(parents=True, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("Q121_", "QUANTBT_"))
               and k not in {"PYTHONPATH", "PYTHONHOME", "PYTEST_ADDOPTS", "PYTEST_PLUGINS"}}
        env.update(PYTHONPATH=str(ROOT / "src") + os.pathsep + str(ROOT),
                   PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
                   CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(ROOTS[0]), CARGO_INCREMENTAL="0",
                   CARGO_NET_OFFLINE="true", PYO3_PYTHON=PYTHON, RUST_TEST_THREADS="1",
                   RUSTFLAGS="", CARGO_ENCODED_RUSTFLAGS="", RUSTDOCFLAGS="",
                   OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", TMPDIR=str(temp),
                   NUMBA_CACHE_DIR=str(temp / "numba"), MPLCONFIGDIR=str(temp / "matplotlib"),
                   HYPOTHESIS_STORAGE_DIRECTORY=str(temp / "hypothesis"))
        if args.candidate:
            from .dust164_candidate import verify_candidate
            candidate = verify_candidate()
            env["PYTHONPATH"] = str(TARGET) + os.pathsep + env["PYTHONPATH"]
            env["QUANTBT_REPAIR_NATIVE_SHA256"] = next(v for k, v in candidate["files"].items() if k.endswith(".so"))
            env["Q121_DUST_NATIVE_ROOT"] = str(TARGET)
            env["Q121_OBSERVATION_V2_NATIVE_ROOT"] = str(TARGET)
        started, peak, scratch_peak, reason = time.monotonic(), 0, 0, None
        with (out / "command.log").open("x") as log:
            process = subprocess.Popen(command, cwd=ROOT, env=env, start_new_session=True,
                                       stdout=log, stderr=subprocess.STDOUT,
                                       pass_fds=(owner["lock_fd"],))
            try:
                while process.poll() is None:
                    peak = max(peak, q.owned_rss(process.pid))
                    scratch_peak = max(scratch_peak, q.scratch_bytes(SCRATCH))
                    fs = os.statvfs(ROOT)
                    ram = next(int(line.split()[1]) * 1024 for line in open("/proc/meminfo")
                               if line.startswith("MemAvailable:"))
                    if (peak > 2 * GIB or scratch_peak > 4 * GIB
                            or q.retained_bytes(PARENT) > 128 * 1024**2
                            or fs.f_bavail * fs.f_frsize < 5 * GIB or ram < 512 * 1024**2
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
        candidate_unchanged = None
        if args.candidate:
            try:
                candidate_unchanged = candidate == verify_candidate()
            except Exception as error:
                candidate_unchanged = False
                reason = "CANDIDATE_CUSTODY:" + type(error).__name__
            if not candidate_unchanged and reason is None:
                reason = "CANDIDATE_CUSTODY_CHANGED"
        unchanged = source == pins(args.rust_only)
        receipt = dict(command=command, exit_code=code, wall_seconds=time.monotonic() - started,
                       source_unchanged=unchanged, source_pins_sha256=q.digest(out / "source-pins.json"),
                       rust_pins_sha256=q.digest(out / "rust-pins.json"),
                       observed_tree_peak_rss_bytes=peak, observed_scratch_peak_bytes=scratch_peak,
                       stop_reason=reason, log_sha256=q.digest(out / "command.log"),
                       candidate_unchanged=candidate_unchanged,
                       new_market_pilot_intents=0, publication="NOT_AUTHORIZED",
                       status="PASS" if code == 0 and unchanged and reason is None else "FAIL_RETAINED")
        q.save(out / "receipt.json", receipt)
        print(json.dumps(receipt, sort_keys=True))
        return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
