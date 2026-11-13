"""One owner-approved measured-output admission; no inherited expired grant."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from . import runtime_driver as d
from .campaign164_store import write_file

ROOT, PHASE = d.ROOT, d.PHASE
CUSTODY = PHASE / "runtime-actual-prep-01"
PREDECESSOR = PHASE / "wfo-ast-01"
CHANGED = ("tools/q121_runtime/runtime_driver.py", "tools/q121_runtime/runtime_installed.py",
           "tools/q121_runtime/runtime_stage.py", "tools/q121_runtime/runtime_pexec.py")
REGISTRATION = "docs/upgrades/q121-16/RUNTIME_ACTUAL_REGISTRATION.md"
NEW = ("tools/q121_runtime/runtime_actual.py", "tools/q121_runtime/runtime_admission.py",
       "tests/tools/test_runtime_admission.py", REGISTRATION,
       "tools/q121_runtime/runtime_custody.py", "docs/upgrades/q121-16/RUNTIME_ACTUAL_REVIEW_ERRATA.md")
PRIOR = ("runtime-successor-01", "runtime-bounds-source-01", "wfo-source-01", "wfo-ast-01", "runtime-actual-01")
d.START, d.DEADLINE = 1794590349, 1794593949
d.LANE, d.SCRATCH = PHASE / "runtime-actual-02", PHASE / "scratch/runtime-actual-02"
d.EXTERNAL = Path("/tmp/quantbt-q121-runtime-actual-02")
d.WORKER_MODULE = "tools.q121_runtime.runtime_actual"
d.SOURCES = (*d.SOURCES, *NEW)
d.TESTS = ("tests/tools/test_runtime_admission.py", "tests/tools/test_runtime_installed.py",
    "tests/tools/test_runtime_pexec.py",
    "tests/tools/test_runtime_dtype.py::test_actual_snapshot_layout_dtype_is_retained_without_financial_import",
    "tests/tools/test_runtime_dtype.py::test_full_codec_keeps_other_fields_when_dtype_metadata_is_unsupported")
original_resources = d.resources


def resources(*, opening=False):
    result = original_resources(opening=opening)
    extra = sum(d.scratch_allocated(PHASE / n) for n in PRIOR) + d.scratch_allocated(CUSTODY)
    result["prior_successor_retained_bytes"] = extra
    result["combined_successor_retained_bytes"] = result["retained_bytes"] + extra
    d.p.require(result["combined_successor_retained_bytes"] <= 64 * 1024**2, "ACTUAL_COMBINED_SUCCESSOR_RETENTION")
    if "package_retained_bytes" in result:
        d.p.require(result["package_retained_bytes"] + extra <= 512 * 1024**2, "ACTUAL_PACKAGE_RETENTION")
    return result


def prepare():
    resources(opening=True)
    d.p.require(not CUSTODY.exists(), "ACTUAL_CUSTODY_CREATE_ONLY")
    previous = json.loads((PREDECESSOR / "commands/final_architecture/intent.json").read_bytes())["pins"]
    d.p.require(all(d.p.digest(ROOT / n) == h for n, h in previous.items()), "ACTUAL_PREDECESSOR_SOURCE_DRIFT")
    CUSTODY.mkdir()
    for name in CHANGED:
        write_file(CUSTODY, "original-" + name.split("/")[-1], (ROOT / name).read_bytes())
    d.save(CUSTODY / "registration.json", dict(start=d.START, deadline=d.DEADLINE,
        prior_pins=previous, registration=REGISTRATION, resources=resources(), financial_calls=0))
    return dict(status="PRESERVED_SOURCE_ONLY", financial_calls=0)


def seal():
    previous = json.loads((CUSTODY / "registration.json").read_bytes())["prior_pins"]
    d.p.require(all(d.p.digest(ROOT / n) == h for n, h in previous.items() if n not in CHANGED),
                "ACTUAL_UNRELATED_SOURCE_DRIFT")
    d.SOURCES = tuple(sorted(set(d.SOURCES) | set(previous)))
    from .runtime_admission import approved_policy
    d.OUTPUT_ADMISSION = approved_policy()
    return d.seal()


d.resources = resources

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
