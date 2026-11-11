"""Source-sealed, serial pure gates; no retry, acquisition or native command mode."""
from __future__ import annotations

import argparse
import ast
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from ..l2day165.control import ROOT, digest, resources as previous_resources, verify
from ..owner import runtime_owner
from ..qualify import owned_rss, scratch_bytes
from ..source165.metadata import save

DOC = ROOT / "docs/upgrades/q121-16-5"
LANE = ROOT / ".maturin/q121-16-5/attempt-001/row-order-01"
SCRATCH = ROOT / ".maturin/q121-16-5/attempt-001/scratch/row-order-01"
CONTRACT = DOC / "ROW_ORDER_CONTRACT.md"
POINTER = "docs/upgrades/q121-16-5/README.md"


def executable_inventory(root):
    return sorted(str(path.relative_to(root)) for path in
                  [*(root / "tools/q121_runtime/rowprofile165").glob("*.py"),
                   *(root / "tests/liquidity_q121165").glob("test_row_order*.py")])


def verify_entry(root, entry):
    if executable_inventory(root) != entry["executable_inventory"]:
        raise ValueError("POST_SEAL_EXECUTABLE_INVENTORY_CHANGED")
    for name, expected in entry["pins"].items():
        path = root / name
        if path.is_symlink() or not path.is_file() or digest(path) != expected:
            raise ValueError("SEALED_INPUT_CHANGED:" + name)


def resources():
    previous = previous_resources()
    extra = scratch_bytes(LANE)
    for folder in (ROOT / "tools/q121_runtime/rowprofile165",):
        extra += sum(path.stat().st_blocks * 512 for path in folder.glob("*.py"))
    for path in [*DOC.glob("ROW_ORDER*.md"), *DOC.glob("row_order*.json"),
                 * (ROOT / "tests/liquidity_q121165").glob("test_row_order*.py"),
                 ROOT / "docs/maintenance/Q121_16_5_ROW_ORDER_CLEANUP.md"]:
        if path.is_file():
            extra += path.stat().st_blocks * 512
    temporary = scratch_bytes(SCRATCH)
    if (extra > 4 * 1024**2 or temporary > 32 * 1024**2
            or extra + previous["evidence_bytes"] > 32 * 1024**2
            or previous["source_allocated_bytes"] + temporary > 512 * 1024**2):
        raise RuntimeError("ROW_ORDER_RESOURCE_GUARD")
    return previous | {"new_evidence_bytes": extra, "row_order_scratch_bytes": temporary,
                       "combined_source_evidence_bytes": extra + previous["evidence_bytes"]}


def seal():
    prior_path = DOC / "one_day_source_terminal.json"
    prior = json.loads(prior_path.read_bytes())
    verify(prior["source_and_evidence_pins"])
    if LANE.exists() or SCRATCH.exists():
        raise ValueError("NEW_EXCLUSIVE_PURE_LANE_REQUIRED")
    for path in (LANE, SCRATCH):
        path.mkdir(parents=True, exist_ok=False)
        if path.is_symlink() or path.resolve() != path:
            raise ValueError("CANONICAL_LANE_REQUIRED")
    # Current README may later move; preserve the historical version, not an exemption for code.
    copy = LANE / "historical-README.md"
    shutil.copyfile(ROOT / POINTER, copy)
    old_pointer_sha = prior["source_and_evidence_pins"][POINTER]
    if digest(copy) != old_pointer_sha:
        raise ValueError("HISTORICAL_POINTER_CUSTODY")
    pins = {key: value for key, value in prior["source_and_evidence_pins"].items() if key != POINTER}
    pins[str(copy.relative_to(ROOT))] = old_pointer_sha
    pins[str(prior_path.relative_to(ROOT))] = digest(prior_path)
    current = [CONTRACT]
    current += sorted((ROOT / "tools/q121_runtime/rowprofile165").glob("*.py"))
    tests = sorted((ROOT / "tests/liquidity_q121165").glob("test_row_order*.py"))
    current += tests
    roster = []
    for path in tests:
        tree = ast.parse(path.read_text())
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                roster.extend(f"{path.name}:{node.name}.{method.name}" for method in node.body
                              if isinstance(method, ast.FunctionDef) and method.name.startswith("test_"))
    for path in current:
        pins[str(path.relative_to(ROOT))] = digest(path)
    value = {"pins": pins, "base_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
             "pure_test_roster": sorted(roster), "commands": ["tests", "source-readback"],
             "executable_inventory": executable_inventory(ROOT),
             "historical_pointer": {"path": POINTER, "old_sha256": old_pointer_sha, "copy": str(copy.relative_to(ROOT))},
             "resources": resources(), "maximum_seconds": 600, "metadata_closeout_allowance_seconds": 60,
             "additional_http_or_decompression_or_native": 0}
    save(LANE / "entry.json", value)
    return {"status": "SEALED_PURE_CONTRACT_ONLY", "pins": len(pins), "tests": len(roster)}


def run(name):
    entry = json.loads((LANE / "entry.json").read_bytes())
    if name not in entry["commands"]:
        raise ValueError("UNREGISTERED_PURE_COMMAND")
    old = [json.loads(path.read_bytes()) for path in LANE.glob("*/receipt.json")]
    if any(row["status"] != "PASS" for row in old):
        raise ValueError("FAILED_COMMAND_RETAINED_NO_RETRY")
    if any(not path.with_name("receipt.json").is_file() for path in LANE.glob("*/intent.json")):
        raise ValueError("UNFINISHED_COMMAND_NO_FREE_RETRY")
    if name == "source-readback" and not any(row["name"] == "tests" for row in old):
        raise ValueError("PURE_TEST_GATE_REQUIRED_FIRST")
    verify_entry(ROOT, entry); resources()
    timeout = min(120, 600 - entry["metadata_closeout_allowance_seconds"] - sum(row["elapsed_seconds"] for row in old))
    if timeout <= 0:
        raise ValueError("PURE_TIME_BUDGET_EXHAUSTED")
    output = LANE / name
    output.mkdir(exist_ok=False)
    command = [sys.executable, "-B", "-m", "tools.q121_runtime.rowprofile165.worker", name]
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
               TMPDIR=str(SCRATCH), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    save(output / "intent.json", {"command": command, "entry_sha256": digest(LANE / "entry.json"), "timeout_seconds": timeout})
    started, peak, failure = time.monotonic(), 0, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-row-order",
                       command=command, inherit_to_child=True) as owner:
        with (output / "command.log").open("xb") as log:
            child = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                     start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    resources(); peak = max(peak, owned_rss(os.getpid()))
                    if peak > 512 * 1024**2 or time.monotonic() - started > timeout:
                        raise RuntimeError("PURE_RSS_OR_TIME_GUARD")
                    time.sleep(.05)
            except BaseException as error:
                failure = repr(error)
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        try:
            verify_entry(ROOT, entry); resources()
        except BaseException as error:
            failure = repr(error)
        value = {"name": name, "status": "PASS" if not code and failure is None else "FAIL_RETAINED",
                 "returncode": code, "guard_failure": failure, "elapsed_seconds": time.monotonic() - started,
                 "peak_sampled_owned_rss_bytes": peak, "log_sha256": digest(output / "command.log"),
                 "additional_http_or_decompression_or_native": 0}
        save(output / "receipt.json", value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "tests", "source-readback"))
    args = parser.parse_args()
    result = seal() if args.action == "seal" else run(args.action)
    print(json.dumps(result, sort_keys=True))
    return int(result.get("status") == "FAIL_RETAINED")


if __name__ == "__main__":
    raise SystemExit(main())
