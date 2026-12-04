"""Exactly two approved fixture loaders; cumulative runtime grant is unchanged."""
import argparse
import ast
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from . import runtime_actual as a
from .campaign164_store import write_file

d = a.d
OLD = a.PHASE / "runtime-actual-02"
PREP = a.PHASE / "runtime-fixture-prep-01"
TEST = "tests/tools/test_runtime_installed.py"
FIXED = ("test_identity_writes_common_result_only_after_transport_and_final_checks",
         "test_pexec_uses_uncreated_nested_directory_and_outer_common_result")
REGISTRATION = "docs/upgrades/q121-16/RUNTIME_FIXTURE_RECOVERY_REGISTRATION.md"
d.LANE, d.SCRATCH = a.PHASE / "runtime-actual-03", a.PHASE / "scratch/runtime-actual-03"
d.EXTERNAL = Path("/tmp/quantbt-q121-runtime-actual-03")
d.WORKER_MODULE = "tools.q121_runtime.runtime_fixture"
a.PRIOR = (*a.PRIOR, "runtime-actual-02")
a.CHANGED = (*a.CHANGED, TEST)
d.SOURCES = (*d.SOURCES, "tools/q121_runtime/runtime_fixture.py", REGISTRATION)
d.TESTS = (*(TEST + "::" + n for n in (*FIXED,
    "test_prebootstrap_failure_is_saved_and_propagated_without_pass_result")),
    "tests/tools/test_runtime_pexec.py",
    "tests/tools/test_runtime_dtype.py::test_actual_snapshot_layout_dtype_is_retained_without_financial_import",
    "tests/tools/test_runtime_dtype.py::test_full_codec_keeps_other_fields_when_dtype_metadata_is_unsupported")
original_resources, original_admission = d.resources, d.admission


def prior_cost():
    total = 0.
    for name in ("runtime-actual-01", "runtime-actual-02"):
        lane = a.PHASE / name
        for path in (*lane.glob("commands/*/receipt.json"), lane / "cleanup.json"):
            if path.is_file():
                total += json.loads(path.read_bytes())["seconds"]
    return total


def resources(*, opening=False):
    result = original_resources(opening=opening)
    extra = d.scratch_allocated(PREP)
    result["combined_successor_retained_bytes"] += extra
    d.p.require(result["combined_successor_retained_bytes"] <= 64 * 1024**2,
                "FIXTURE_COMBINED_RETENTION")
    if "package_retained_bytes" in result:
        d.p.require(result["package_retained_bytes"] + result["prior_successor_retained_bytes"] + extra
                    <= 512 * 1024**2, "FIXTURE_PACKAGE_RETENTION")
    result["prior_same_grant_command_cleanup_seconds"] = prior_cost()
    return result


def admission(kind, receipts, now):
    original_admission(kind, receipts, now)
    remaining = sum(d.TIMEOUT[g] for g in d.ORDER[d.ORDER.index(kind):])
    d.p.require(prior_cost() + sum(r["seconds"] for r in receipts.values()) + remaining + 135 <= 900,
                "FIXTURE_CUMULATIVE_GRANT_BUDGET")


def prepare():
    resources(opening=True)
    d.p.require(not PREP.exists(), "FIXTURE_CUSTODY_CREATE_ONLY")
    entry = json.loads((OLD / "entry.json").read_bytes())
    d.p.require(all(d.p.digest(a.ROOT / n) == h for n, h in entry["pins"].items()),
                "FAILED_LANE_SOURCE_CHANGED_BEFORE_CUSTODY")
    PREP.mkdir()
    write_file(PREP, "original-test_runtime_installed.py", (a.ROOT / TEST).read_bytes())
    d.save(PREP / "registration.json", dict(prior_pins=entry["pins"], start=d.START, deadline=d.DEADLINE,
        old_inputs={str(p): d.p.digest(p) for p in (OLD / "entry.json", OLD / "pure-junit.xml",
                                                   OLD / "commands/pure/receipt.json")}, resources=resources()))
    return dict(status="PRESERVED_TWO_FIXTURE_SOURCE", financial_calls=0)


def seal():
    saved = json.loads((PREP / "registration.json").read_bytes())
    d.p.require(all(d.p.digest(a.ROOT / n) == h for n, h in saved["prior_pins"].items() if n != TEST),
                "FIXTURE_ONLY_APPROVED_SOURCE_DELTA")
    d.p.require(all(d.p.digest(Path(n)) == h for n, h in saved["old_inputs"].items()), "FIXTURE_OLD_RECEIPT_CHANGED")
    before = ast.parse((PREP / "original-test_runtime_installed.py").read_bytes())
    after = ast.parse((a.ROOT / TEST).read_bytes())
    new = {n.name: ast.dump(n) for n in after.body if isinstance(n, ast.FunctionDef)}
    d.p.require(all(ast.dump(n) == new.get(n.name) for n in before.body
                   if isinstance(n, ast.FunctionDef) and n.name not in FIXED), "FIXTURE_UNRELATED_TEST_CHANGED")
    reused = [dict(classname=n.get("classname"), name=n.get("name"), status="REUSED_PASS_NOT_RERUN")
              for n in ET.parse(OLD / "pure-junit.xml").getroot().iter("testcase")
              if n.find("failure") is None and n.find("error") is None and n.find("skipped") is None]
    d.p.require(len(reused) == 58, "EXACT_FIFTY_EIGHT_PASS_ROSTER")
    d.save(PREP / "reuse.json", dict(status="PASS_SOURCE_AST_DEPENDENCY_REUSE", nodes=reused))
    d.SOURCES = tuple(sorted(set(d.SOURCES) | set(saved["prior_pins"])))
    return a.seal()


d.resources, d.admission = resources, admission

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "seal", "cleanup", "worker", *d.ORDER))
    parser.add_argument("--kind", choices=d.ORDER)
    args = parser.parse_args()
    if args.action == "worker":
        raise SystemExit(d.worker(args.kind))
    result = (prepare() if args.action == "prepare" else seal() if args.action == "seal"
              else d.cleanup() if args.action == "cleanup" else d.command(args.action))
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(int(result.get("status") == "FAIL_RETAINED"))
