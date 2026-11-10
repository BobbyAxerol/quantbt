"""One guarded C1 test/readback worker, never a financial session launcher."""
from __future__ import annotations

import argparse
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from .boundary import ColdBoundary
from ..owner import runtime_owner

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / ".maturin/q121-16-4/attempt-001/cold-supplement-01"


def _digest(path):
    return sha256(path.read_bytes()).hexdigest()


def _resources():
    space = os.statvfs(EVIDENCE)
    available = next(int(line.split()[1]) * 1024 for line in Path("/proc/meminfo").read_text().splitlines()
                     if line.startswith("MemAvailable:"))
    retained = sum(p.stat().st_blocks * 512 for p in EVIDENCE.parent.rglob("*")
                   if p.is_file() and EVIDENCE / "scratch" not in p.parents)
    charged = sum(json.loads(p.read_text())["seconds"] for p in EVIDENCE.glob("commands/*/receipt.json"))
    if (space.f_bavail * space.f_frsize < 5 * 1024**3 + 32 * 1024**2 or space.f_favail < 10000
            or available < 512 * 1024**2 or retained >= 128 * 1024**2 or charged + 120 > 600):
        raise ValueError("cold resource/admission guard; do not retry without headroom")


def _saved(entry):
    from .archives import ArchiveDeclaration, Revision, inspect_archive
    from .packets import read_packet
    from .trace import compare_triangle_trace, project_triangle_packet

    results = []
    for row in entry["packets"]:
        packet = read_packet(ROOT / row["root"], manifest_sha256=row["manifest_sha256"],
                             extra_sha256=row["extra_sha256"], allowed_store_root=EVIDENCE.parent)
        declaration = ArchiveDeclaration(
            "q121164-retrospective", packet.entry["key"], time.time_ns(),
            (Revision("packet", 0), Revision("request", 0, (("packet", 0),)),
             Revision("report", 0, (("packet", 0), ("request", 0)))),
            tuple(row["invalid_indices"]), external_flows="ATTESTED_NONE")
        report = inspect_archive(packet, declaration)
        for field in ("snapshots", "distinct_sampled_times", "invalid_indices"):
            if report[field] != row[field]:
                raise ValueError("retained input mapping differs: " + field)
        if report["canonical_returns"] is not None or report["positive_chain_executed"]:
            raise ValueError("positive U08 chain not authorized")
        unknown_flow = inspect_archive(packet, replace(declaration, external_flows="UNKNOWN"))
        if "EXTERNAL_FLOW_RECONCILIATION_REQUIRED" not in unknown_flow["blockers"]:
            raise ValueError("unknown external flow was silently normalized")
        report["unknown_flow_control"] = "BLOCKED_AS_REQUIRED"
        report["revision_scope"] = "ARCHIVE_COMPANION_REVISION_ZERO_NOT_OBSERVED_MARKET_VINTAGE_PAIR"
        results.append(report)
    triangle_path = ROOT / entry["triangle"]["path"]
    if _digest(triangle_path) != entry["triangle"]["sha256"]:
        raise ValueError("triangle packet pin mismatch")
    triangle = json.loads(triangle_path.read_bytes())
    projection = project_triangle_packet(triangle)
    comparison = compare_triangle_trace(projection)
    if comparison.first_divergence is not None:
        raise ValueError("unexpected retained triangle limited-projection divergence")
    events = list(projection.events)
    events[1] = replace(events[1], fill_delta_lots=events[1].fill_delta_lots + 1)
    corruption = compare_triangle_trace(replace(projection, events=tuple(events)))
    mismatch = corruption.first_divergence
    if mismatch is None or (mismatch.event_index, mismatch.field, mismatch.expected, mismatch.actual) != (
            1, "fill_delta_lots", 1980000, 1980001):
        raise ValueError("corruption did not identify the first divergent event/field")
    return {"status": "PASS_COLD_MAPPING_NEGATIVES_AND_LIMITED_REFERENCE_ONLY",
            "u08": results, "u10": comparison.to_dict(), "u10_corruption": corruption.to_dict(),
            "native_financial_runs": 0, "account_recomputations": 0,
            "positive_apf_chain": "NOT_AUTHORIZED_NOT_RUN", "full_u10_economic_trace": "NOT_QUALIFIED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entry", type=Path, required=True)
    parser.add_argument("--entry-sha256", required=True)
    parser.add_argument("--role", choices=("tests", "saved"), required=True)
    parser.add_argument("--command", required=True)
    args = parser.parse_args()
    if (not sys.dont_write_bytecode or os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") != "1"
            or any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"))):
        raise ValueError("explicit cold single-thread/plugin/bytecode environment required")
    if _digest(args.entry) != args.entry_sha256:
        raise ValueError("cold entry hash mismatch")
    entry = json.loads(args.entry.read_bytes())
    if entry["native_finance_authorized"] is not False:
        raise ValueError("cold execution authority required")
    for path, digest in entry["source_pins"].items():
        if _digest(ROOT / path) != digest:
            raise ValueError("pinned source changed: " + path)
    if not args.command.isascii() or not args.command.replace("-", "").isalnum():
        raise ValueError("safe create-only command name required")
    output = EVIDENCE / "commands" / args.command
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121164-cold", command=sys.argv):
        _resources()
        output.mkdir(parents=True, exist_ok=False)
        return _execute(args, entry, output)


def _execute(args, entry, output):
    boundary = ColdBoundary();start = time.monotonic();error = None;code = 1;result = None
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    boundary.install()
    try:
        if args.role == "tests":
            import pytest
            (EVIDENCE / "scratch").mkdir(exist_ok=True)
            code = int(pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider",
                                   "--basetemp=" + str(EVIDENCE / "scratch" / args.command),
                                   "--junitxml=" + str(output / "junit.xml"), *entry["tests"]]))
        else:
            result = _saved(entry)
            with (output / "readback.json").open("x") as stream:
                json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
                stream.write("\n")
            code = 0
        for path, digest in entry["source_pins"].items():
            if _digest(ROOT / path) != digest:
                raise ValueError("pinned source changed during command: " + path)
    except BaseException as exc:
        error = repr(exc);traceback.print_exc()
    finally:
        try:
            guard = boundary.report()
        except BaseException as exc:
            guard = {"status": "FAIL_RETAINED", "error": repr(exc)}
        good = code == 0 and error is None and guard["status"] == "PASS_COLD_BOUNDARY"
        receipt = {"status": "PASS_COLD_ONLY" if good else "FAIL_RETAINED", "role": args.role,
                   "code": code, "error": error, "boundary": guard, "entry_sha256": args.entry_sha256,
                   "seconds": time.monotonic() - start, "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   "new_native_financial_runs": 0, "positive_apf_chain_executed": False}
        with (output / "receipt.json").open("x") as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2, allow_nan=False);stream.write("\n")
        print(json.dumps(receipt, sort_keys=True))
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
