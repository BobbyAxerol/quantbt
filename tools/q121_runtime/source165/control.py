"""Serial, source-pinned preparation; never constructs a financial request."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from ..cold165.control import ROOT, execution_inventory
from ..observed_slice import _directory
from ..owner import runtime_owner
from ..qualify import digest, owned_rss, scratch_bytes
from .metadata import save

DOC = ROOT / "docs/upgrades/q121-16-5"
LANE = ROOT / ".maturin/q121-16-5/attempt-001/source-trace-01"
SCRATCH = ROOT / ".maturin/q121-16-5/attempt-001/scratch/source-trace-01"
PRIOR = ROOT / ".maturin/q121-16-5/attempt-001/cold-catalog-01"


def entry_path():
    for name in ("entry-v3.json", "entry-v2.json", "entry.json"):
        if (LANE / name).is_file():
            return LANE / name
    return LANE / "entry.json"


def retained_preparation_bytes(*, initial=False):
    inventory = LANE / "retained-file-inventory.json"
    if not inventory.is_file() or inventory.is_symlink():
        if not initial:
            raise RuntimeError("retention inventory required")
        extra = []
    else:
        extra = json.loads(inventory.read_bytes())["paths"]
    return scratch_bytes(LANE) + sum((ROOT / name).lstat().st_blocks * 512
                                    for name in extra if (ROOT / name).is_file())


def resources(*, initial=False):
    info = os.statvfs(ROOT)
    available = next(int(line.split()[1]) * 1024 for line in
                     Path("/proc/meminfo").read_text().splitlines()
                     if line.startswith("MemAvailable:"))
    if (info.f_bavail * info.f_frsize < 5 * 1024**3 + 64 * 1024**2
            or info.f_favail < 10000 or available < 512 * 1024**2
            or scratch_bytes(SCRATCH) > 32 * 1024**2
            or retained_preparation_bytes(initial=initial) > 8 * 1024**2):
        raise RuntimeError("source/trace resource guard")
    return {"free_bytes": info.f_bavail * info.f_frsize,
            "free_inodes": info.f_favail, "ram_available_bytes": available}


def verify(pins):
    changed = [name for name, expected in pins.items()
               if not (ROOT / name).is_file() or digest(ROOT / name) != expected]
    if changed:
        raise RuntimeError("sealed input changed: " + repr(changed[:5]))


def seal():
    _directory(ROOT, LANE.relative_to(ROOT), exclusive=True)
    _directory(ROOT, SCRATCH.relative_to(ROOT), exclusive=True)
    old = json.loads((PRIOR / "entry.json").read_bytes())["pins"]
    verify(old)
    pins = dict(old)
    for path in PRIOR.rglob("*"):
        if path.is_file():
            pins[str(path.relative_to(ROOT))] = digest(path)
    for name in execution_inventory():
        if name.startswith("tools/q121_runtime/source165/"):
            pins[name] = digest(ROOT / name)
    for name in ("SOURCE_TRACE_ADMISSION.md", "source_metadata_plan.json"):
        pins[str((DOC / name).relative_to(ROOT))] = digest(DOC / name)
    save(LANE / "entry.json", {"pins": pins, "resources": resources(initial=True),
         "base_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
         "native_imports_allowed": 0, "financial_requests_allowed": 0})
    return {"status": "SEALED", "pins": len(pins)}


def run(name):
    if name not in {"metadata", "catalog", "harness", "harness-v2", "harness-v3", "tests"}:
        raise ValueError("unregistered command")
    entry = json.loads(entry_path().read_bytes())
    verify(entry["pins"])
    previous = [json.loads(p.read_bytes()) for p in LANE.glob("*/receipt.json")]
    for p in LANE.glob("*/intent.json"):
        if not p.with_name("receipt.json").is_file():
            raise RuntimeError("unreconciled command reservation")
    if any(p["returncode"] != 0 or p["guard_failure"] for p in previous):
        raise RuntimeError("previous failure retained; no automatic retry")
    testing = name.startswith("harness") or name == "tests"
    if testing:
        paths = ((ROOT / "tests/liquidity_q121165/test_source_metadata.py",) if name.startswith("harness") else
                 (DOC / "parent_package_expected_traces.json", DOC / "PARENT_PACKAGE_EXPECTED_TRACES.md",
                  ROOT / "tests/liquidity_q121165/test_source_trace_expectations.py"))
        extra = {str(p.relative_to(ROOT)): digest(p) for p in paths}
        save(LANE / (name + "-input-seal.json"), {"pins": extra})
    else:
        extra = {}
    command = [sys.executable, "-B", "-X", "pycache_prefix=" + str(SCRATCH / "bytecode"),
               "-m", "tools.q121_runtime.source165.worker", "harness" if name.startswith("harness") else name]
    debit = sum(p["elapsed_seconds"] for p in previous)
    metadata_debit = sum(p["elapsed_seconds"] for p in previous if p["name"] in {"metadata", "catalog"})
    timeout = min(120 if testing else 300 - metadata_debit, 600 - debit)
    if timeout <= 0:
        raise RuntimeError("cumulative command time exhausted")
    directory = _directory(ROOT, (LANE / name).relative_to(ROOT), exclusive=True)
    save(directory / "intent.json", {"command": command, "timeout": timeout,
         "entry_sha256": digest(entry_path()), "prior_debit_seconds": debit})
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONPATH=str(ROOT),
               PYTHONDONTWRITEBYTECODE="1", SOURCE165_METADATA_REMAINING=str(300 - metadata_debit),
               TMPDIR=str(SCRATCH), SOURCE165_COMMAND_NAME=name, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    started, peak, failure = time.monotonic(), 0, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-source-trace",
                       command=command, inherit_to_child=True) as owner:
        resources()
        with (directory / "command.log").open("xb") as log:
            child = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True,
                                     pass_fds=(owner["lock_fd"],))
            while child.poll() is None:
                try:
                    peak = max(peak, owned_rss(os.getpid()))
                    resources()
                    if peak > 512 * 1024**2 or time.monotonic() - started >= timeout:
                        raise RuntimeError("owned RSS or command time cap")
                except BaseException as error:
                    failure = str(error)
                    os.killpg(child.pid, signal.SIGKILL)
                    break
                time.sleep(0.05)
            code = child.wait()
        try:
            verify(entry["pins"])
            verify(extra)
            resources()
        except BaseException as error:
            failure = str(error)
        receipt = {"name": name, "returncode": code, "guard_failure": failure,
                   "elapsed_seconds": time.monotonic() - started, "prior_debit_seconds": debit,
                   "peak_owned_rss_bytes": peak, "log_sha256": digest(directory / "command.log"),
                   "financial_requests": 0, "native_imports": 0}
        save(directory / "receipt.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "reconcile", "harness", "harness-v2", "harness-v3", "metadata", "catalog", "tests"))
    args = parser.parse_args()
    if args.action == "reconcile":
        previous = entry_path()
        successor = "entry-v3.json" if previous.name == "entry-v2.json" else "entry-v2.json"
        old = json.loads(previous.read_bytes())
        folder = "source-review-v3" if successor == "entry-v3.json" else "source-before-review"
        review = json.loads((LANE / folder / "review-reconciliation.json").read_bytes())
        allowed = review["changed_input_allowlist"]
        verify({name: pin for name, pin in old["pins"].items() if name not in allowed})
        for name, spec in allowed.items():
            if digest(ROOT / spec["preserved_at"]) != spec["before_sha256"]:
                raise RuntimeError("pre-review source custody failed")
            old["pins"][name] = digest(ROOT / name)
        inventory = [name for name in subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "--",
            "tools/q121_runtime/source165", "tests/liquidity_q121165", "docs/upgrades/q121-16-5"], cwd=ROOT, text=True).splitlines()
            if (ROOT / name).is_file()]
        inventory += ["docs/upgrades/q121-16-5/" + name for name in
                      ("parent_package_expected_traces.json", "PARENT_PACKAGE_EXPECTED_TRACES.md", "source_trace_result.json", "source_trace_terminal.json")]
        inventory += ["tests/liquidity_q121165/test_source_trace_expectations.py", "docs/maintenance/Q121_16_5_SOURCE_TRACE_CLEANUP.md"]
        inventory_path = LANE / "retained-file-inventory.json"
        if not inventory_path.is_file():
            save(inventory_path, {"paths": sorted(set(inventory))})
        old["pins"][str(inventory_path.relative_to(ROOT))] = digest(inventory_path)
        old["previous_entry_sha256"] = digest(previous)
        old["review_reconciliation"] = review
        save(LANE / successor, old)
        value = {"status": "HARNESS_SUCCESSOR_SEALED_NO_HTTP_REPLAY", "pins": len(old["pins"]), "resources": resources()}
    else:
        value = seal() if args.action == "seal" else run(args.action)
    print(json.dumps(value, sort_keys=True))
    return int(value.get("returncode", 0) != 0 or bool(value.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
