"""Serial, source-pinned Q121-02 tests; never builds a wheel or invokes a workflow."""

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
import sys
import time
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-02/attempt-001"
RESERVE, RSS_LIMIT = 5 * 1024**3, 1024**3


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_pins():
    paths = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z",
                                    "--", "src", "rust", "contracts", "tests/contracts", "tests/fixtures/q12102_data",
                                    "tools/q121_contracts", "AGENTS.md", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    return {p: digest(ROOT / p) for p in sorted(set(paths)) if p and (ROOT / p).is_file()}


def save(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run_command(name, command, output, env):
    started = time.monotonic()
    peak = 0
    stop_reason = None
    with (output / f"{name}.log").open("x") as stream:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        while process.poll() is None:
            try:
                status = Path(f"/proc/{process.pid}/status").read_text()
                rss = next((int(line.split()[1]) * 1024 for line in status.splitlines() if line.startswith("VmRSS:")), 0)
                peak = max(peak, rss)
            except FileNotFoundError:
                pass
            free = os.statvfs(ROOT)
            if peak > RSS_LIMIT or time.monotonic() - started > 600 or free.f_bavail * free.f_frsize < RESERVE:
                stop_reason = "RESOURCE_GUARD"
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                break
            time.sleep(.05)
        code = process.wait()
    return {"name": name, "command": command[1:] if command[0] == sys.executable else command,
            "exit_code": code, "wall_seconds": time.monotonic() - started,
            "observed_parent_peak_rss_bytes": peak, "stop_reason": stop_reason,
            "status": "PASS" if code == 0 and stop_reason is None else "FAIL_RETAINED",
            "log_sha256": digest(output / f"{name}.log")}


def junit_counts(path):
    root = ET.parse(path).getroot()
    cases = root.findall(".//testcase")
    return {"cases": len(cases), "failures": len(root.findall(".//failure")),
            "errors": len(root.findall(".//error")), "skipped": len(root.findall(".//skipped"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", required=True)
    args = parser.parse_args()
    if not args.receipt.isalnum():
        raise ValueError("receipt must be a single alphanumeric identifier")
    output = LANE / args.receipt
    output.mkdir(exist_ok=False)
    entry = json.loads((LANE / "entry.json").read_text())
    if any(digest(ROOT / p) != sha for p, sha in entry["protected_inputs"].items()):
        raise ValueError("protected guide/package input changed since admission")
    free = os.statvfs(ROOT)
    if free.f_bavail * free.f_frsize < RESERVE + 512 * 1024**2 or free.f_favail < 10_000:
        raise ValueError("space/inode admission failed")
    pins = source_pins()
    save(output / "source-pins.json", pins)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               NUMBA_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1",
               NUMBA_CACHE_DIR=str(LANE / "scratch/numba"), CARGO_BUILD_JOBS="1",
               CARGO_TARGET_DIR=str(LANE / "scratch/cargo-domain"))
    base = LANE / "scratch/pytest"
    base.mkdir(parents=True, exist_ok=True)
    commands = []
    for name, paths in (
        ("contracts", ["tests/contracts"]),
        ("regression", ["tests/test_phase58_market_calendar_instrument_v2.py",
                        "tests/test_acc01_event_vectorized.py", "tests/test_acc01_clocks_funding.py",
                        "tests/upgrade/test_q121_baseline.py"]),
    ):
        commands.append((name, [sys.executable, "-B", "-m", "pytest", "-q", *paths,
             "--basetemp", str(base / f"{args.receipt}-{name}"), "--junitxml", str(output / f"{name}.xml")]))
    commands.extend((
        ("rustdomain", ["cargo", "test", "--manifest-path", "rust/Cargo.toml", "--offline", "--locked",
                        "-p", "quantbt-domain", "--", "--test-threads=1"]),
        ("architecture", [sys.executable, "-B", "tools/check_module_architecture.py"]),
        ("whitespace", ["git", "diff", "--check"]),
    ))
    results = [run_command(name, command, output, env) for name, command in commands]
    for result in results:
        xml = output / f"{result['name']}.xml"
        if xml.exists():
            result["junit"] = junit_counts(xml)
    unchanged = pins == source_pins()
    result = {"schema": "quantbt.q12102.qualification.v1", "phase": "Q121-02",
        "captured_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "SOURCE_INGRESS_AND_EXISTING_V2_REGRESSION_NOT_NEW_NATIVE_EXECUTION",
        "candidate_pair": {"core": "1.2.1", "native": "0.4.4", "artifact_built": False},
        "source_pin_digest": digest(output / "source-pins.json"), "source_unchanged_during_run": unchanged,
        "results": results, "child_high_water_rss_bytes": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024,
        "status": "PASS" if unchanged and all(r["status"] == "PASS" for r in results) else "FAIL_RETAINED",
        "remote_status": "NOT_RUN", "publication_status": "NOT_AUTHORIZED"}
    save(output / "qualification.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
