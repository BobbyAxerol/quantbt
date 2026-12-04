"""Reuse retained Q12109 public book facts; no reacquisition or queue calibration."""
from __future__ import annotations

import argparse
from dataclasses import replace
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.liquidity_execution import LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel, LiquidityExecutionProfile
from quantbt.core.order_algorithms import AlgorithmBbo, AlgorithmSlicing, BboReference, ExecutionAlgorithmBundle, ExecutionAlgorithmTask
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument, OrderExecutionProfile

try:
    from .algorithm_measure import execute
except ImportError:
    from algorithm_measure import execute

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / ".maturin/q121-09/attempt-001/observed-slice/financial-proof-v2.json"
EXPECTED_SHA = "8f09576782e5110980a3dbc80ed991992e0338a1202919482b43d91a744fc487"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="observed-policy-proof-v1")
    args = parser.parse_args()
    if not args.name.replace("-", "").isalnum():
        raise ValueError("bounded evidence name required")
    payload = SOURCE.read_bytes()
    if hashlib.sha256(payload).hexdigest() != EXPECTED_SHA:
        raise ValueError("retained actual public source facts changed")
    prior = json.loads(payload)
    if prior["scope"] != "ACTUAL_PUBLIC_CAPTURE_BOUNDED_TAKER_RECONSTRUCTION_AND_FINANCIAL_INTEGRATION":
        raise ValueError("not the registered actual-capture receipt")
    facts = prior["reproducible_public_facts"]
    events = tuple(LiquidityExecutionEvent(**{**row, "levels": tuple(LiquidityExecutionLevel(**item) for item in row["levels"])})
        for row in facts["source_events"])
    old = next(row for row in prior["sizes"] if row["requested_lots"] == 100)
    at = prior["scenario_execution_at"]
    best = old["actual_fills"][0][0]
    price_tick, lot = prior["units"]["price_tick"], prior["units"]["quantity_lot"]
    reference = BboReference(same_side=False, level=1, offset_ticks=0, maximum_age_ns=2_000_000_000, resolve="refresh")
    template = OrderExecutionCommand(command_id=900, action="place", order_id=900, task_id=900, revision_id=1,
        account=0, symbol=0, side=1, style="limit", price_ticks=best, tif="ioc", demand_unit="lots", demand_count=100,
        reduce_only=False, post_only=False)
    task = ExecutionAlgorithmTask(policy_id=1, profile_revision=1, locus="client", starts_at=at, submit_at=at,
        deadline_at=at+1_000_000_000, maximum_actions=32, command_id_base=1000, template=template,
        policy=AlgorithmBbo(reference=reference))
    px = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=100_000_000_000)
    value = FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.000001"), FinancialCurrency(lot)),
        operations=(), as_of=max(events[-1].available_at+1, task.deadline_at+1), reporting_currency=0,
        fx=(px(1.0), px(float(Decimal(best)*Decimal(price_tick)))), marks=(),
        opening_balances=((0,0,(20_000_000_000,0,0,0,0,0,0)),), retention="audit", admission="model_proposal",
        order_bundle=OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=32,
            maximum_reports_per_order=64, maximum_commands_per_callback=8, submit_latency_ns=0,
            cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0),
            instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
                price_quantum=price_tick, quantity_quantum=lot, minimum_lots=1, maximum_lots=100000,
                minimum_quote_notional_count=0),),
            liquidity_bundle=LiquidityExecutionBundle(profile=LiquidityExecutionProfile(**facts["profile"]), events=events),
            algorithm_bundle=ExecutionAlgorithmBundle(tasks=(task,))))
    rows = []
    for name, policy in (("bbo", task.policy), ("visible_slicing", AlgorithmSlicing(reference=reference,
            child_count=50, minimum_child_count=1, cadence_ns=1, twap=False))):
        spec = replace(task, policy=policy)
        result = execute(replace(value, order_bundle=replace(value.order_bundle,
            algorithm_bundle=ExecutionAlgorithmBundle(tasks=(spec,)))))
        output = result.native.order_execution
        fills = [(int(p), int(q)) for code,p,q in zip(output.report_codes.reshape(-1,2),
            output.report_fill_price_ticks, output.report_fill_delta_lots, strict=True) if int(code[0]) == 3]
        assert sum(q for _,q in fills) == 100 and all(p == best for p,_ in fills), (name, fills)
        balances = {tuple(map(int,k)): tuple(map(int,v)) for k,v in zip(result.native.balance_keys.reshape(-1,2),
            result.native.balance_counts.reshape(-1,7), strict=True)}
        assert balances[(0,0)] == (20_000_000_000-old["native_quote_spent_count"],0,0,0,0,0,0)
        assert balances[(0,1)] == (100,0,0,0,0,0,0)
        assert abs(result.nav-old["actual_nav_usdt"]) <= 2e-8
        assert output.liquidity.counters[3] == 100
        rows.append({"policy":name, "fills":fills, "nav":result.nav,
            "native_quote_spent_count":old["native_quote_spent_count"], "summary":result.summary()["algorithms"]})
    output = {"schema":"quantbt.q12110.observed_policy_proof.v1", "status":"PASS",
        "source_receipt":str(SOURCE.relative_to(ROOT)), "source_receipt_sha256":EXPECTED_SHA,
        "source_events":len(events), "source_scope":prior["clock"], "units":prior["units"], "scenarios":rows,
        "classification":"ONE_PRIOR_ACTUAL_PUBLIC_SLICE_TWO_MODELED_POLICY_SCENARIOS",
        "observed_integration_scope":"BOUNDED_BBO_AND_VISIBLE_CHILD_EXECUTION_FROM_RETAINED_EXACT_SOURCE_FACTS",
        "raw_parser_rerun":False, "network":False, "queue_impact_latency_or_venue_calibration":"NOT_CERTIFIED"}
    destination = ROOT / ".maturin/q121-10/attempt-001" / f"{args.name}.json"
    with destination.open("x") as stream:
        json.dump(output, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status":"PASS", "events":len(events), "scenarios":len(rows)}, sort_keys=True))


if __name__ == "__main__":
    main()
