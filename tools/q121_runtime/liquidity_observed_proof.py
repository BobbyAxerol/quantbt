"""Offline actual-capture taker replay; never downloads or fits a queue model."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.liquidity_execution import LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel, LiquidityExecutionProfile
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument, OrderExecutionProfile, OrderExecutionScheduledCommand

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-09/attempt-001"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth-boundaries", action="store_true")
    parser.add_argument("--revision", type=int, choices=(1, 2, 3, 4), default=1)
    args = parser.parse_args()
    norm = json.loads((LANE / "observed-slice/attempt-002/normalization.json").read_text())
    raw = ROOT / norm["proof"]["path"]
    payload = raw.read_bytes()
    if hashlib.sha256(payload).hexdigest() != norm["proof"]["sha256"]:
        raise ValueError("actual normalized source changed")
    proof = json.loads(payload)
    if proof["classification"] != "ACTUAL_PUBLIC_CAPTURE_NORMALIZED_TAKER_BOOK_ONLY":
        raise ValueError("actual capture provenance required, never a parser fixture")
    start = proof["starting_snapshot"]
    levels = lambda row: tuple(LiquidityExecutionLevel(side=side, price_ticks=p, lots=q)
        for side, name in ((1, "bids"), (-1, "asks")) for p, q in row[name])
    t0 = start["available_mono_offset_ns"]
    events = [LiquidityExecutionEvent(event_id=1, source_id=71, source_sequence=start["last_update_id"],
        economic_at=t0, available_at=t0, received_at=t0, kind="snapshot", symbol=0,
        epoch=1, sequence=start["last_update_id"], levels=levels(start))]
    previous = start["last_update_id"]
    for i, row in enumerate(proof["absolute_updates"], 2):
        at = row["available_mono_offset_ns"]
        events.append(LiquidityExecutionEvent(event_id=i, source_id=71,
            source_sequence=row["source_last_update_id"], economic_at=at, available_at=at, received_at=at,
            kind="absolute", symbol=0, epoch=1, sequence=row["source_last_update_id"],
            previous_sequence=previous, levels=levels(row)))
        previous = row["source_last_update_id"]
    # Allow decisions only after the already-received bootstrap buffer/rules.
    at = proof["retrieval"]["exchange_info_recv_mono_offset_ns"] + 1
    bids, asks = dict(start["bids"]), dict(start["asks"])
    for row in proof["absolute_updates"]:
        if row["available_mono_offset_ns"] > at: break
        for book, name in ((bids, "bids"), (asks, "asks")):
            for p, q in row[name]:
                if q: book[p] = q
                else: book.pop(p, None)
    accessible = sorted(asks.items())[:10]
    best = accessible[0][0]
    price_tick, quantity_lot = proof["units"]["price_tick"], proof["units"]["quantity_lot"]
    age = 2_000_000_000
    results = []
    sizes = (accessible[0][1] + 1, sum(q for _, q in accessible) + 1) if args.depth_boundaries else (100, 1000, 10000)
    capital = 100_000_000 if args.depth_boundaries else 20_000
    for size in sizes:
        remaining = size
        expected = []
        for price, available in accessible:
            used = min(remaining, available)
            if used: expected.append((price, used))
            remaining -= used
            if remaining == 0: break
        command = OrderExecutionCommand(command_id=900, order_id=900, task_id=900,
            revision_id=1, account=0, symbol=0, side=1, action="place", style="market",
            tif="ioc", demand_unit="lots", demand_count=size, reduce_only=False, post_only=False)
        bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=4,
            maximum_reports_per_order=64, maximum_commands_per_callback=1, submit_latency_ns=0,
            cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0),
            instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
                price_quantum=price_tick, quantity_quantum=quantity_lot, minimum_lots=1, maximum_lots=max(100000, size),
                minimum_quote_notional_count=0, lower_price_ticks=1,
                upper_price_ticks=max(asks) + 1000),),
            scheduled_commands=(OrderExecutionScheduledCommand(command=command, event_id=900, source_id=900,
                source_sequence=0, economic_at=at, available_at=at, received_at=at),),
            liquidity_bundle=LiquidityExecutionBundle(profile=LiquidityExecutionProfile(revision=1,
                model_id=1, fidelity="observed_l2", maximum_age_ns=age, maximum_levels=10), events=tuple(events)))
        px = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=100_000_000_000)
        request = FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.000001"), FinancialCurrency(quantity_lot)),
            instruments=(), operations=(), as_of=events[-1].available_at + 1,
            reporting_currency=0, fx=(px(1.0), px(float(Decimal(best)*Decimal(price_tick)))), marks=(),
            opening_balances=((0, 0, (capital * 1_000_000, 0, 0, 0, 0, 0, 0)),),
            retention="audit", admission="model_proposal", order_bundle=bundle)
        endpoint = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1")
        result = endpoint.simulate(financial_request=request)
        output = result.native.order_execution
        actual = [(int(p), int(q)) for code, p, q in zip(output.report_codes.reshape(-1, 2),
            output.report_fill_price_ticks, output.report_fill_delta_lots, strict=True) if int(code[0]) == 3]
        if actual != expected: raise AssertionError((size, actual, expected))
        price_cost = sum(Decimal(p)*Decimal(price_tick)*Decimal(q)*Decimal(quantity_lot) for p, q in expected)
        nav = Decimal(capital) - price_cost + Decimal(size - remaining)*Decimal(quantity_lot)*Decimal(best)*Decimal(price_tick)
        spent = price_cost / Decimal("0.000001")
        if spent != spent.to_integral_value(): raise AssertionError("nonintegral native cash oracle")
        balances = {tuple(map(int, key)): tuple(map(int, values)) for key, values in zip(
            result.native.balance_keys.reshape(-1, 2), result.native.balance_counts.reshape(-1, 7), strict=True)}
        if balances[(0, 0)] != (capital * 1_000_000 - int(spent), 0, 0, 0, 0, 0, 0):
            raise AssertionError("exact quote currency mismatch")
        if balances.get((0, 1), (0,) * 7) != (size - remaining, 0, 0, 0, 0, 0, 0):
            raise AssertionError("exact base currency mismatch")
        if abs(result.nav - float(nav)) > 2e-8: raise AssertionError((result.nav, nav))
        results.append({"requested_lots": size, "actual_fills": actual, "expected_fills": expected,
            "filled_lots": size - remaining, "terminal_unfilled_lots": remaining,
            "quantity_unit": "ETH per declared lot", "expected_nav_usdt": str(nav), "actual_nav_usdt": result.nav,
            "capital_usdt": capital, "depth_cost_usdt": str(price_cost - Decimal(size - remaining)*Decimal(quantity_lot)*Decimal(best)*Decimal(price_tick)),
            "native_quote_spent_count": int(spent), "native_currency_count_oracle": "EXACT",
            "work_counters": dict(zip(output.liquidity.counter_names, output.liquidity.counters, strict=True))})
    result = {"schema": "quantbt.q12109.observed_financial_proof.v1", "status": "PASS",
        "scope": "ACTUAL_PUBLIC_CAPTURE_BOUNDED_TAKER_RECONSTRUCTION_AND_FINANCIAL_INTEGRATION",
        "normalization_sha256": hashlib.sha256((LANE / "observed-slice/attempt-002/normalization.json").read_bytes()).hexdigest(),
        "normalized_proof_sha256": norm["proof"]["sha256"], "units": proof["units"], "clock":
        "LOCAL_MONOTONIC_RECEIPT_REPLAY; economic_at aliases model activation, source exchange time remains in normalization; no exchange-local latency calibration",
        "events": len(events), "scenario_execution_at": at, "sizes": results,
        "empirical_queue_or_impact_calibration": "NOT_CERTIFIED", "venue_account_access_filters": "NOT_CERTIFIED",
        "claims": {"taker_integration": True, "live_queue": False, "live_impact": False, "all_sizes": False},
        "reproducible_public_facts": {"profile": asdict(bundle.liquidity_bundle.profile), "source_events": [asdict(row) for row in events]},
        "cleanup": "Raw download and full normalized scratch eligible only after retained proof and host checks"}
    suffix = "" if args.revision == 1 else f"-v{args.revision}"
    name = "financial-depth-boundaries" if args.depth_boundaries else "financial-proof"
    destination = LANE / f"observed-slice/{name}{suffix}.json"
    with destination.open("x") as stream: json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
    print(json.dumps({key: result[key] for key in ("status", "scope", "events", "sizes")}, sort_keys=True))


if __name__ == "__main__": main()
