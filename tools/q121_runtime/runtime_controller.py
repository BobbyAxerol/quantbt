"""Two approved controller repairs; reuse cold PASS, no account retry."""
import argparse
import json
from pathlib import Path

from . import runtime_cold as c
from .campaign164_store import write_file

d, a = c.d, c.a
OLD = a.PHASE / "runtime-actual-04"
PREP = a.PHASE / "runtime-controller-prep-01"
CHANGED = "tools/q121_runtime/runtime_cold.py"
NEW = ("tools/q121_runtime/runtime_controller.py", "tests/tools/test_runtime_controller.py",
       "docs/upgrades/q121-16/RUNTIME_CONTROLLER_REGISTRATION.md")
d.LANE, d.SCRATCH = a.PHASE / "runtime-actual-05", a.PHASE / "scratch/runtime-actual-05"
d.WORKER_MODULE = "tools.q121_runtime.runtime_controller"
a.PRIOR = (*a.PRIOR, "runtime-actual-04")
d.ORDER = ("collect", "pure", "architecture", "identity-wheel", "identity-sdist", "installed-wheel", "installed-sdist")
d.TIMEOUT = dict(zip(d.ORDER, (15, 30, 15, 15, 15, 90, 90)))
d.TESTS = ("tests/tools/test_runtime_controller.py",)
c.NEW = (*c.NEW, *NEW, str((PREP / "registration.json").relative_to(a.ROOT)))
old_cost, old_entry, old_resources = c.prior_cost, d.entry, d.resources


def prior_cost():
    return old_cost() + sum(json.loads(p.read_bytes())["seconds"]
        for p in (*OLD.glob("commands/*/receipt.json"), OLD / "cleanup.json") if p.is_file())


def resources(*, opening=False):
    result = old_resources(opening=opening)
    extra = d.scratch_allocated(PREP)
    result["combined_successor_retained_bytes"] += extra
    d.p.require(result["combined_successor_retained_bytes"] <= 64 * 1024**2, "CONTROLLER_RETENTION")
    return result


def prepare():
    resources(opening=True)
    d.p.require(not PREP.exists(), "CONTROLLER_CREATE_ONLY_CUSTODY")
    old = json.loads((OLD / "entry.json").read_bytes())
    d.p.require(all(d.p.digest(a.ROOT / n) == h for n, h in old["pins"].items()), "CONTROLLER_SOURCE_BEFORE_CUSTODY")
    PREP.mkdir()
    write_file(PREP, "original-runtime_cold.py", (a.ROOT / CHANGED).read_bytes())
    d.save(PREP / "registration.json", dict(pins=old["pins"],
        predecessor_files={str(p): d.p.digest(p) for p in OLD.rglob("*") if p.is_file()}))
    return dict(status="PRESERVED_CONTROLLER_SOURCE", financial_calls=0)


def entry():
    result = old_entry()
    saved = json.loads((PREP / "registration.json").read_bytes())
    d.p.require(all(d.p.digest(Path(n)) == h for n, h in saved["predecessor_files"].items()), "CONTROLLER_OLD_RECEIPTS_CHANGED")
    return result


def seal():
    saved = json.loads((PREP / "registration.json").read_bytes())
    d.p.require(all(d.p.digest(a.ROOT / n) == h for n, h in saved["pins"].items() if n != CHANGED), "CONTROLLER_ONLY_APPROVED_DELTA")
    d.p.require(json.loads((OLD / "cold-result.json").read_bytes())["status"] == "PASS", "CONTROLLER_COLD_PASS_REQUIRED")
    result = c.seal()
    entry()
    return result


c.prior_cost = prior_cost
d.resources, d.entry = resources, entry

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "seal", "cleanup", "worker", *d.ORDER))
    parser.add_argument("--kind", choices=d.ORDER)
    args = parser.parse_args()
    if args.action == "worker":
        raise SystemExit(d.worker(args.kind))
    result = (prepare() if args.action == "prepare" else seal() if args.action == "seal"
              else c.cleanup() if args.action == "cleanup" else d.command(args.action))
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(int(result.get("status") == "FAIL_RETAINED"))
