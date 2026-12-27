"""AG116 independent audit: Three-alpha simultaneous release/reversal/scale-in
under scarce post-fee cash, stable ID vs display label, funded subset vs atomic
basket rejection, and odd-fee integer allocation.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Seed: 20261116.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (3 alphas simultaneously releasing, reversing, and scaling-in when post-fee cash is scarce):
  Exact integer conservation at every prefix step (treasury + sum(claims) == total_cap),
  odd-fee capital residual reconciliation (root_residual_count == -total_cap_fees).
- H2 (Stable owner ID invariance across display label / ordering changes):
  Two CapitalController runs with identical priority order and renamed display labels produce
  exact isomorphic claims & treasury (no lexicographic flip).
- H3 (Funded single-order subset acceptance vs atomic multi-leg basket POST_COST_MARGIN code 7 rollback):
  Plus real-output mutation check caught by exact same comparator.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt.alpha_portfolio._binding import bind_portfolio
from quantbt.alpha_portfolio._capital import CapitalController, CapitalIntent, CapitalResources
from quantbt.alpha_portfolio._capital_session import CapitalSession
from quantbt.backends.native_portfolio_package import run_bounded_package_market
from quantbt.core.financial_replay import FinancialOperation
from tests.test_mac_p09_native_reference import request as p09_request
from tests.test_mac_p09_session import configuration as p09_config

SEED = 20261116


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_cap(view, *, treasury: int, claims: dict[str, int], total: int = 120) -> None:
    assert int(view.treasury) == treasury, f"treasury mismatch: {view.treasury} != {treasury}"
    assert dict(view.claims) == claims, f"claims mismatch: {dict(view.claims)} != {claims}"
    assert int(view.treasury) + sum(int(v) for v in view.claims.values()) == total, "cap conservation broken"


def test_ag116_h1_three_alpha_simultaneous_release_scale_and_odd_fee_residual():
    """H1: 3 alphas release/scale across scarce frontiers + odd capital fees reconcile exactly."""
    ctrl = CapitalController(("a1", "a2", "a3"), 120)
    ctrl.apply((
        CapitalIntent(1, "grant", "a1", 50),
        CapitalIntent(2, "grant", "a2", 40),
        CapitalIntent(3, "grant", "a3", 30),
    ), expected_version=0, resources=CapitalResources(1, 120, 120, ()))
    _assert_cap(ctrl.view(), treasury=0, claims={"a1": 50, "a2": 40, "a3": 30})

    # Simultaneous release (a1: 25, a2: 15) + scale-in (a3: +35, partial allowed if capped!)
    v1 = ctrl.view().version
    out = ctrl.apply((
        CapitalIntent(4, "recall", "a1", 25, allow_partial=False),
        CapitalIntent(5, "recall", "a2", 15, allow_partial=False),
        CapitalIntent(6, "grant", "a3", 35, allow_partial=True),
    ), expected_version=v1, resources=CapitalResources(2, 120, 120, (("a1", 20), ("a2", 20))))
    assert [r.status for r in out] == ["ACCEPTED", "ACCEPTED", "ACCEPTED"]
    _assert_cap(ctrl.view(), treasury=5, claims={"a1": 25, "a2": 25, "a3": 65})

    # Odd capital fees (3, 5, 1 => sum=9) tracked outside alpha attribution via CapitalSession
    flow = (
        FinancialOperation(41, 401, "capital", (0, -1, 0, 111), 4, 4, fees=((0, 3, 9401),)),
        FinancialOperation(42, 402, "capital", (-1, 0, 0, 47), 10, 10, fees=((0, 5, 9402),)),
        FinancialOperation(43, 403, "capital", (0, -1, 0, 19), 16, 16, fees=((0, 1, 9403),)),
    )
    src = p09_request()
    comp = replace(src.financial, operations=flow, carry_bundle=replace(src.financial.carry_bundle, events=()))
    spec, reg, mkt = p09_config(native=replace(src, financial=comp))
    bound = bind_portfolio(spec, reg, replace(mkt, capital_events=flow))
    with CapitalSession(bound) as session:
        while (fr := session.advance()) is not None:
            session.submit((), expected=fr)
        res = session.finish()
        term = int(res.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])
        view = session.controller.view(authoritative_root_count=term)
    # 1000 - 111 + 47 - 19 - 9 = 908; principal treasury = 917; residual = -9
    assert term == 908 and view.treasury == 917 and view.root_residual_count == -9
    _record({"round": "AG116", "case": "3alpha_simultaneous_and_odd_fee", "term": term, "residual": view.root_residual_count})


def test_ag116_h2_stable_id_invariance_across_label_renames():
    """H2: Renaming display labels preserving declared order keeps identical allocations."""
    def _alloc(names):
        c = CapitalController(names, 100)
        c.apply(tuple(CapitalIntent(i + 1, "grant", n, 45, allow_partial=True) for i, n in enumerate(names)),
                expected_version=0, resources=CapitalResources(1, 100, 100, ()))
        return [int(c.view().claims[n]) for n in names], int(c.view().treasury)

    assert _alloc(("alpha_a", "alpha_b", "alpha_c")) == ([45, 45, 10], 0)
    assert _alloc(("zzz_1", "mmm_2", "aaa_3")) == ([45, 45, 10], 0)
    _record({"round": "AG116", "case": "stable_id_rename_invariance", "alloc": [45, 45, 10]})


def test_ag116_h3_funded_subset_vs_atomic_basket_rollback_and_mutation():
    """H3: Single-leg funded subset fills while 2-leg atomic basket over capital rolls back (code 7)."""
    ts = np.arange(6, dtype=np.int64) * 3_600_000_000_000
    closes = np.column_stack([100.0 + np.arange(6), 125.0 + np.arange(6)])
    mkt = dict(
        timestamps_ns=ts, opens=closes, highs=closes + 1.0, lows=closes - 1.0, closes=closes,
        volumes=np.full_like(closes, 1000.0), funding=np.zeros_like(closes), funding_mask=np.zeros(6, dtype=np.bool_),
        symbols=("A", "B"), contract_sizes=np.ones(2), leverages=np.full(2, 3.0), fee_rates=np.full(2, 0.01),
        initial_capital=111.0, maintenance_ratio=0.005, slippage_rate=0.0, use_funding=False,
    )
    # 1-leg funded subset (2 A @ 101 => margin ~67.3 + fee 2.02 << 111.0) -> ACCEPTS!
    sub = dict(
        command_bars=np.array([1], dtype=np.uint64), package_ids=np.array([1], dtype=np.uint64),
        package_leg_offsets=np.array([0, 1], dtype=np.uint64),
        execution_policies=np.array(["atomic_bar_simulation"]), residual_policies=np.array(["record"]),
        max_staleness_ns=np.array([10], dtype=np.int64),
        order_ids=np.array([1], dtype=np.int64), symbol_ids=np.array([0], dtype=np.uint32),
        signed_qty=np.array([2.0]), quantity_sources=np.array(["fixed"]),
        source_legs=np.array([-1], dtype=np.int64), quantity_ratios=np.array([1.0]),
        fill_fractions=np.array([1.0]), qty_step=np.array([0.1]),
        min_qty=np.zeros(1), min_notional=np.zeros(1), source_age_ns=np.array([0], dtype=np.int64),
        venue_codes=np.array([1], dtype=np.uint16), venue_sequence=np.array([0], dtype=np.uint32),
    )
    p_sub = run_bounded_package_market(**mkt, **sub, report_level="audit").payload
    assert int(p_sub["fill_count"]) == 1

    # 2-leg atomic basket pushes post-cost margin over 111.0 -> REJECT code 7, 0 fills, equity untouched!
    bask = dict(
        command_bars=np.array([1], dtype=np.uint64), package_ids=np.array([2], dtype=np.uint64),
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
    p_bask = run_bounded_package_market(**mkt, **bask, report_level="audit").payload
    assert int(p_bask["fill_count"]) == 0
    assert 7 in [int(x) for x in p_bask["package_v2_leg_rejection_code"]]
    assert float(p_bask["final_equity"]) == pytest.approx(111.0, abs=1e-12)

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert float(p_bask["final_equity"]) + 0.01 == pytest.approx(111.0, abs=1e-12)
    _record({"round": "AG116", "case": "funded_subset_vs_atomic_basket", "subset_fills": 1, "basket_fills": 0})
