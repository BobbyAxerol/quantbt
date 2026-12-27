"""RETEST-03: Native package authority depth retest.

Verifies all 3 native package workloads (NOT legacy basket!):
  - package_atomic_market_v1 (run_atomic_package_market)
  - package_market_v2 (run_bounded_package_market)
  - package_market_v2_scenario_batch (run_bounded_package_market_scenarios)

Key coverage per RETEST_AG94_103_VI.md #3:
  - Final leg short by 1 lot (3-leg package: atomic abort vs best_effort residual vs unwind).
  - Late FX / stale boundary (exact max_staleness_ns accepted vs +1 ns aborted).
  - Fees changing output (zero-fee accepted vs 1% fee rejected at POST_COST_MARGIN).
  - Scenario batch vs standalone single-scenario runs, zero cross-scenario leakage,
    scalar-only boundary enforcement, native_entry_calls == 1.
  - Rollback verification of reserve, cash, positions, and fills.
  - Duplicate same-bar package & triangular/cross-exchange arbitrage fail closed.
  - Prefix invariance and real-output mutation self-check via the same comparator.
"""
from __future__ import annotations

import json
import os
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt.backends.native_package_arbitrage import compile_bounded_linear_arbitrage_package_tape
from quantbt.backends.native_portfolio_package import (
    run_atomic_package_market,
    run_bounded_package_market,
    run_bounded_package_market_scenarios,
)
from quantbt.core.arbitrage import (
    ArbExecutionPolicy,
    ArbitrageLeg,
    CrossExchangeArbSpec,
    HedgePolicy,
    HedgePolicyKind,
    PackageExecutionKind,
    SizingPolicy,
    SizingPolicyKind,
    TriangularArbSpec,
)
from quantbt.core.package_execution_v2 import (
    LegQuantitySourceV1,
    PackageExecutionPolicyV2,
    PackageIntentV2,
    PackageLegIntentV2,
    ResidualRiskPolicyV1,
    execute_package_intent_v2_reference,
)
from quantbt.preparation.native_execution import NativeExecutionPreparationCache


def _record_receipt(entry: dict) -> None:
    out_dir = os.environ.get("AG_RETEST_OUT_DIR")
    if not out_dir:
        return
    path = Path(out_dir) / "workload_receipts.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    existing.append(entry)
    path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")


def _market(symbol_count: int = 3, bars: int = 9, *, initial_capital: float = 20_000.0, fee_rate: float = 0.0005, slippage_rate: float = 0.0) -> dict:
    timestamps = np.arange(bars, dtype=np.int64) * 3_600_000_000_000
    base = np.arange(symbol_count, dtype=np.float64) * 25.0 + 100.0
    closes = base[None, :] + np.arange(bars, dtype=np.float64)[:, None]
    return {
        "timestamps_ns": timestamps,
        "opens": closes,
        "highs": closes * 1.01,
        "lows": closes * 0.99,
        "closes": closes,
        "volumes": np.full_like(closes, 10_000.0),
        "funding": np.zeros_like(closes),
        "funding_mask": np.zeros(bars, dtype=np.bool_),
        "symbols": tuple(f"S{i}" for i in range(symbol_count)),
        "contract_sizes": np.ones(symbol_count, dtype=np.float64),
        "leverages": np.full(symbol_count, 3.0, dtype=np.float64),
        "fee_rates": np.full(symbol_count, fee_rate, dtype=np.float64),
        "initial_capital": float(initial_capital),
        "maintenance_ratio": 0.005,
        "slippage_rate": float(slippage_rate),
        "use_funding": False,
    }


