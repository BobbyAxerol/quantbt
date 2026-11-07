"""Host-PID verified cleanup for the exact Q121-16 local scratch inventory."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from cleanup import host_owners
from owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16/attempt-001"
NAMES = ("cargo", "core-build", "sdist-build", "native-import", "pytest", "numba",
         "hypothesis", "uv-cache", "core-build-v3", "sdist-build-v3")
EXTERNAL = Path("/tmp/quantbt-q12116-attempt-001")
CONSUMERS = ("consumer-wheel", "consumer-sdist", "consumer-wheel-final", "consumer-sdist-final")


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            value.update(chunk)
    return value.hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def roots():
    internal = [LANE / "scratch" / name for name in NAMES]
    external = [EXTERNAL / name for name in CONSUMERS]
    plan = json.loads((ROOT / "docs/upgrades/q121-16/test_execution_plan.json").read_text())
    if set(map(str, external)) != set(plan["external_scratch"]):
        raise ValueError("external scratch inventory changed")
    if set(NAMES) != set(plan["internal_scratch_children"]):
        raise ValueError("internal scratch inventory changed")
    for path in (*internal, *external):
        if path.is_symlink() or path.resolve() != path:
            raise ValueError("symlinked or noncanonical cleanup root")
    for path in internal:
        subprocess.run(["git", "check-ignore", "-q", str(path.relative_to(ROOT))], cwd=ROOT, check=True)
    return internal + external


def protected():
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tests", "tools", "contracts", "docs", "pyproject.toml", "uv.lock",
        "README.md", "CHANGELOG.md", "MANIFEST.in", "AGENTS.md"], cwd=ROOT).decode().split("\0")
    paths = {ROOT / n for n in names if n and (ROOT / n).is_file()}
    paths.update(p for p in LANE.rglob("*") if p.is_file() and not p.is_relative_to(LANE / "scratch"))
    prior = ROOT / ".maturin/q121-15/attempt-001"
    paths.update(p for p in prior.rglob("*") if p.is_file() and not p.is_relative_to(prior / "scratch"))
    return {str(p.relative_to(ROOT)): digest(p) for p in sorted(paths)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    registry = json.loads((ROOT / "docs/upgrades/q121-16/delegate_registry.json").read_text())
    if any(d["status"] != "CLOSED" for d in registry["delegates"]):
        raise ValueError("close all phase delegates before cleanup")
    if (LANE / "cleanup.json").exists():
        raise ValueError("never overwrite a cleanup receipt")
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q12116-cleanup", command=sys.argv):
        selected = roots()
        checked, busy = host_owners(selected)
        if busy:
            raise ValueError("registered scratch still active: " + str(busy))
        pins = protected()
        save(LANE / "cleanup-protected-pins.json", pins)
        before = os.statvfs(ROOT)
        removed = []
        if args.execute:
            for path in selected:
                if path.exists():
                    shutil.rmtree(path)
                    removed.append(str(path))
        mismatches = [n for n, expected in pins.items() if not (ROOT / n).is_file() or digest(ROOT / n) != expected]
        after = os.statvfs(ROOT)
        save(LANE / "cleanup.json", dict(schema="quantbt.q12116.cleanup.v1",
            status="PASS" if args.execute and not mismatches else "NOT_EXECUTED_OR_FAILED",
            host_pids_checked=checked, host_pid1="systemd", busy_owners=busy,
            protected_files=len(pins), protected_mismatches=mismatches, removed_paths=removed,
            before_available_bytes=before.f_bavail * before.f_frsize,
            after_available_bytes=after.f_bavail * after.f_frsize,
            observed_free_bytes_delta=(after.f_bavail * after.f_frsize - before.f_bavail * before.f_frsize),
            after_free_inodes=after.f_favail, primary_environment_modified=False,
            preserved="source, exact artifacts, failed/passing receipts, archived synthetic outputs, historical evidence, private inputs and existing dependencies",
            consumer_state="REMOVED_REQUIRES_FRESH_INSTALL_BEFORE_RERUN", publication="NOT_AUTHORIZED"))
        if mismatches:
            raise ValueError("protected custody mismatch")
        print(json.dumps(dict(status="PASS" if args.execute else "NOT_EXECUTED", protected=len(pins), removed=len(removed))))


if __name__ == "__main__":
    main()
