"""Retain bounded public order facts and interpret existing cost measurements."""
from __future__ import annotations

from dataclasses import asdict, replace
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-08/attempt-001"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def cost_comparisons(rows):
    grouped = {}
    for row in rows:
        key = (row["profile"], row["input_mode"])
        if row["backend"] in grouped.setdefault(key, {}):
            raise ValueError("duplicate cost cell")
        grouped[key][row["backend"]] = row
    comparisons = []
    for (profile, mode), pair in sorted(grouped.items()):
        if set(pair) != {"python", "rust"}:
            raise ValueError("missing matched cost backend")
        a, b = pair["python"], pair["rust"]
        fields = ("bars", "warmups", "repetitions", "actual_fill_count",
            "materialized_fill_rows", "observed_callbacks_per_run")
        mismatches = [field for field in fields if a[field] != b[field]]
        matched = not mismatches
        comparisons.append({"profile": profile, "input_mode": mode,
            "status": "MATCHED_CURRENT_FIXTURE" if matched else "NOT_COMPARABLE_OUTPUT_MISMATCH",
            "mismatched_fields": mismatches,
            "python_p50_ms": a["p50_ms"], "python_p95_ms": a["p95_ms"],
            "rust_p50_ms": b["p50_ms"], "rust_p95_ms": b["p95_ms"],
            "rust_over_python_p50": b["p50_ms"] / a["p50_ms"] if matched else None,
            "rust_over_python_p95": b["p95_ms"] / a["p95_ms"] if matched else None})
    return comparisons


def output(result):
    native = result.native.order_execution
    arrays = {}
    for name, dtype, width, columns in native.array_schema:
        value = getattr(native, name)
        arrays[name] = {"dtype": dtype, "width": width, "columns": columns,
            "available": value is not None, "values": None if value is None else value.tolist()}
        assert value is None or not value.flags.writeable
    return {"nav": result.nav, "summary": result.summary(), "arrays": arrays,
        "enum_schema": native.enum_schema,
        "report_reasons": native.report_reasons,
        "definition_aliases": native.definition_aliases,
        "balance_keys": result.native.balance_keys.tolist(),
        "balance_counts": result.native.balance_counts.tolist(),
        "position_lots": result.native.position_lots.tolist()}