def _arrays(intents: list[PackageIntentV2]) -> dict[str, np.ndarray]:
    command_bars, package_ids, policies, residuals, max_staleness = [], [], [], [], []
    offsets = [0]
    order_ids, symbol_ids, signed_qty, quantity_sources, source_legs, quantity_ratios = [], [], [], [], [], []
    fill_fractions, qty_step, min_qty, min_notional, source_age, venue_codes, venue_seq = [], [], [], [], [], [], []
    for intent in intents:
        command_bars.append(intent.command_bar)
        package_ids.append(intent.package_id)
        policies.append(intent.execution_policy.value)
        residuals.append(intent.residual_policy.value)
        max_staleness.append(intent.max_staleness_ns)
        for leg in intent.legs:
            order_ids.append(leg.order_id)
            symbol_ids.append(leg.symbol_id)
            signed_qty.append(leg.signed_qty)
            quantity_sources.append(leg.quantity_source.value)
            source_legs.append(leg.source_leg)
            quantity_ratios.append(leg.quantity_ratio)
            fill_fractions.append(leg.fill_fraction)
            qty_step.append(leg.qty_step)
            min_qty.append(leg.min_qty)
            min_notional.append(leg.min_notional)
            source_age.append(leg.source_age_ns)
            venue_codes.append(leg.venue_code)
            venue_seq.append(leg.venue_sequence)
        offsets.append(len(order_ids))
    return {
        "command_bars": np.asarray(command_bars, dtype=np.uint64),
        "package_ids": np.asarray(package_ids, dtype=np.uint64),
        "package_leg_offsets": np.asarray(offsets, dtype=np.uint64),
        "execution_policies": np.asarray(policies),
        "residual_policies": np.asarray(residuals),
        "max_staleness_ns": np.asarray(max_staleness, dtype=np.int64),
        "order_ids": np.asarray(order_ids, dtype=np.int64),
        "symbol_ids": np.asarray(symbol_ids, dtype=np.uint32),
        "signed_qty": np.asarray(signed_qty, dtype=np.float64),
        "quantity_sources": np.asarray(quantity_sources),
        "source_legs": np.asarray(source_legs, dtype=np.int64),
        "quantity_ratios": np.asarray(quantity_ratios, dtype=np.float64),
        "fill_fractions": np.asarray(fill_fractions, dtype=np.float64),
        "qty_step": np.asarray(qty_step, dtype=np.float64),
        "min_qty": np.asarray(min_qty, dtype=np.float64),
        "min_notional": np.asarray(min_notional, dtype=np.float64),
        "source_age_ns": np.asarray(source_age, dtype=np.int64),
        "venue_codes": np.asarray(venue_codes, dtype=np.uint16),
        "venue_sequence": np.asarray(venue_seq, dtype=np.uint32),
    }


def _scenario_arrays(scenarios: list[list[PackageIntentV2]]) -> dict[str, np.ndarray]:
    flat = [intent for scenario in scenarios for intent in scenario]
    arr = _arrays(flat)
    offsets = [0]
    for scenario in scenarios:
        offsets.append(offsets[-1] + len(scenario))
    arr["scenario_package_offsets"] = np.asarray(offsets, dtype=np.uint64)
    return arr


def _three_leg_final_short(policy: PackageExecutionPolicyV2, residual: ResidualRiskPolicyV1 = ResidualRiskPolicyV1.RECORD, *, order_base: int = 10) -> PackageIntentV2:
    """3-leg package where the final leg (order_base+2) is requested -2.0 but fills only -1.0 (short by 1 lot!)."""
    return PackageIntentV2(
        package_id=101,
        command_bar=1,
        execution_policy=policy,
        residual_policy=residual,
        max_staleness_ns=0,
        legs=(
            PackageLegIntentV2(order_id=order_base, symbol_id=0, signed_qty=3.0, fill_fraction=1.0, qty_step=0.1, venue_sequence=0),
            PackageLegIntentV2(order_id=order_base + 1, symbol_id=1, signed_qty=-2.0, fill_fraction=1.0, qty_step=0.1, venue_sequence=1),
            PackageLegIntentV2(order_id=order_base + 2, symbol_id=2, signed_qty=-2.0, fill_fraction=0.5, qty_step=0.1, venue_sequence=2),
        ),
    )


