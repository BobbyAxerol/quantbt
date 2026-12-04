"""Bounded source-family examples, literal oracle reconciliation and cost data.

Run only via qualify.py with the registered candidate. These are public
synthetic fixtures, not installed examples, observed markets or alpha studies.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import canonical_json
from quantbt.core.financial_replay import native_financial_module
from tests.families_q12112.funding_calendar import (
    calendar_expiry, carry_round_trip, late_after_exit, partial_basket, stat_pair, PrefixRatioPolicy,
)
from tests.families_q12112.receipt_options import option_request, receipt_request, joint_request
from tests.families_q12112.support import balances, run
from tests.families_q12112.triangle_venues import prefunded, TransferPolicy
from tests.packages_q12111.test_public_packages import triangle


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cases():
    return (
        ("basis", "basis", lambda: carry_round_trip(rate="0"), 991.8, None, None),
        ("funding", "funding", carry_round_trip, 992.0, None, None),
        ("financed_spot_perp", "spot_perp_cash_carry", lambda: carry_round_trip(financed=True), 988.0, None, None),
        ("calendar_roll", "calendar_spread", lambda: calendar_expiry(roll=True, as_of=44), 1007.0, None, None),
        ("stat_pair", "stat_arb_pair", stat_pair, 997.0, PrefixRatioPolicy, None),
        ("basket", "index_basket", partial_basket, 149.2, None, None),
        ("triangle", "triangular", triangle, 97.0299, None, None),
        ("triangle_partial", "triangular", lambda: triangle(partial=True), 97.51, None, None),
        ("prefunded", "cross_exchange", prefunded, 1199.96, None, {0:"venue-A", 1:"venue-B"}),
        ("transfer", "cross_exchange", lambda: prefunded(transfer=True), 1004.0, TransferPolicy, {0:"venue-A", 1:"venue-B"}),
        *(("receipt_" + form, "receipt_debt_hedge", lambda form=form: receipt_request(form, pilot=True),
           1045.846, None, None) for form in ("distribution", "rebase", "share")),
        ("european_option", "european_options_hedge", lambda: option_request(pilot=True), 999.8, None, None),
        ("joint_margin", "portfolio", lambda: joint_request(close_hedge=True, pilot=True), 999.7, None, None),
    )


def packet(result):
    native, execution = result.native, result.native.order_execution
    return {"summary": result.summary(), "balances": [list(key) + list(value) for key, value in sorted(balances(result).items())],
        "positions": {"keys": native.position_keys.reshape(-1, 2).tolist(), "lots": native.position_lots.tolist(),
                      "basis": native.position_basis.tolist()},
        "carry_trace": native.carry_trace.reshape(-1, 9).tolist(),
        "orders": {name:getattr(execution, name).tolist() for name in (
            "report_ids", "report_keys", "report_times", "report_fill_delta_lots", "report_fee_counts", "order_quantities")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--historical-funding", action="store_true", help="Include approved delayed entitlement closure on the new candidate")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / ".maturin/q121-12/attempt-001"):
        raise ValueError("registered phase output required")
    output.mkdir(exist_ok=False)
    records, cost = [], []
    fixtures = cases()
    if args.historical_funding:
        fixtures += (("funding_after_exit", "spot_perp_cash_carry", late_after_exit, 992.0, None, None),)
    for name, family, builder, expected_nav, policy, partitions in fixtures:
        value = builder()
        facade = "options" if family == "european_options_hedge" else None
        result = run(value, family=family, facade=facade,
                     strategy=policy() if policy else None, partitions=partitions)
        if result.nav is None or abs(result.nav - expected_nav) > 1e-9:
            raise AssertionError(f"literal NAV first divergence: {name}: {result.nav} != {expected_nav}")
        body = packet(result)
        # Same financial request on the pre-existing event facade: adapter
        # equivalence only. Literal oracles in tests are the accounting check.
        event = QuantBTEndpoint.event_driven(accounting_backend="native_currency_v1", backend="rust",
            input_mode="strategy" if policy else "orders", profile="audit").simulate(
                financial_request=value, strategy=policy() if policy else None)
        first_divergence = next((key for key in ("balances", "positions", "carry_trace", "orders")
                                 if body[key] != packet(event)[key]), None)
        if first_divergence is not None:
            raise AssertionError(f"public facade divergence: {name}/{first_divergence}")
        path = output / (name + ".json")
        record = {"id":name, "family":family, "request_sha256":hashlib.sha256(canonical_json(value).encode()).hexdigest(),
            "policy": None if policy is None else policy.__name__, "expected_nav":expected_nav,
            "actual_nav":result.nav, "first_divergence":first_divergence,
            "classification":"PUBLIC_SYNTHETIC_GENERIC_POLICY_NOT_OBSERVED", **body}
        save(path, record)
        records.append({"id":name, "family":family, "path":str(path.relative_to(ROOT)), "sha256":sha(path),
            "actual_fills":result.native.order_execution.original_fill_count, "nav":result.nav,
            "expected_nav":expected_nav, "first_divergence":first_divergence})
        for retention in ("score", "compact", "audit"):
            timings, sizes, first_wall = [], [], None
            retained = replace(value, retention=retention)
            for repeat in range(6):
                started = time.perf_counter()
                current = run(retained, family=family, facade=facade,
                              strategy=policy() if policy else None, partitions=partitions)
                elapsed = time.perf_counter() - started
                if abs(current.nav - expected_nav) > 1e-9 or balances(current) != balances(result):
                    raise AssertionError("retention changed financial state")
                if repeat == 0:
                    first_wall = elapsed
                else:
                    timings.append(elapsed)
                    sizes.append(len(json.dumps(current.summary(), allow_nan=False).encode()))
            cost.append({"id":name, "retention":retention, "first_in_process_seconds":first_wall,
                "warm_p50_seconds":statistics.median(timings), "warm_max_seconds":max(timings),
                "summary_json_bytes":max(sizes), "repeats":5,
                "scope":"SMALL_SYNTHETIC_END_TO_END_NOT_COLD_PROCESS_OR_SPEEDUP_CLAIM"})
    reference = Fraction(100) * 2 * Fraction(99, 100) * 3 * Fraction(99, 100) / 6 * Fraction(99, 100)
    module = native_financial_module(carry_round_trip())
    extensions = tuple(Path(module.__file__).parent.glob("*.so"))
    if len(extensions) != 1:
        raise ValueError("exactly one candidate extension required for provenance")
    sources = ("tests/families_q12112/support.py", "tests/families_q12112/funding_calendar.py",
        "tests/families_q12112/receipt_options.py", "tests/families_q12112/triangle_venues.py",
        "tests/packages_q12111/test_public_packages.py", "tools/q121_runtime/family_evidence.py")
    save(output / "manifest.json", {"schema":"quantbt.q12112.family_evidence.v1",
        "status":"PASS_ON_TESTED_PACKETS_NOT_WHOLE_PHASE_CLOSURE", "packets":records, "cost":cost,
        "native_path":str(extensions[0]), "native_sha256":sha(extensions[0]),
        "python_loader_path":module.__file__, "python_loader_sha256":sha(Path(module.__file__)),
        "source_sha256":{name:sha(ROOT/name) for name in sources},
        "independent_reference":{"method":"stdlib Fraction three-leg output-fee arithmetic",
            "exact_terminal_A":str(reference), "first_divergence":None,
            "external_engine_parity":"NOT_RUN_NOT_CLAIMED"},
        "funding_entitlement_history_schema":getattr(module, "FUNDING_ENTITLEMENT_HISTORY_SCHEMA_VERSION", 0),
        "open_mandatory_contract":None if args.historical_funding else "HISTORICAL_RUN_BEFORE_OWNER_LATE_ENTITLEMENT_APPROVAL",
        "observed_integration":"NOT_ADMITTED_NO_NEW_MARKET_DATA", "remote_installed_release":"NOT_RUN"})
    print(json.dumps({"status":"PASS_ON_TESTED_PACKETS", "packets":len(records), "cost_cells":len(cost)}))


if __name__ == "__main__":
    main()
