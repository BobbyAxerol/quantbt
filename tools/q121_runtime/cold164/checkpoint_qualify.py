"""Serial source-pinned U08 cold tests and canonical readback, never finance."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import isclose, log
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from ..owner import runtime_owner

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / ".maturin/q121-16-4/attempt-001/u08-checkpoints-01"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def verify_pins(pins):
    for name, expected in pins.items():
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or digest(path) != expected:
            raise ValueError("source/input pin changed: " + name)


def resources():
    s = os.statvfs(EVIDENCE)
    retained = sum(p.stat().st_blocks * 512 for p in EVIDENCE.parent.rglob("*")
                   if p.is_file() and EVIDENCE / "scratch" not in p.parents)
    incremental = sum(p.stat().st_blocks * 512 for p in EVIDENCE.rglob("*")
                      if p.is_file() and EVIDENCE / "scratch" not in p.parents)
    scratch = sum(p.stat().st_blocks * 512 for p in (EVIDENCE / "scratch").rglob("*") if p.is_file())
    charged = sum(json.loads(p.read_text())["seconds"] for root in (
        EVIDENCE, EVIDENCE.parent / "cold-supplement-01") for p in root.glob("commands/*/receipt.json"))
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    if (s.f_bavail * s.f_frsize < 5 * 1024**3 + 32 * 1024**2 or s.f_favail < 10000
            or ram < 512 * 1024**2 or retained >= 128 * 1024**2 or incremental >= 4 * 1024**2
            or scratch > 32 * 1024**2
            or charged + 120 > 600):
        raise ValueError("U08 bounded resource gate failed")
    return dict(phase_path_accounted_bytes=retained, incremental_bytes=incremental, scratch_bytes=scratch,
                prior_qualification_seconds=charged, free_bytes=s.f_bavail * s.f_frsize,
                free_inodes=s.f_favail, available_ram=ram)


def saved(entry):
    from .archives import ArchiveDeclaration, Revision
    from .canonical import NativeCurrencyBinding, canonical_checkpoint_panel
    from .checkpoints import CONVENTION, project_checkpoints
    from .packets import read_packet

    results = []
    for row in entry["packets"]:
        oracle_path = ROOT / row["root"] / "oracle.json"
        if (digest(oracle_path) != row["oracle_sha256"]
                or json.loads(oracle_path.read_text())["status"] != row["oracle_status"]):
            raise ValueError("retained independent accounting receipt differs")
        packet = read_packet(ROOT / row["root"], manifest_sha256=row["manifest_sha256"],
                             extra_sha256=row["extra_sha256"], allowed_store_root=EVIDENCE.parent)
        declaration = ArchiveDeclaration(
            "q121164-retrospective", packet.entry["key"], entry["artifact_available_at_ns"],
            (Revision("packet", 0), Revision("request", 0, (("packet", 0),)),
             Revision("report", 0, (("packet", 0), ("request", 0)))),
            tuple(row["invalid_indices"]), external_flows="ATTESTED_NONE")
        projection = project_checkpoints(packet, declaration, convention=CONVENTION)
        sidecar = projection.record["sidecar"]
        if sidecar["snapshots"] != row["snapshots"] or len(projection.record["points"]) != 4:
            raise ValueError("predeclared raw/checkpoint coverage differs")
        binding = NativeCurrencyBinding(row["currency"], row["currency_authority"],
                                        entry["source_pins"][row["currency_authority"]],
                                        entry["source_pins"]["tools/q121_runtime/stage3164_native_inputs.py"])
        bundle, plan, panel = canonical_checkpoint_panel(packet, projection, binding)
        result = panel.data
        if result["status"] != "SUPPORTED_RETURN" or result["qualified_intervals"] != 3:
            raise ValueError("retained checkpoint chain not fully supported: " + str(result["reasons"]))
        equities = [Fraction(str(p["equity"])) for p in projection.record["points"]]
        expected = [float(b / a - 1) for a, b in zip(equities, equities[1:])]
        actual = [r["simple_net_return"] for r in result["rows"][1:]]
        if not all(isclose(a, b, rel_tol=1e-12, abs_tol=1e-12) for a, b in zip(actual, expected)):
            raise ValueError("independent Fraction supplied-NAV ratio differs")
        whole = float(equities[-1] / equities[0] - 1)
        if not isclose(result["metrics"]["total_return"]["value"], whole, abs_tol=1e-12):
            raise ValueError("whole exact supplied-NAV growth differs")
        if not isclose(sum(r["log_net_return"] for r in result["rows"][1:]),
                       log(float(equities[-1] / equities[0])), abs_tol=1e-12):
            raise ValueError("log chain differs")
        # Persist canonical artifacts and the complete audit mapping, never a copied native tape.
        prefix = "calendar" if row["currency"] == "USDC" else "shared"
        save(EVIDENCE / "commands" / entry["command"] / (prefix + "-bundle.json"), bundle.record.data)
        save(EVIDENCE / "commands" / entry["command"] / (prefix + "-panel.json"), result)
        projection_data = json.loads(json.dumps(projection.record, default=lambda v: dict(v)))
        save(EVIDENCE / "commands" / entry["command"] / (prefix + "-projection.json"), projection_data)
        results.append(dict(key=packet.entry["key"], currency=binding.currency,
                            projection_id=projection.identity, bundle_id=bundle.identity,
                            plan_id=plan.identity, panel_id=panel.identity,
                            raw_snapshots=sidecar["snapshots"], checkpoints=4, intervals=3,
                            invalid_event_indices=list(sidecar["invalid_indices"]),
                            invalid_selected_rows=list(sidecar["invalid_selected_rows"]),
                            total_return=whole, raw_terminal_nav_not_recomputed=float(equities[-1]),
                            independent_supplied_nav_ratio="PASS", eventwise_validity_claim=False,
                            frequency="ORIGINAL_IRREGULAR_NOT_DAILY", source_native_wheel=packet.entry["native_wheel_sha256"]))
    return dict(status="PASS_BOUNDED_COLD_CHECKPOINT_CANONICAL_CHAIN", packets=results,
                native_financial_runs=0, account_recomputations=0, installed_consumer_proof=False,
                corrected_vintage_pair=False, paired_economic_or_dependence_claim=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entry", type=Path, required=True)
    parser.add_argument("--entry-sha256", required=True)
    parser.add_argument("--command", required=True)
    parser.add_argument("--role", choices=("tests", "saved"), required=True)
    args = parser.parse_args()
    if (not sys.dont_write_bytecode or os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") != "1"
            or any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"))):
        raise ValueError("explicit single-thread, no-plugin/bytecode worker required")
    if digest(args.entry) != args.entry_sha256:
        raise ValueError("U08 entry changed")
    entry = json.loads(args.entry.read_text())
    if (entry["native_finance_authorized"] is not False or not args.command.isascii()
            or not args.command.replace("-", "").isalnum()):
        raise ValueError("cold authority and safe command name required")
    verify_pins(entry["source_pins"])
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121164-u08-cold", command=sys.argv):
        if args.role == "saved":
            passing = [json.loads(p.read_text()) for p in EVIDENCE.glob("commands/tests-*/receipt.json")]
            if not any(p["status"] == "PASS_COLD_CHECKPOINT_ONLY" and p["entry_sha256"] == args.entry_sha256
                       for p in passing):
                raise ValueError("same-source pure gate required before cold canonical readback")
        before = resources();output = EVIDENCE / "commands" / args.command
        output.mkdir(parents=True, exist_ok=False)
        start = time.monotonic();code = 1;error = None;boundary = None
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
        try:
            from .canonical_boundary import CanonicalColdBoundary
            boundary = CanonicalColdBoundary(ROOT);boundary.install()
            if args.role == "tests":
                import pytest
                (EVIDENCE / "scratch").mkdir(exist_ok=True)
                code = int(pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider",
                    "--basetemp=" + str(EVIDENCE / "scratch" / args.command),
                    "--junitxml=" + str(output / "junit.xml"), *entry["tests"]]))
            else:
                save(output / "readback.json", saved(entry | {"command": args.command}))
                code = 0
            verify_pins(entry["source_pins"])
        except BaseException as exc:
            error = repr(exc);traceback.print_exc()
        try:
            report = boundary.report() if boundary is not None else {"status": "FAIL_RETAINED"}
        except BaseException as exc:
            report = dict(status="FAIL_RETAINED", error=repr(exc))
        good = code == 0 and error is None and not report.get("violations") and report["status"].startswith("PASS")
        receipt = dict(status="PASS_COLD_CHECKPOINT_ONLY" if good else "FAIL_RETAINED",
                       role=args.role, error=error, code=code, entry_sha256=args.entry_sha256,
                       seconds=time.monotonic() - start,
                       max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       boundary=report, resources_before=before, resources_after=resources(),
                       positive_checkpoint_chain_executed=args.role == "saved" and good,
                       new_native_financial_runs=0, account_recomputations=0)
        save(output / "receipt.json", receipt)
        print(json.dumps(receipt, sort_keys=True))
        return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