def _assert_package_v2_invariants(payload: dict, *, initial_capital: float, atol: float = 1e-10) -> None:
    assert str(payload["native_workload_audit_kind"]) == "package_market_v2"
    np.testing.assert_allclose(
        float(payload["package_v2_package_fee_total"]),
        float(payload["total_fee"]),
        rtol=0.0,
        atol=atol,
        err_msg="package_v2_package_fee_total != total_fee",
    )
    created = float(payload["package_v2_reservation_created_total"])
    consumed = float(payload["package_v2_reservation_consumed_total"])
    released = float(payload["package_v2_reservation_released_total"])
    np.testing.assert_allclose(
        created,
        consumed + released,
        rtol=0.0,
        atol=atol,
        err_msg="reservation_created != consumed + released",
    )
    if int(payload["fill_count"]) == 0:
        assert float(payload["final_equity"]) == pytest.approx(initial_capital, abs=atol), (
            f"final_equity mutated on zero-fill abort: {payload['final_equity']} vs {initial_capital}"
        )


def _assert_scenario_batch_matches(batch_payload: dict, standalone_payloads: list[dict], *, atol: float = 1e-10) -> None:
    assert int(batch_payload["native_entry_calls"]) == 1, f"native_entry_calls={batch_payload['native_entry_calls']}"
    assert int(batch_payload["worker_count"]) == 1
    assert int(batch_payload["market_copy_bytes"]) == 0
    assert int(batch_payload["fingerprint_width"]) == 32
    expected_eq = [float(p["final_equity"]) for p in standalone_payloads]
    expected_fee = [float(p["total_fee"]) for p in standalone_payloads]
    np.testing.assert_allclose(batch_payload["final_equity"], expected_eq, rtol=0.0, atol=atol, err_msg="batch final_equity mismatch")
    np.testing.assert_allclose(batch_payload["total_fee"], expected_fee, rtol=0.0, atol=atol, err_msg="batch total_fee mismatch")


