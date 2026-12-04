"""Approved saved-packet recovery; no P-EXEC retry or new installation."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time

from . import runtime_fixture as f
from .campaign164_store import write_file

d, a = f.d, f.a
OLD = a.PHASE / "runtime-actual-03"
PREP = a.PHASE / "runtime-cold-prep-01"
CHANGED = "tools/q121_runtime/runtime_pexec.py"
REGISTRATION = "docs/upgrades/q121-16/RUNTIME_COLD_RECOVERY_REGISTRATION.md"
NEW = ("tools/q121_runtime/runtime_cold.py", "tests/tools/test_runtime_cold.py", REGISTRATION)
d.LANE, d.SCRATCH = a.PHASE / "runtime-actual-04", a.PHASE / "scratch/runtime-actual-04"
# Recheck the two exact existing targets; do not reinstall or rerun P-EXEC.
d.EXTERNAL = Path("/tmp/quantbt-q121-runtime-actual-03")
d.WORKER_MODULE = "tools.q121_runtime.runtime_cold"
a.PRIOR = (*a.PRIOR, "runtime-actual-03")
d.ORDER = ("collect", "pure", "architecture", "cold", "identity-wheel", "identity-sdist",
           "installed-wheel", "installed-sdist")
d.TIMEOUT = dict(zip(d.ORDER, (30, 60, 30, 30, 30, 30, 180, 180)))
d.TESTS = ("tests/tools/test_runtime_pexec.py", "tests/tools/test_runtime_cold.py")
original_resources, original_entry, original_worker = d.resources, d.entry, d.worker


def prior_cost():
    return f.prior_cost() + sum(json.loads(p.read_bytes())["seconds"]
        for p in (*OLD.glob("commands/*/receipt.json"), OLD / "cleanup.json") if p.is_file())


def resources(*, opening=False):
    result = original_resources(opening=opening)
    previous = [a.PHASE / "scratch" / name for name in ("runtime-actual-03", "runtime-actual-04")]
    result["predecessor_scratch_bytes"] = sum(d.scratch_allocated(p) for p in previous if p != d.SCRATCH)
    result["scratch_bytes"] += result["predecessor_scratch_bytes"]
    d.p.require(result["scratch_bytes"] <= 512 * 1024**2, "COLD_COMBINED_SCRATCH")
    extra = d.scratch_allocated(PREP)
    result["combined_successor_retained_bytes"] += extra
    d.p.require(result["combined_successor_retained_bytes"] <= 64 * 1024**2, "COLD_COMBINED_RETENTION")
    if "package_retained_bytes" in result:
        d.p.require(result["package_retained_bytes"] + result["prior_successor_retained_bytes"]
                    + d.scratch_allocated(f.PREP) + extra <= 512 * 1024**2, "COLD_PACKAGE_RETENTION")
    result["prior_same_grant_command_cleanup_seconds"] = prior_cost()
    return result


def prepare():
    resources(opening=True)
    d.p.require(not PREP.exists(), "COLD_CUSTODY_CREATE_ONLY")
    old = json.loads((OLD / "entry.json").read_bytes())
    d.p.require(all(d.p.digest(a.ROOT / n) == h for n, h in old["pins"].items()), "COLD_SOURCE_BEFORE_CUSTODY")
    PREP.mkdir()
    write_file(PREP, "original-runtime_pexec.py", (a.ROOT / CHANGED).read_bytes())
    d.save(PREP / "registration.json", dict(prior_pins=old["pins"],
        predecessor_files={str(p): d.p.digest(p) for p in OLD.rglob("*") if p.is_file()},
        start=d.START, deadline=d.DEADLINE, resources=resources()))
    return dict(status="PRESERVED_COLD_SOURCE_ONLY", financial_calls=0)


def seal():
    resources(opening=True)
    saved = json.loads((PREP / "registration.json").read_bytes())
    d.p.require(all(d.p.digest(a.ROOT / n) == h for n, h in saved["prior_pins"].items()
                   if n != CHANGED), "COLD_ONLY_APPROVED_SOURCE_DELTA")
    d.p.require(all(d.p.digest(Path(n)) == h for n, h in saved["predecessor_files"].items()), "COLD_OLD_OUTPUT_CHANGED")
    d.p.require(not d.LANE.exists() and not d.SCRATCH.exists(), "COLD_CREATE_ONLY_NO_RETRY")
    old = json.loads((OLD / "entry.json").read_bytes())
    pins = dict(saved["prior_pins"])
    pins.update({n: d.p.digest(a.ROOT / n) for n in (CHANGED, *NEW)})
    payload = dict(old, pins=pins, status="SEALED_NOT_EXECUTED", recovery="APPROVED_SAVED_PACKET_COLD",
        predecessor_files=saved["predecessor_files"], resources=resources(),
        reused_gates="24_SOURCE_PASS_PLUS_58_DEPENDENCY_VALID_PASS; NEW_COLD_TESTS_REQUIRED",
        used_financial_invocations=1, used_proposals=0,
        cleanup_inventory=[str(d.SCRATCH), str(OLD.parent / "scratch/runtime-actual-03"),
                           str(OLD.parent / "scratch/runtime-actual-04"),
                           str(d.EXTERNAL / "wheel"), str(d.EXTERNAL / "sdist")])
    d.LANE.mkdir(); d.SCRATCH.mkdir()
    for name in ("home", "tmp", "cache"):
        (d.SCRATCH / name).mkdir()
    for kind in ("wheel", "sdist"):
        write_file(d.LANE, "installed-" + kind + ".json", (OLD / ("installed-" + kind + ".json")).read_bytes())
    d.save(d.LANE / "entry.json", payload)
    entry()
    return dict(status="SEALED", pins=len(pins), financial_calls=0, prior_cost=prior_cost())


def entry():
    result = original_entry()
    d.p.require(all(d.p.digest(Path(n)) == h for n, h in result["predecessor_files"].items()), "COLD_PREDECESSOR_CHANGED")
    return result


def admission(kind, receipts, now):
    d.p.require(kind in d.ORDER, "COLD_EXPLICIT_WORK_NO_PEXEC_RETRY")
    index = d.ORDER.index(kind)
    d.p.require(set(receipts) == set(d.ORDER[:index]), "COLD_NO_RETRY_OR_MISSING_GATE")
    d.p.require(all(r["status"] == "PASS" for r in receipts.values()), "COLD_FIRST_ERROR_STOP")
    remaining = sum(d.TIMEOUT[g] for g in d.ORDER[index:])
    d.p.require(prior_cost() + sum(r["seconds"] for r in receipts.values()) + remaining + 135 <= 900,
                "COLD_CUMULATIVE_COMMAND_BUDGET")
    d.p.require(now + remaining + 135 < d.DEADLINE, "COLD_UNCHANGED_WALL_DEADLINE")


def worker(kind):
    if kind != "cold":
        return original_worker(kind)
    entry()
    from .sourceprep_driver import NoRuntime, no_io
    sys.meta_path.insert(0, NoRuntime()); sys.addaudithook(no_io)
    from . import runtime_pexec as r
    output = OLD / "output-pexec/pexec"
    saved = json.loads((output / "packet-saved.json").read_bytes())
    packet = r._support("limited165.packets").read_packet(output / "packet", manifest_sha256=saved["manifest_sha256"])
    result = r.validate_packet(packet, r._sealed()[0])
    d.save(d.LANE / "cold-result.json", dict(result, native_accounts_reexecuted=0,
        original_fail_retained=True, original_packet=str(output / "packet")))
    return 0


def cleanup():
    from .cleanup import host_owners
    from .owner import runtime_owner
    started = time.monotonic()
    sealed = entry()
    roots = [Path(p) for p in sealed["cleanup_inventory"]]
    with runtime_owner(a.ROOT / ".maturin/q121-runtime-owner.lock", phase="runtime-cold-cleanup", command=[__file__]):
        for p in roots:
            d.p.canonical(p)
        pids, busy = host_owners(roots)
        d.p.require(not busy, "COLD_CLEANUP_BUSY")
        protected = {str(p): d.p.digest(p) for p in d.LANE.rglob("*") if p.is_file()}
        before = shutil.disk_usage(a.ROOT).free
        allocated = sum(d.scratch_allocated(p) for p in roots)
        for p in roots:
            if p.exists():
                shutil.rmtree(p)
        if d.EXTERNAL.exists():
            d.EXTERNAL.rmdir()
        entry()
        d.p.require(all(d.p.digest(Path(n)) == h for n, h in protected.items()), "COLD_CLEANUP_CUSTODY")
        result = dict(status="PASS_SCOPED_CLEANUP", host_pids_checked=pids, busy=busy,
            protected_files=len(protected), removed_allocated_bytes=allocated,
            observed_free_delta_bytes=shutil.disk_usage(a.ROOT).free-before,
            scratch_remaining_bytes=sum(d.scratch_allocated(p) for p in roots), seconds=time.monotonic()-started)
        d.save(d.LANE / "cleanup.json", result)
        return result


d.resources, d.entry, d.admission, d.worker = resources, entry, admission, worker

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "seal", "cleanup", "worker", *d.ORDER))
    parser.add_argument("--kind", choices=d.ORDER)
    args = parser.parse_args()
    if args.action == "worker":
        raise SystemExit(worker(args.kind))
    result = (prepare() if args.action == "prepare" else seal() if args.action == "seal"
              else cleanup() if args.action == "cleanup" else d.command(args.action))
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(int(result.get("status") == "FAIL_RETAINED"))