def main():
    sys.path.insert(0, str(ROOT / "tests/orders_q12108"))
    import _quantbt_native as native
    from test_public_financial_orders import ActualFeedbackHedge, S, endpoint, fixture_request
    from test_public_effective_rules import fee_request, definition_request

    strategy = ActualFeedbackHedge()
    result = endpoint().simulate(financial_request=fixture_request(), strategy=strategy)
    actual = result.native.order_execution
    fills = [(int(t[0]), int(i[1]), int(side)*int(q))
        for i, t, code, side, q in zip(actual.report_ids.reshape(-1, 6),
            actual.report_times.reshape(-1, 3), actual.report_codes.reshape(-1, 2),
            actual.report_sides, actual.report_fill_delta_lots, strict=True) if code[0] == 3]
    expected = [(10*S, 10, 300), (16*S, 20, -200), (22*S, 20, -50), (28*S, 30, -50)]
    assert fills == expected and (11*S, 0, 0) in strategy.decisions
    integral, residual, previous = 0, 0, 10*S
    for at, _order, delta in fills:
        integral += abs(residual)*(at-previous)
        residual += delta
        previous = at
    assert residual == 0 and Fraction(integral, 100*S) == 27
    primary = actual.order_quantities.reshape(-1, 8)[
        next(i for i, ids in enumerate(actual.order_ids.reshape(-1, 6)) if ids[0] == 10)]
    assert tuple(primary[:5]) == (1000, 1000, 300, 700, 700)
    trace = {"schema": "quantbt.q12108.actual_feedback.v1", "status": "PASS",
        "scope": "Guide39.2 public received-fact callback, native currency quantum0.01",
        "expected_fills_ns_order_signed_lots": expected, "actual_fills_ns_order_signed_lots": fills,
        "residual_base_seconds": 27, "primary_completion_fraction": "3/10",
        "decisions_ns_known_base_count_known_hedge_lots": strategy.decisions,
        "staged_actions": [{"at_ns": at, "command": asdict(command)} for at, command in strategy.actions],
        "actual": output(result)}
    save(LANE / "actual_feedback_golden_traces/partial-hedge.json", trace)
    save(LANE / "leg_fill_feedback_traces/partial-hedge-reference.json", {
        "schema": "quantbt.q12108.trace_reference.v1",
        "path": "actual_feedback_golden_traces/partial-hedge.json",
        "sha256": hashlib.sha256((LANE / "actual_feedback_golden_traces/partial-hedge.json").read_bytes()).hexdigest(),
        "scope": "Same canonical trace; no duplicate account or independent experiment"})

    fee = endpoint("orders").simulate(financial_request=fee_request())
    assert fee.native.order_execution.report_fee_counts.tolist() == [300, -20, 10]
    assert abs(fee.nav - 19997.10) <= 1e-8
    save(LANE / "fee_liquidity_role_tests.json", {"schema": "quantbt.q12108.fee_witness.v1",
        "status": "PASS", "expected_native_fee_counts": [300, -20, 10],
        "expected_committed_quote_count": 55000, "expected_nav": 19997.10,
        "actual": output(fee), "limits": "Modeled committed-volume tier, not venue calibration"})
    definition = endpoint("orders").simulate(financial_request=definition_request())
    assert definition.nav == 20100 and definition.native.order_execution.original_fill_count == 1
    save(LANE / "actual_feedback_golden_traces/definition-cancel.json", {
        "schema": "quantbt.q12108.definition_witness.v1", "status": "PASS",
        "expected_nav": 20100, "expected_fills": 1, "actual": output(definition)})

    request = fee_request()
    row = request.order_bundle.scheduled_commands[0]
    request = replace(request, order_bundle=replace(request.order_bundle,
        scheduled_commands=(replace(row, command=replace(row.command, tif="fok")),),
        opportunities=(replace(request.order_bundle.opportunities[0], economic_at=0,
            available_at=0, received_at=0, lots=999),)))
    fok = endpoint("orders").simulate(financial_request=request)
    assert fok.native.order_execution.original_fill_count == 0 and fok.nav == 20000
    assert not len(fok.native.reservation_resources)
    save(LANE / "order_atomicity_scope_tests.json", {"schema": "quantbt.q12108.atomicity_witness.v1",
        "status": "PASS", "order_requested_lots": 1000, "eligible_lots": 999,
        "expected_fills": 0, "expected_nav": 20000, "actual": output(fok),
        "scope": "One FOK order with no financial/resource/fee commit; not atomic package execution"})

    costs = json.loads((LANE / "order-public-cost-values.json").read_text())
    extension = Path(native.__file__)
    if extension.suffix != ".so":
        extension = next(extension.parent.glob("*.so"))
    extension_sha = hashlib.sha256(extension.read_bytes()).hexdigest()
    assert extension_sha == costs["extension_sha256"]
    save(LANE / "order-public-cost-analysis.json", {"schema": "quantbt.q12108.cost_analysis.v1",
        "measurement_sha256": hashlib.sha256((LANE / "order-public-cost-values.json").read_bytes()).hexdigest(),
        "comparisons": cost_comparisons(costs["measurements"]),
        "financial_parity": costs["financial_parity"],
        "historical_speedup_or_wfo_claim": False,
        "inherited_performance_gate": "Q12103_NOT_MET_DEFERRED_BY_OWNER_TO_Q12113"})
    print(json.dumps({"status": "PASS", "actual_native_traces": 4,
        "extension_sha256": extension_sha, "optimizer_runs": 0}))


if __name__ == "__main__":
    main()