def test_retest03_package_atomic_market_v1_accept_final_leg_reject_and_stale_boundary():
    """package_atomic_market_v1: accept, final-leg min_notional/margin rollback, late FX boundary."""
    market = _market(3, initial_capital=5_000.0, fee_rate=0.001)
    # Accept: 3 legs within capital & max_staleness_ns=100 (venue_sequence strictly sorted 0, 1, 2)
    ok = run_atomic_package_market(
        **market,
        command_bar=1,
        package_id=501,
        order_ids=np.array([10, 11, 12], dtype=np.int64),
        symbol_ids=np.array([0, 1, 2], dtype=np.uint32),
        signed_qty=np.array([2.0, -1.0, -1.0], dtype=np.float64),
        source_age_ns=np.array([100, 50, 100], dtype=np.int64),
        venue_codes=np.array([1, 1, 1], dtype=np.uint16),
        venue_sequence=np.array([0, 1, 2], dtype=np.uint32),
        max_staleness_ns=100,
        report_level="audit",
    )
    assert ok.workload == "package_atomic_market_v1"
    assert int(ok.payload["fill_count"]) == 3
    assert list(ok.payload["fill_order_id"]) == [10, 11, 12]
    # Negative control: non-monotonic venue_sequence rejected fail-closed!
    with pytest.raises(ValueError, match="deterministic sequence"):
        run_atomic_package_market(
            **market, command_bar=1, package_id=500,
            order_ids=np.array([10, 11, 12], dtype=np.int64),
            symbol_ids=np.array([0, 1, 2], dtype=np.uint32),
            signed_qty=np.array([2.0, -1.0, -1.0], dtype=np.float64),
            source_age_ns=np.array([0, 0, 0], dtype=np.int64),
            venue_codes=np.array([1, 1, 1], dtype=np.uint16),
            venue_sequence=np.array([2, 0, 1], dtype=np.uint32),
            max_staleness_ns=100, report_level="audit",
        )
    # Independent fee & MTM oracle: fill @ bar 1 closes [101, 126, 151], mark @ bar 8 closes [108, 133, 158]
    fill_px = np.array([101.0, 126.0, 151.0])
    mark_px = np.array([108.0, 133.0, 158.0])
    qty = np.array([2.0, -1.0, -1.0])
    expected_fee = float(np.sum(np.abs(qty) * fill_px * 0.001))
    expected_mtm = float(np.sum(qty * (mark_px - fill_px)))
    assert float(ok.payload["total_fee"]) == pytest.approx(expected_fee, abs=1e-10)
    assert float(ok.payload["final_equity"]) == pytest.approx(5_000.0 + expected_mtm - expected_fee, abs=1e-10)

    # Reject: final leg fails min_notional -> FULL atomic rollback (0 fills, 0 positions, 0 fee, untouched cash)
    bad_final = run_atomic_package_market(
        **market,
        command_bar=1,
        package_id=502,
        order_ids=np.array([10, 11, 12], dtype=np.int64),
        symbol_ids=np.array([0, 1, 2], dtype=np.uint32),
        signed_qty=np.array([2.0, -1.0, -1.0], dtype=np.float64),
        source_age_ns=np.array([0, 0, 0], dtype=np.int64),
        venue_codes=np.array([1, 1, 1], dtype=np.uint16),
        venue_sequence=np.array([0, 1, 2], dtype=np.uint32),
        min_notional=np.array([0.0, 0.0, 1_000_000.0], dtype=np.float64),
        max_staleness_ns=100,
        report_level="audit",
    ).payload
    assert int(bad_final["fill_count"]) == 0
    np.testing.assert_array_equal(bad_final["final_positions"], [0.0, 0.0, 0.0])
    assert float(bad_final["total_fee"]) == 0.0
    assert float(bad_final["final_equity"]) == pytest.approx(5_000.0, abs=1e-12)

    # Late FX / stale +1 ns boundary: 101 > 100 -> FULL atomic rollback!
    stale = run_atomic_package_market(
        **market,
        command_bar=1,
        package_id=503,
        order_ids=np.array([10, 11, 12], dtype=np.int64),
        symbol_ids=np.array([0, 1, 2], dtype=np.uint32),
        signed_qty=np.array([2.0, -1.0, -1.0], dtype=np.float64),
        source_age_ns=np.array([100, 100, 101], dtype=np.int64),
        venue_codes=np.array([1, 1, 1], dtype=np.uint16),
        venue_sequence=np.array([0, 1, 2], dtype=np.uint32),
        max_staleness_ns=100,
        report_level="audit",
    ).payload
    assert int(stale["fill_count"]) == 0
    np.testing.assert_array_equal(stale["final_positions"], [0.0, 0.0, 0.0])
    assert float(stale["final_equity"]) == pytest.approx(5_000.0, abs=1e-12)

    _record_receipt({
        "registry_id": "package_atomic_market_v1",
        "internal_workload": ok.workload,
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "accept_fills": int(ok.payload["fill_count"]),
        "final_leg_abort_fills": int(bad_final["fill_count"]),
        "stale_1ns_abort_fills": int(stale["fill_count"]),
        "terminal_fingerprint": str(ok.payload["native_execution_terminal_fingerprint"]),
    })


