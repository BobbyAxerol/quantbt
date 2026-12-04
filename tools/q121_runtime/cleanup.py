"""Host-verified cleanup of only registered Q121 foundation scratch paths."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

try:
    from .owner import runtime_owner
except ImportError:
    from owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-03/attempt-001"
NAMES = ("cargo", "pytest", "numba", "hypothesis", "native-import", "native-import-v2", "native-import-v3")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def protected():
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tests/contracts", "tests/native_event", "tests/accounting_q12104", "tests/carry_q12105", "tests/products_q12106", "tests/risk_q12107", "tests/orders_q12108", "tests/liquidity_q12109", "tests/algorithms_q12110", "tests/packages_q12111", "tests/families_q12112", "tests/options", "tests/test_q12105_funding_clock.py", "tools/q121_runtime", "AGENTS.md", "pyproject.toml", "uv.lock", "docs/upgrades/q121-01", "docs/upgrades/q121-09", "docs/upgrades/q121-10", "docs/upgrades/q121-11", "docs/upgrades/q121-12"], cwd=ROOT).decode().split("\0")
    paths = {ROOT/name for name in names if name and (ROOT/name).is_file()}
    if LANE.parent.name in {"q121-13","q121-14","q121-15"}:
        prefixes = ("tests/apf_q12113", "tests/metrics", "tests/diagnostics", "docs/upgrades/q121-13")
        if LANE.parent.name in {"q121-14","q121-15"}:
            prefixes += ("tests/apf_q12114","docs/upgrades/q121-14")
        if LANE.parent.name == "q121-15":
            prefixes += ("tests/q12115", "docs/upgrades/q121-15")
        for prefix in prefixes:
            paths.update(path for path in (ROOT/prefix).rglob("*") if path.is_file() and "__pycache__" not in path.parts)
        paths.update(ROOT/path for path in (
            ".maturin/q121-12/attempt-001/native-wheel-v2/quantbt_native-0.4.3-cp312-cp312-manylinux_2_34_x86_64.whl",
            ".maturin/q121-12/attempt-001/native-candidate-v2.json",
            ".maturin/q121-12/attempt-001/late-native-build/receipt.json",
            ".maturin/q121-12/attempt-001/late-native-build/source-pins.json"))
    paths.update(path for path in LANE.rglob("*") if path.is_file() and not path.is_relative_to(LANE/"scratch"))
    if LANE.parent.name == "q121-12":
        prior = ROOT/".maturin/q121-11/attempt-001"
        candidate = json.loads((prior/"native-candidate-v5.json").read_text())
        paths.update((ROOT/candidate["wheel"], prior/"native-candidate-v5.json",
                      prior/"native-build-certified/receipt.json", prior/"native-build-certified/source-pins.json"))
    paths.update(ROOT/path for path in (
        "upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md",
        "upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md",
        ".maturin/release120-20261023/public-core/quantbt_engine-1.2.0-py3-none-any.whl",
        ".maturin/release120-20261023/public-native/quantbt_native-0.4.3-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
    ))
    library_receipts = [LANE/"offline-test-libraries-v2.json"]
    if LANE.parent.name == "q121-15":
        library_receipts.append(LANE/"offline-test-libraries-v3.json")
    for receipt in library_receipts:
        library = json.loads(receipt.read_text())
        for name, expected in library["files"].items():
            if digest(ROOT/name) != expected: raise ValueError("borrowed test library changed")
            paths.add(ROOT/name)
    return {str(path.relative_to(ROOT)): digest(path) for path in sorted(paths)}


def host_owners(roots):
    if Path("/proc/1/comm").read_text().strip() != "systemd":
        raise ValueError("host PID visibility required; sandbox PID view is insufficient")
    busy, checked = [], 0
    for process in Path("/proc").iterdir():
        if not process.name.isdigit() or int(process.name) == os.getpid(): continue
        try:
            checked += 1
            text = (process/"cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
            maps = (process/"maps").read_text()
            links = []
            for path in [process/"cwd", *(process/"fd").iterdir()]:
                try: links.append(os.readlink(path))
                except FileNotFoundError: pass
            if any(str(root) in text or str(root) in maps or any(str(root) in link for link in links) for root in roots):
                busy.append(int(process.name))
        except (FileNotFoundError, ProcessLookupError): pass
        except PermissionError as error:
            raise ValueError(f"host owner visibility incomplete for PID{process.name}") from error
    return checked, busy


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--round", choices=("late-entitlement", "terminal-handoff"),
                        help="Named continuation; preserve every earlier cleanup receipt")
    parser.add_argument("--phase", choices=("q121-03", "q121-04", "q121-05", "q121-06", "q121-07", "q121-08", "q121-09", "q121-10", "q121-11", "q121-12", "q121-13", "q121-14", "q121-15"), default="q121-03")
    args = parser.parse_args()
    global LANE
    LANE = ROOT / ".maturin" / args.phase / "attempt-001"
    delegates = None
    if args.phase in {"q121-07", "q121-08", "q121-09", "q121-10", "q121-11", "q121-12", "q121-13", "q121-14", "q121-15"}:
        registry = json.loads((ROOT/"docs/upgrades"/args.phase/"delegate_registry.json").read_text())
        if any(row["status"] != "CLOSED" for row in registry["delegates"]):
            raise ValueError("phase delegates must be terminal and closed before cleanup")
        delegates = [row["id"] for row in registry["delegates"]]
    if args.round and (args.phase, args.round) not in {
            ("q121-12", "late-entitlement"), ("q121-15", "terminal-handoff")}:
        raise ValueError("named cleanup continuation not registered for this phase")
    suffix = "" if args.round is None else "-" + args.round
    if (LANE/f"cleanup{suffix}.json").exists(): raise ValueError("cleanup receipt exists; do not overwrite")
    names = NAMES if args.phase == "q121-03" else ("cargo", "pytest", "numba", "hypothesis", "native-import", "native-import-v2", "native-import-v3", "native-import-v4")
    if args.phase == "q121-08":
        names = (*names, "native-import-v5", "native-import-v6", "native-import-v7")
    if args.phase == "q121-11":
        names = (*names, "native-import-v5")
    if args.phase == "q121-09":
        names = (*names, "observed-raw")
    if args.phase == "q121-13":
        names = (*names, "core-build", "core-consumer")
    if args.phase == "q121-15":
        names = (*names, "source-b1")
    roots = [LANE/"scratch"/name for name in names]
    for path in roots:
        if path.is_symlink() or path.resolve() != path:
            raise ValueError("unreviewed/symlinked cleanup root")
        subprocess.run(["git", "check-ignore", "-q", str(path.relative_to(ROOT))], cwd=ROOT, check=True)
    expected = json.loads((ROOT/"docs/upgrades"/args.phase/"test_execution_plan.json").read_text())["scratch_inventory"]
    if {str(path.relative_to(ROOT)) for path in roots} != set(expected):
        raise ValueError("registered scratch inventory differs")
    pins = protected()
    save(LANE/f"cleanup-protected-pins{suffix}.json", pins)
    checked, busy = host_owners(roots)
    if busy: raise ValueError(f"scratch owners still active: {busy}")
    before = os.statvfs(ROOT)
    removed = []
    if args.execute:
        for path in roots:
            if path.exists():
                shutil.rmtree(path)
                removed.append(str(path.relative_to(ROOT)))
    mismatches = [name for name, sha in pins.items() if not (ROOT/name).is_file() or digest(ROOT/name) != sha]
    after = os.statvfs(ROOT)
    result = {"schema": f"quantbt.{args.phase.replace('-', '')}.cleanup.v1", "captured_utc": datetime.now(timezone.utc).isoformat(),
        "executed": args.execute, "host_pid1": "systemd", "host_pids_checked": checked, "busy_owners": busy,
        "single_owner_lock": ".maturin/q121-runtime-owner.lock",
        "removed_paths": removed, "protected_files": len(pins), "protected_mismatches": mismatches,
        "source_unchanged": not mismatches,
        "before_available_bytes": before.f_bavail*before.f_frsize, "after_available_bytes": after.f_bavail*after.f_frsize,
        "observed_free_bytes_delta": after.f_bavail*after.f_frsize-before.f_bavail*before.f_frsize,
        "after_free_inodes": after.f_favail,
        "status": "PASS" if args.execute and not mismatches and not busy else "NOT_EXECUTED_OR_FAILED",
        "preserved": "all source, artifacts, receipts, existing environments/offline libraries, private data and unrelated services",
        "delegates_closed": delegates if delegates is not None else (["01a1acb2-1be2-7740-845a-94c954a69a69", "01a1acb2-1c50-73a0-881b-d4eb07d917aa"] if args.phase == "q121-03"
            else (["01a1ad39-1fa4-7070-b465-6e2018d6e6d0"] if args.phase == "q121-04"
                else (["01a1add8-8457-77a2-8c80-4dca1a78d0ea", "01a1add8-84fc-79e2-9674-295aeeb1aa93", "01a1ae05-06b5-7ae1-8b93-97bfab72f267"] if args.phase=="q121-05"
                    else ["01a1ae35-30c9-7871-aa51-ebb83a6f6993", "01a1ae39-477d-72b3-b88b-1d348d3711c9", "01a1ae5c-d2c6-7ed3-afc5-b9fcba4c2254"]))),
        "earlier_delegate_registry_status": ({"01a1ad15-e0a0-7a83-8ed8-54d39d389c20":"NOT_FOUND_AT_TERMINAL_CHECK", "01a1ad17-19a2-77a3-9f25-e692a90583d5":"NOT_FOUND_AT_TERMINAL_CHECK"} if args.phase == "q121-04" else None)}
    save(LANE/f"cleanup{suffix}.json", result)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


def main():
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",
        phase="q121-cleanup", command=sys.argv):
        return run()


if __name__ == "__main__": raise SystemExit(main())
