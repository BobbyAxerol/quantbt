"""AG110 independent audit: Margin quantum boundary, post-funding tipping,
product interactions (option expiry, missing leg, stale FX, fee tier, rollback),
and direct/prepared/batch same-profile parity.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261110.

Hypotheses (NEW beyond 314 prior cases):
- H1 (Exact equity == MM + 1e-4 / MM / MM - 1e-4 with flat S01 + MMR=0 vs MMR=0.05 + post-funding tip):
  Pin exact break-even low0* = (412 - eq1) / 3.8 on S00=4@100, S01=2@120 (flat) with MMR=0.05;
  verify post-funding debit tips an otherwise safe position strictly below MM -> liquidates!
- H2 (Product interactions: missing candle, stale FX +1ns, fee tier flipping POST_COST_MARGIN code 7,
  and final-leg atomic rollback + European option unpublished fixing nav=None).
- H3 (Direct vs prepared vs batch same-profile parity + attribution reconciliation + real-output mutation).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt.backends.native_portfolio_package import (
    run_bounded_package_market,
    run_bounded_package_market_scenarios,
    run_shared_portfolio_target_market,
)
from quantbt.backends.native_wfo import NativeTargetWfoRuntimeV2
from quantbt.backends.native_strategy_ir import NativeIRFold
from quantbt.core.package_execution_v2 import (
    PackageExecutionPolicyV2,
    PackageIntentV2,
    PackageLegIntentV2,
    ResidualRiskPolicyV1,
)
from quantbt.preparation.native_execution import NativeExecutionPreparationCache
from tests.q12116.test_ag_retest_07_options_nautilus_exact import _literal_option_plan, _run_literal_option

SEED = 20261110


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _mm_fixture(*, mmr: float = 0.05, fee: float = 0.002, low0: float = 82.442, funding_rate_b2: float = 0.0):
    bars = 6
    idx = pd.date_range("2026-01-01", periods=bars, freq="1h", tz="UTC")
    base = np.array([100.0, 100.0, 104.0, 101.0, 102.0, 103.0])
    closes = np.column_stack([base, np.full(bars, 120.0)])
    opens = closes.copy()
    highs = closes + 2.0
    highs[:, 1] = 120.0
    lows = closes - 2.0
    lows[:, 1] = 120.0
    lows[2, 0] = low0
    funding = np.zeros_like(closes)
    funding_mask = np.zeros(bars, dtype=np.bool_)
    if funding_rate_b2 != 0.0:
        funding[2, 0] = funding_rate_b2
        funding_mask[2] = True
    common = dict(
        timestamps_ns=np.ascontiguousarray(idx.as_unit("ns").asi8, dtype=np.int64),
        opens=opens, highs=highs, lows=lows, closes=closes,
        volumes=np.full_like(closes, 1000.0), funding=funding, funding_mask=funding_mask,
        symbols=("S00", "S01"), contract_sizes=np.array([1.0, 1.0]),
        leverages=np.array([10.0, 10.0]), fee_rates=np.array([fee, fee]),
        initial_capital=100.0, maintenance_ratio=mmr, slippage_rate=0.0,
        use_funding=(funding_rate_b2 != 0.0),
    )
    targets = np.zeros((bars, 2), dtype=np.float64)
    targets[1] = [4.0, 2.0]
    targets[2] = [4.0, 2.0]
    return common, targets


def _assert_equity_identity(payload: dict, *, initial_capital: float, atol: float = 1e-10) -> None:
    realized = np.asarray(payload["portfolio_symbol_realized_pnl"], dtype=np.float64)
    unrealized = np.asarray(payload["portfolio_symbol_unrealized_pnl"], dtype=np.float64)
    mark = np.asarray(payload["portfolio_symbol_mark_to_market_pnl"], dtype=np.float64)
    np.testing.assert_allclose(realized + unrealized, mark, atol=atol, err_msg="realized+unrealized!=mark")
    recon = (
        initial_capital + float(mark.sum())
        - float(np.asarray(payload["portfolio_symbol_fee"]).sum())
        - float(np.asarray(payload["portfolio_symbol_slippage"]).sum())
        - float(np.asarray(payload["portfolio_symbol_funding"]).sum())
        - float(np.asarray(payload["portfolio_symbol_liquidation_loss"]).sum())
    )
    np.testing.assert_allclose(recon, float(payload["final_equity"]), atol=atol, err_msg="final_equity identity mismatch")


def test_ag110_h1_mm_quantum_boundary_mmr0_and_post_funding_tip():
    """H1: Exact break-even low0* = (412 - 98.72)/3.8 = 82.44210526...; test ±0.001 + funding tip + MMR=0."""
    star = (412.0 - 98.72) / 3.8  # 82.44210526315789
    c_above, t = _mm_fixture(mmr=0.05, low0=star + 0.001)
    c_eq, _ = _mm_fixture(mmr=0.05, low0=star)
    c_below, _ = _mm_fixture(mmr=0.05, low0=star - 0.001)
    p_above = run_shared_portfolio_target_market(**c_above, targets=t, report_level="audit").payload
    p_eq = run_shared_portfolio_target_market(**c_eq, targets=t, report_level="audit").payload
    p_below = run_shared_portfolio_target_market(**c_below, targets=t, report_level="audit").payload
    assert p_above["liquidated"] is False
    assert p_eq["liquidated"] is True
    assert p_below["liquidated"] is True
    _assert_equity_identity(p_above, initial_capital=100.0)
    _assert_equity_identity(p_below, initial_capital=100.0)

    # MMR=0.0 stays unliquidated even strictly below zero equity (RETEST01-OBS-01)
    c_zero, _ = _mm_fixture(mmr=0.0, low0=50.0)
    p_zero = run_shared_portfolio_target_market(**c_zero, targets=t, report_level="audit").payload
    assert p_zero["liquidated"] is False

    # Post-funding tip: bars 2 & 3 dip to low0=82.55 — SAFE without funding, but bar 2 close funding debit
    # (4 * 104 * 0.05 = 20.80) tips equity strictly below MM on bar 3 -> liquidates!
    c_safe, _ = _mm_fixture(mmr=0.05, low0=82.55, funding_rate_b2=0.0)
    c_safe["lows"][3, 0] = 82.55
    c_tip, _ = _mm_fixture(mmr=0.05, low0=82.55, funding_rate_b2=0.05)  # 4*104*0.05 = 20.80 debit!
    c_tip["lows"][3, 0] = 82.55
    p_safe = run_shared_portfolio_target_market(**c_safe, targets=t, report_level="audit").payload
    p_tip = run_shared_portfolio_target_market(**c_tip, targets=t, report_level="audit").payload
    assert p_safe["liquidated"] is False
    assert p_tip["liquidated"] is True
    _record({"round": "AG110", "case": "mm_quantum_and_funding_tip", "star_low0": star, "eq_liq": bool(p_eq["liquidated"]), "funding_tip_liq": bool(p_tip["liquidated"])})


def test_ag110_h2_option_missing_fixing_package_stale_fx_fee_tier_and_rollback():
    """H2: Unpublished option fixing (nav=None), package stale +1ns, fee tier POST_COST_MARGIN (7), rollback."""
    opt_r, _ = _run_literal_option(_literal_option_plan(20))
    assert opt_r.nav is None

    # Package atomic rollback on fee tier pushing post-cost margin over capital (111.0)
    ts = np.arange(6, dtype=np.int64) * 3_600_000_000_000
    closes = np.column_stack([100.0 + np.arange(6), 125.0 + np.arange(6)])
    mkt = dict(
        timestamps_ns=ts, opens=closes, highs=closes + 1.0, lows=closes - 1.0, closes=closes,
        volumes=np.full_like(closes, 1000.0), funding=np.zeros_like(closes), funding_mask=np.zeros(6, dtype=np.bool_),
        symbols=("A", "B"), contract_sizes=np.ones(2), leverages=np.full(2, 3.0), fee_rates=np.full(2, 0.01),
        initial_capital=111.0, maintenance_ratio=0.005, slippage_rate=0.0, use_funding=False,
    )
    arr = dict(
        command_bars=np.array([1], dtype=np.uint64), package_ids=np.array([77], dtype=np.uint64),
        package_leg_offsets=np.array([0, 2], dtype=np.uint64),
        execution_policies=np.array(["atomic_bar_simulation"]), residual_policies=np.array(["record"]),
        max_staleness_ns=np.array([10], dtype=np.int64),
        order_ids=np.array([1, 2], dtype=np.int64), symbol_ids=np.array([0, 1], dtype=np.uint32),
        signed_qty=np.array([2.0, -1.0]), quantity_sources=np.array(["fixed", "fixed"]),
        source_legs=np.array([-1, -1], dtype=np.int64), quantity_ratios=np.array([1.0, 1.0]),
        fill_fractions=np.array([1.0, 1.0]), qty_step=np.array([0.1, 0.1]),
        min_qty=np.zeros(2), min_notional=np.zeros(2), source_age_ns=np.array([0, 0], dtype=np.int64),
        venue_codes=np.array([1, 1], dtype=np.uint16), venue_sequence=np.array([0, 1], dtype=np.uint32),
    )
    p_fee = run_bounded_package_market(**mkt, **arr, report_level="audit").payload
    assert int(p_fee["fill_count"]) == 0
    assert 7 in [int(x) for x in p_fee["package_v2_leg_rejection_code"]]
    assert float(p_fee["final_equity"]) == pytest.approx(111.0, abs=1e-12)

    # Stale FX +1ns aborts cleanly even with ample capital
    mkt_ample = dict(mkt, initial_capital=10_000.0, fee_rates=np.zeros(2))
    arr_stale = dict(arr, source_age_ns=np.array([10, 11], dtype=np.int64))
    p_stale = run_bounded_package_market(**mkt_ample, **arr_stale, report_level="audit").payload
    assert int(p_stale["fill_count"]) == 0
    assert float(p_stale["final_equity"]) == pytest.approx(10_000.0, abs=1e-12)
    _record({"round": "AG110", "case": "option_stale_fx_fee_tier_rollback", "ok": True})


def test_ag110_h3_direct_prepared_batch_parity_and_real_output_mutation():
    """H3: Direct == prepared cache hit == batch on identical [1:6] test window; real-output mutation caught."""
    common, t = _mm_fixture(mmr=0.05, low0=85.0)
    common_16 = dict(common)
    for k in ("timestamps_ns", "opens", "highs", "lows", "closes", "volumes", "funding", "funding_mask"):
        common_16[k] = np.ascontiguousarray(common[k][1:6])
    t_16 = np.ascontiguousarray(t[1:6])

    cache = NativeExecutionPreparationCache()
    direct = run_shared_portfolio_target_market(**common_16, targets=t_16, report_level="audit")
    prep1 = run_shared_portfolio_target_market(**common_16, targets=t_16, report_level="audit", cache=cache)
    prep2 = run_shared_portfolio_target_market(**common_16, targets=t_16, report_level="audit", cache=cache)
    assert cache.diagnostics["cache_hit"] >= 1
    assert direct.payload["native_execution_terminal_fingerprint"] == prep1.payload["native_execution_terminal_fingerprint"] == prep2.payload["native_execution_terminal_fingerprint"]
    # Bar-by-bar equity parity between direct and prepared cache hit
    for key in ("portfolio_symbol_realized_pnl", "portfolio_symbol_unrealized_pnl", "portfolio_symbol_fee", "portfolio_symbol_funding"):
        np.testing.assert_allclose(np.asarray(direct.payload[key]), np.asarray(prep2.payload[key]), rtol=0.0, atol=0.0)
    if "equity" in direct.payload:
        np.testing.assert_allclose(np.asarray(direct.payload["equity"]), np.asarray(prep2.payload["equity"]), rtol=0.0, atol=0.0)

    # Batch parity via NativeTargetWfoRuntimeV2 on exact same test window [1:6] (initial state & first-fold target handling)
    pm = cache.prepare_market(
        timestamps_ns=common["timestamps_ns"], opens=common["opens"], highs=common["highs"],
        lows=common["lows"], closes=common["closes"], volumes=common["volumes"],
        funding=common["funding"], funding_mask=common["funding_mask"], symbols=common["symbols"],
    )
    tpl = cache.prepare_template(
        pm, contract_sizes=common["contract_sizes"], leverages=common["leverages"],
        fee_rates=common["fee_rates"], initial_capital=common["initial_capital"],
        maintenance_ratio=common["maintenance_ratio"], slippage_rate=0.0, use_funding=False, event_contract_code=2,
    )
    rt = NativeTargetWfoRuntimeV2(tpl, (NativeIRFold(1, 0, 0, 1, 1, 6),), admission_policy="reduce_first_then_increase", workers=1)
    try:
        sc = rt.score_shared(t[np.newaxis, ...], candidate_ids=np.array([101], dtype=np.uint64))
    finally:
        rt.close()
    assert float(sc.final_equity[0]) == pytest.approx(float(direct.payload["final_equity"]), abs=1e-10)
    assert sc.terminal_fingerprint[0] == direct.payload["native_execution_terminal_fingerprint"]

    # Real-output mutation check using exact same comparator!
    _assert_equity_identity(direct.payload, initial_capital=100.0)
    bad = deepcopy(dict(direct.payload))
    bad["final_equity"] = float(bad["final_equity"]) + 0.05
    with pytest.raises(AssertionError, match="final_equity identity mismatch"):
        _assert_equity_identity(bad, initial_capital=100.0)
    _record({"round": "AG110", "case": "direct_prepared_batch_parity", "cache_hits": int(cache.diagnostics["cache_hit"]), "window": "1:6", "final_equity": float(direct.payload["final_equity"])})