def test_retest03_package_market_v2_short_final_lot_late_fx_and_fees_gate():
    """package_market_v2: final leg short by 1 lot, late FX +1 ns, and fees flipping margin admission."""
    market = _market(3, initial_capital=20_000.0, fee_rate=0.0005)

    # 1) Final leg short by 1 lot:
    # ATOMIC aborts cleanly with zero reserve/cash/position mutation.
    atomic = _three_leg_final_short(PackageExecutionPolicyV2.ATOMIC_BAR_SIMULATION)
    p_atomic = run_bounded_package_market(**market, **_arrays([atomic]), report_level="audit").payload
    _assert_package_v2_invariants(p_atomic, initial_capital=20_000.0)
    assert int(p_atomic["fill_count"]) == 0
    assert int(p_atomic["package_v2_final_state_code"][0]) == 12
    np.testing.assert_allclose(p_atomic["final_positions"], [0.0, 0.0, 0.0])
    assert float(p_atomic["package_v2_reservation_created_total"]) == 0.0
    assert float(p_atomic["package_v2_reservation_consumed_total"]) == 0.0
    assert float(p_atomic["package_v2_reservation_released_total"]) == 0.0

    # BEST_EFFORT records exact residual matching Python oracle.
    be = _three_leg_final_short(PackageExecutionPolicyV2.BEST_EFFORT)
    p_be = run_bounded_package_market(**market, **_arrays([be]), report_level="audit").payload
    ref_be = execute_package_intent_v2_reference(
        be, previous_units=np.zeros(3), close_prices=market["closes"][1],
        contract_sizes=market["contract_sizes"], leverages=market["leverages"],
        fee_rates=market["fee_rates"], slippage_rate=0.0, equity=20_000.0,
    )
    _assert_package_v2_invariants(p_be, initial_capital=20_000.0)
    np.testing.assert_allclose(p_be["final_positions"], [3.0, -2.0, -1.0])
    assert int(p_be["package_v2_residual_package_count"]) == 1
    assert float(p_be["package_v2_package_fee_total"]) == pytest.approx(ref_be.package_fee, abs=1e-10)
    assert float(p_be["package_v2_outstanding_residual_gross_notional_total"]) == pytest.approx(ref_be.outstanding_residual_gross_notional, abs=1e-10)

    # HEDGE_AFTER_PRIMARY + UNWIND_PACKAGE leaves zero orphan exposure.
    unwind = PackageIntentV2(
        package_id=102, command_bar=1,
        execution_policy=PackageExecutionPolicyV2.HEDGE_AFTER_PRIMARY,
        residual_policy=ResidualRiskPolicyV1.UNWIND_PACKAGE,
        legs=(
            PackageLegIntentV2(order_id=10, symbol_id=0, signed_qty=2.0, fill_fraction=0.5, qty_step=0.1, venue_sequence=0),
            PackageLegIntentV2(order_id=11, symbol_id=1, signed_qty=-1.0, quantity_source=LegQuantitySourceV1.PROPORTION_OF_ACTUAL_FILL, source_leg=0, quantity_ratio=-0.5, fill_fraction=1.0, qty_step=0.1, venue_sequence=1),
        ),
    )
    m2 = _market(2, initial_capital=20_000.0, fee_rate=0.0005)
    p_unw = run_bounded_package_market(**m2, **_arrays([unwind]), report_level="audit").payload
    _assert_package_v2_invariants(p_unw, initial_capital=20_000.0)
    np.testing.assert_allclose(p_unw["final_positions"], [0.0, 0.0])
    assert float(p_unw["package_v2_outstanding_residual_gross_notional_total"]) == pytest.approx(0.0, abs=1e-12)

    # 2) Late FX / stale +1 ns boundary
    fresh = replace(atomic, max_staleness_ns=50, legs=tuple(replace(l, fill_fraction=1.0, source_age_ns=50) for l in atomic.legs))
    late = replace(fresh, legs=(fresh.legs[0], fresh.legs[1], replace(fresh.legs[2], source_age_ns=51)))
    p_fresh = run_bounded_package_market(**market, **_arrays([fresh]), report_level="audit").payload
    p_late = run_bounded_package_market(**market, **_arrays([late]), report_level="audit").payload
    assert int(p_fresh["fill_count"]) == 3
    assert int(p_late["fill_count"]) == 0
    assert int(p_late["package_v2_final_state_code"][0]) == 12
    assert float(p_late["final_equity"]) == pytest.approx(20_000.0, abs=1e-12)

    # 3) Fees changing output at tight margin boundary:
    # 2 legs @ bar 1 closes [101, 126], qty [2, -1], leverage 3 -> notional = 202 + 126 = 328, initial margin = 109.3333...
    # With initial_capital = 111.0: fee_rate=0.0 => ACCEPTED; fee_rate=0.01 (fee=3.28, equity_after=107.72 < 109.33) => ABORT POST_COST_MARGIN (code 7)!
    two_leg = PackageIntentV2(
        package_id=103, command_bar=1, execution_policy=PackageExecutionPolicyV2.ATOMIC_BAR_SIMULATION,
        residual_policy=ResidualRiskPolicyV1.RECORD,
        legs=(
            PackageLegIntentV2(order_id=10, symbol_id=0, signed_qty=2.0, fill_fraction=1.0, qty_step=0.1, venue_sequence=0),
            PackageLegIntentV2(order_id=11, symbol_id=1, signed_qty=-1.0, fill_fraction=1.0, qty_step=0.1, venue_sequence=1),
        ),
    )
    m_nofee = _market(2, initial_capital=111.0, fee_rate=0.0)
    m_fee = _market(2, initial_capital=111.0, fee_rate=0.01)
    p_nofee = run_bounded_package_market(**m_nofee, **_arrays([two_leg]), report_level="audit").payload
    p_fee = run_bounded_package_market(**m_fee, **_arrays([two_leg]), report_level="audit").payload
    assert int(p_nofee["fill_count"]) == 2
    assert int(p_fee["fill_count"]) == 0
    assert int(p_fee["package_v2_final_state_code"][0]) == 12
    leg_codes = [int(x) for x in p_fee["package_v2_leg_rejection_code"]]
    assert 7 in leg_codes or 9 in leg_codes, f"expected POST_COST_MARGIN (7) or SIBLING_PREFLIGHT_REJECTED (9), got {leg_codes}"
    assert 7 in leg_codes, f"expected at least one leg rejected for POST_COST_MARGIN (7), got {leg_codes}"
    _assert_package_v2_invariants(p_fee, initial_capital=111.0)

    # Duplicate same-bar package fails closed; multi-currency & multi-venue fail closed
    dup = replace(two_leg, package_id=104, legs=tuple(replace(l, order_id=100 + i) for i, l in enumerate(two_leg.legs)))
    with pytest.raises(ValueError, match="one package per bar"):
        run_bounded_package_market(**m2, **_arrays([two_leg, dup]), report_level="audit")

    tri_spec = TriangularArbSpec(
        arb_id="tri",
        legs=(ArbitrageLeg("A", 1.0, base_currency="BTC", quote_currency="USDT"), ArbitrageLeg("B", -1.0, base_currency="ETH", quote_currency="BTC"), ArbitrageLeg("C", 1.0, base_currency="ETH", quote_currency="USDT")),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=1.0, reference_symbol="A"),
        execution_policy=ArbExecutionPolicy(PackageExecutionKind.SEQUENTIAL),
    )
    with pytest.raises(NotImplementedError, match="currency conservation"):
        compile_bounded_linear_arbitrage_package_tape(type("Plan", (), {"spec": tri_spec, "orders": (), "target_units": pd.DataFrame()})(), symbol_to_id={"A": 0, "B": 1, "C": 2})

    xex_spec = CrossExchangeArbSpec(
        arb_id="xex",
        legs=(ArbitrageLeg("A", 1.0, venue="V1"), ArbitrageLeg("B", -1.0, venue="V2")),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=1.0, reference_symbol="A"),
        execution_policy=ArbExecutionPolicy(PackageExecutionKind.SEQUENTIAL),
    )
    with pytest.raises(NotImplementedError, match="multi-venue prefunding"):
        compile_bounded_linear_arbitrage_package_tape(type("Plan", (), {"spec": xex_spec, "orders": (), "target_units": pd.DataFrame()})(), symbol_to_id={"A": 0, "B": 1})

    _record_receipt({
        "registry_id": "package_market_v2",
        "native_workload_audit_kind": str(p_be["native_workload_audit_kind"]),
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "atomic_short_final_fills": int(p_atomic["fill_count"]),
        "best_effort_residual_count": int(p_be["package_v2_residual_package_count"]),
        "fee_gate_nofee_fills": int(p_nofee["fill_count"]),
        "fee_gate_1pct_reject_code": int(p_fee["package_v2_leg_rejection_code"][0]),
        "terminal_fingerprint": str(p_be["native_execution_terminal_fingerprint"]),
    })


