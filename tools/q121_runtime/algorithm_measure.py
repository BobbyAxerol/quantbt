"""Bounded public policy costs; no download, optimizer, alpha or performance claim."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
import math
from pathlib import Path
import statistics
import time

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.liquidity_execution import LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel, LiquidityExecutionProfile
from quantbt.core.order_algorithms import (AlgorithmBbo, AlgorithmBracket, AlgorithmChase, AlgorithmSlicing,
    AlgorithmTrailing, BboReference, ExecutionAlgorithmBundle, ExecutionAlgorithmObservation, ExecutionAlgorithmTask,
    ProfitTarget, TrailingDistance)
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument, OrderExecutionProfile

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-10/attempt-001"


def request(kind, retention):
    reference = BboReference(same_side=False, level=1, offset_ticks=0, maximum_age_ns=1000, resolve="refresh")
    policies = {
        "bbo": AlgorithmBbo(reference=reference),
        "chase": AlgorithmChase(reference=replace(reference, same_side=True), cadence_ns=5, max_attempts=8, max_distance_ticks=5),
        "iceberg": AlgorithmSlicing(child_count=2, minimum_child_count=1, cadence_ns=5, twap=False),
        "twap": AlgorithmSlicing(child_count=2, minimum_child_count=1, cadence_ns=5, twap=True),
        "bracket": AlgorithmBracket(activation="incremental", oco="fill", source="last", stop_ticks=95,
            take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=2),)),
        "trailing": AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5)),
    }
    template = OrderExecutionCommand(command_id=100, action="place", order_id=100, task_id=77, revision_id=1,
        account=0, symbol=0, side=1, style="market", tif="gtc", demand_unit="lots", demand_count=5,
        reduce_only=False, post_only=kind == "chase")
    task = ExecutionAlgorithmTask(policy_id=1, profile_revision=1, locus="client", starts_at=2, submit_at=2,
        deadline_at=90, maximum_actions=32, command_id_base=1000, template=template, policy=policies[kind])
    events = tuple(LiquidityExecutionEvent(event_id=i, source_id=71, source_sequence=i,
        economic_at=at, available_at=at, received_at=at, symbol=0, epoch=1, sequence=i,
        kind="snapshot", levels=(LiquidityExecutionLevel(side=1, price_ticks=bid, lots=100),
            LiquidityExecutionLevel(side=-1, price_ticks=ask, lots=100)))
        for i, at, bid, ask in ((1,1,99,100), (2,10,110,111), (3,20,104,105)))
    observations = tuple(ExecutionAlgorithmObservation(event_id=100+i, source_id=72, source_sequence=i,
        economic_at=at, available_at=at, received_at=at, symbol=0, source="last", price_ticks=price)
        for i, at, price in ((1,10,110), (2,20,104)))
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=32,
        maximum_reports_per_order=64, maximum_commands_per_callback=8, submit_latency_ns=0,
        cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
            price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=1000,
            minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000),),
        liquidity_bundle=LiquidityExecutionBundle(profile=LiquidityExecutionProfile(revision=1, model_id=1,
            fidelity="synthetic", maximum_levels=10, maximum_age_ns=1000), events=events),
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(task,), observations=observations))
    px = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=1000)
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        operations=(), as_of=100, reporting_currency=0, fx=(px(1.0), px(100.0)), marks=(),
        opening_balances=((0,0,(20000,0,0,0,0,0,0)),), retention=retention,
        admission="model_proposal", order_bundle=bundle)


def execute(value):
    endpoint = QuantBTEndpoint.event_driven(input_mode="orders", backend="rust", accounting_backend="native_currency_v1",
        profile={"score":"optimize", "compact":"research", "audit":"audit"}[value.retention])
    return endpoint.simulate(financial_request=value)


def fingerprint(result):
    order = result.native.order_execution
    return {"nav": result.nav, "balances": result.native.balance_counts.tolist(),
        "orders": order.order_quantities.tolist(), "task_values": order.algorithms.task_values.tolist(),
        "command_count": order.command_count, "fill_count": order.original_fill_count,
        "rejected_count": order.rejected_count}


def buffers(output):
    tables = []
    for name, dtype, width, columns in output.array_schema:
        value = getattr(output, name)
        tables.append({"name": name, "dtype": dtype, "width": width, "columns": columns,
            "values": None if value is None else value.tolist()})
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="policy-cost-v1")
    args = parser.parse_args()
    if not args.name.replace("-", "").isalnum():
        raise ValueError("bounded evidence name required")
    rows, identities, traces = [], {}, []
    for kind in ("bbo", "chase", "iceberg", "twap", "bracket", "trailing"):
        for retention in ("score", "compact", "audit"):
            fixed = request(kind, retention)
            for preparation in ("fresh_request", "reused_immutable_request"):
                samples = []
                for repeat in range(10):
                    started = time.perf_counter_ns()
                    value = request(kind, retention) if preparation == "fresh_request" else fixed
                    result = execute(value)
                    elapsed = (time.perf_counter_ns()-started)/1e6
                    actual = fingerprint(result)
                    if kind != "chase":
                        assert actual["fill_count"] > 0, (kind, "required execution branch absent", actual)
                    else:
                        assert actual["command_count"] >= 2 and actual["fill_count"] == 0
                    if kind in identities:
                        assert identities[kind] == actual, (kind, retention, preparation)
                    else:
                        identities[kind] = actual
                    if repeat:
                        samples.append(elapsed)
                summary_started = time.perf_counter_ns()
                summary = result.summary()["algorithms"]
                summary_ms = (time.perf_counter_ns()-summary_started)/1e6
                rows.append({"policy": kind, "retention": retention, "preparation": preparation,
                    "p50_ms": statistics.median(samples), "p95_ms": sorted(samples)[math.ceil(.95*len(samples))-1],
                    "repeats": len(samples), "warmups": 1, "actual_work": actual,
                    "python_user_callbacks": result.metadata["callback_invocations"], "native_batch_calls_per_run": 1,
                    "cold_summary_ms_one_observation": summary_ms, "native_summary": summary})
                if retention == "audit" and preparation == "reused_immutable_request":
                    native = result.native.order_execution
                    traces.append({"policy": kind, "summary": summary, "financial": actual,
                        "orders": buffers(native), "algorithms": buffers(native.algorithms),
                        "report_reasons": native.report_reasons, "actor_trace_kinds": native.algorithms.trace_kinds,
                        "actor_trace_descriptions": native.algorithms.trace_descriptions})
    output = {"schema": "quantbt.q12110.policy_cost.v1", "status": "PASS",
        "scope": "36_TINY_MATCHED_PUBLIC_CELLS_DESCRIPTIVE_ONLY_NOT_HISTORICAL_SPEEDUP_OR_VENUE_CALIBRATION",
        "cells": rows, "retention_fresh_reused_parity": "PASS", "network": False,
        "universal_no_regression_or_speedup": False}
    with (LANE / f"{args.name}.json").open("x") as stream:
        json.dump(output, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    with (LANE / f"{args.name}-traces.json").open("x") as stream:
        json.dump({"schema": "quantbt.q12110.policy_views.v1", "status": "PASS", "policies": traces,
            "reading_limit": "TINY_GENERIC_POLICY_PILOTS_NOT_REAL_ALPHA_ECONOMICS_OR_VENUE_EXECUTIONS"},
            stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": output["status"], "cells": len(rows), "p50_ms_range":
        [min(row["p50_ms"] for row in rows), max(row["p50_ms"] for row in rows)]}, sort_keys=True))


if __name__ == "__main__":
    main()
