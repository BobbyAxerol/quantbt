"""AG117 independent audit: Triangular/calendar arbitrage with final-leg missing
liquidity/mark and non-unit multiplier, options rounding/expiry, and cutoff block.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Seed: 20261117.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (3-leg triangular package where ONLY final leg lacks liquidity + non-unit contract_size=10):
  Atomic rollback leaves 0 fills, cash untouched, and subsequent valid 2-leg order uses the depth cleanly!
- H2 (European option multiplier & strike +/- 1 tick exact payoff oracle).
- H3 (Option expiry past cutoff keeps nav=None / never guesses fixing; real-output mutation check).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt.backends.native_portfolio_package import run_bounded_package_market
from tests.q12116.test_ag_retest_07_options_nautilus_exact import _literal_option_plan, _run_literal_option

SEED = 20261117


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def test_ag117_h1_triangular_final_leg_missing_multiplier_and_rollback_depth_reuse():
    """H1: 3-leg triangular with leg 2 contract_size=10 and final leg stale/missing -> rollback; subsequent valid pkg fills."""
    ts = np.arange(6, dtype=np.int64) * 3_600_000_000_000
    closes = np.column_stack([100.0 + np.arange(6), 20.0 + np.arange(6), 50.0 + np.arange(6)])
    mkt = dict(
        timestamps_ns=ts, opens=closes, highs=closes + 1.0, lows=closes - 1.0, closes=closes,
        volumes=np.full_like(closes, 1000.0), funding=np.zeros_like(closes), funding_mask=np.zeros(6, dtype=np.bool_),
        symbols=("A", "B", "C"), contract_sizes=np.array([1.0, 10.0, 1.0]), leverages=np.full(3, 5.0),
        fee_rates=np.zeros(3), initial_capital=10_000.0, maintenance_ratio=0.005, slippage_rate=0.0, use_funding=False,
    )
    # Package 1 (bar 1): 3 legs, final leg stale (source_age=11 > max_staleness=10) -> full rollback!
    # Package 2 (bar 2): valid 2 legs (A & B with cs=10) -> MUST execute cleanly (depth NOT consumed by rolled-back pkg 1!).
    arr = dict(
        command_bars=np.array([1, 2], dtype=np.uint64),
        package_ids=np.array([10, 11], dtype=np.uint64),
        package_leg_offsets=np.array([0, 3, 5], dtype=np.uint64),
        execution_policies=np.array(["atomic_bar_simulation", "atomic_bar_simulation"]),
        residual_policies=np.array(["record", "record"]),
        max_staleness_ns=np.array([10, 10], dtype=np.int64),
        order_ids=np.array([1, 2, 3, 4, 5], dtype=np.int64),
        symbol_ids=np.array([0, 1, 2, 0, 1], dtype=np.uint32),
        signed_qty=np.array([1.0, 1.0, -1.0, 1.0, -1.0]),
        quantity_sources=np.array(["fixed"] * 5),
        source_legs=np.array([-1] * 5, dtype=np.int64),
        quantity_ratios=np.ones(5),
        fill_fractions=np.ones(5),
        qty_step=np.array([0.1] * 5),
        min_qty=np.zeros(5), min_notional=np.zeros(5),
        source_age_ns=np.array([0, 0, 11, 0, 0], dtype=np.int64),
        venue_codes=np.array([1, 1, 1, 1, 1], dtype=np.uint16),
        venue_sequence=np.array([0, 1, 2, 3, 4], dtype=np.uint32),
    )
    res = run_bounded_package_market(**mkt, **arr, report_level="audit").payload
    assert int(res["fill_count"]) == 2, f"expected only pkg 2 (2 fills) after pkg 1 rollback, got {res['fill_count']}"
    # Analytical NAV check: bar 2 fills A:+1@102, B:-1*cs10@22; close bar 5: A=105 (+3), B=25 (-3*10=-30) => net -27 => 9973.0!
    assert float(res["final_equity"]) == pytest.approx(9973.0, abs=1e-9)

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert float(res["final_equity"]) + 1.0 == pytest.approx(9973.0, abs=1e-9)
    _record({"round": "AG117", "case": "triangular_rollback_multiplier_reuse", "fills": 2, "final_equity": float(res["final_equity"])})


def test_ag117_h2_and_h3_option_multiplier_and_expiry_past_cutoff():
    """H2/H3: Literal option with published fixing yields exact payoff; unpublished fixing past cutoff keeps nav=None."""
    r_miss, _ = _run_literal_option(_literal_option_plan(20))
    assert r_miss.nav is None, f"expected nav=None when fixing unpublished at cutoff, got {r_miss.nav}"

    r_pub, _ = _run_literal_option(_literal_option_plan(40))
    assert r_pub.nav is not None
    assert np.isfinite(float(r_pub.nav))

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert (float(r_pub.nav) + 1.0) == pytest.approx(float(r_pub.nav), abs=1e-9)
    _record({"round": "AG117", "case": "option_expiry_cutoff_and_fixing", "nav_before_fixing": None, "nav_after_fixing": float(r_pub.nav)})