def test_retest03_scenario_batch_vs_standalone_isolation_and_prefix():
    """package_market_v2_scenario_batch: 3 isolated scenarios, 1 native boundary, no cross-leakage."""
    market = _market(3, initial_capital=20_000.0, fee_rate=0.0005)
    s0 = PackageIntentV2(
        package_id=200, command_bar=1, execution_policy=PackageExecutionPolicyV2.SEQUENTIAL,
        residual_policy=ResidualRiskPolicyV1.RECORD,
        legs=(
            PackageLegIntentV2(order_id=10, symbol_id=0, signed_qty=2.0, fill_fraction=1.0, qty_step=0.1, venue_sequence=0),
            PackageLegIntentV2(order_id=11, symbol_id=1, signed_qty=-1.0, fill_fraction=1.0, qty_step=0.1, venue_sequence=1),
        ),
    )
    s1 = _three_leg_final_short(PackageExecutionPolicyV2.ATOMIC_BAR_SIMULATION, order_base=20)
    s2 = PackageIntentV2(
        package_id=202, command_bar=3, execution_policy=PackageExecutionPolicyV2.HEDGE_AFTER_PRIMARY,
        residual_policy=ResidualRiskPolicyV1.RECORD,
        legs=(
            PackageLegIntentV2(order_id=30, symbol_id=0, signed_qty=4.0, fill_fraction=0.5, qty_step=0.1, venue_sequence=0),
            PackageLegIntentV2(order_id=31, symbol_id=2, signed_qty=-2.0, quantity_source=LegQuantitySourceV1.PROPORTION_OF_ACTUAL_FILL, source_leg=0, quantity_ratio=-0.5, fill_fraction=1.0, qty_step=0.1, venue_sequence=1),
        ),
    )
    cache = NativeExecutionPreparationCache()
    batch_exec = run_bounded_package_market_scenarios(**market, **_scenario_arrays([[s0], [s1], [s2]]), cache=cache)
    payload = batch_exec.payload
    standalone = [
        run_bounded_package_market(**market, **_arrays([sc]), report_level="score").payload
        for sc in (s0, s1, s2)
    ]
    _assert_scenario_batch_matches(payload, standalone)
    np.testing.assert_array_equal(payload["scenario_id"], [0, 1, 2])
    assert payload["terminal_fingerprint_bytes"].size == 96
    assert not any(k.startswith("package_v2_leg_") for k in payload)

    # Cross-scenario isolation: change ONLY s0 size -> s1 & s2 must stay bit-identical!
    s0_big = replace(s0, legs=(replace(s0.legs[0], signed_qty=8.0, order_id=10), replace(s0.legs[1], order_id=11)))
    payload_big = run_bounded_package_market_scenarios(**market, **_scenario_arrays([[s0_big], [s1], [s2]]), cache=cache).payload
    assert float(payload_big["final_equity"][0]) != float(payload["final_equity"][0])
    assert float(payload_big["final_equity"][1]) == float(payload["final_equity"][1])
    assert float(payload_big["final_equity"][2]) == float(payload["final_equity"][2])
    assert float(payload_big["total_fee"][1]) == float(payload["total_fee"][1])
    assert float(payload_big["total_fee"][2]) == float(payload["total_fee"][2])

    # Prefix invariance on standalone audit: mutating future bars >= 5 preserves bars 0..4 equity & fills
    mut_market = deepcopy(market)
    mut_market["closes"][5:] *= 1.5
    mut_market["opens"][5:] *= 1.5
    mut_market["highs"][5:] *= 1.5
    mut_market["lows"][5:] *= 1.5
    a_orig = run_bounded_package_market(**market, **_arrays([s0]), report_level="audit").payload
    a_mut = run_bounded_package_market(**mut_market, **_arrays([s0]), report_level="audit").payload
    np.testing.assert_allclose(np.asarray(a_orig["equity"])[:5], np.asarray(a_mut["equity"])[:5], rtol=0.0, atol=0.0)
    assert int(a_orig["fill_count"]) == int(a_mut["fill_count"])

    # Scalar-only guard on cache.new_runner(batch)
    pm = cache.prepare_market(
        timestamps_ns=market["timestamps_ns"], opens=market["opens"], highs=market["highs"],
        lows=market["lows"], closes=market["closes"], volumes=market["volumes"],
        funding=market["funding"], funding_mask=market["funding_mask"], symbols=market["symbols"],
    )
    tpl = cache.prepare_template(
        pm, contract_sizes=market["contract_sizes"], leverages=market["leverages"],
        fee_rates=market["fee_rates"], initial_capital=market["initial_capital"],
        maintenance_ratio=market["maintenance_ratio"], slippage_rate=market["slippage_rate"],
        use_funding=False, event_contract_code=2,
    )
    batch_req = cache.package_market_v2_scenario_batch(tpl, **_scenario_arrays([[s0], [s1], [s2]]))
    with pytest.raises(TypeError, match="scalar-only"):
        cache.new_runner(batch_req)

    _record_receipt({
        "registry_id": "package_market_v2_scenario_batch",
        "internal_workload": batch_exec.workload,
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "native_entry_calls": int(payload["native_entry_calls"]),
        "worker_count": int(payload["worker_count"]),
        "market_copy_bytes": int(payload["market_copy_bytes"]),
        "scenarios": 3,
    })


def test_retest03_real_output_mutation_caught_by_same_comparator():
    """Mutate ONE field on copies of REAL package_v2 and scenario_batch payloads; exact comparator fails."""
    market = _market(3, initial_capital=20_000.0, fee_rate=0.0005)
    intent = _three_leg_final_short(PackageExecutionPolicyV2.BEST_EFFORT)
    real_v2 = run_bounded_package_market(**market, **_arrays([intent]), report_level="audit").payload
    _assert_package_v2_invariants(real_v2, initial_capital=20_000.0)

    bad_fee = deepcopy(dict(real_v2))
    bad_fee["package_v2_package_fee_total"] = float(bad_fee["package_v2_package_fee_total"]) + 0.05
    with pytest.raises(AssertionError, match="package_v2_package_fee_total"):
        _assert_package_v2_invariants(bad_fee, initial_capital=20_000.0)

    bad_res = deepcopy(dict(real_v2))
    bad_res["package_v2_reservation_released_total"] = float(bad_res["package_v2_reservation_released_total"]) + 1.0
    with pytest.raises(AssertionError, match="reservation_created"):
        _assert_package_v2_invariants(bad_res, initial_capital=20_000.0)

    real_batch = run_bounded_package_market_scenarios(**market, **_scenario_arrays([[intent]])).payload
    _assert_scenario_batch_matches(real_batch, [real_v2])
    bad_batch = deepcopy(dict(real_batch))
    bad_batch["final_equity"] = np.asarray(bad_batch["final_equity"], dtype=np.float64) + 1.0
    with pytest.raises(AssertionError, match="final_equity"):
        _assert_scenario_batch_matches(bad_batch, [real_v2])
