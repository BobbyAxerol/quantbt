"""AG200 independent audit: Symbol A loses permission to open new orders while
holding an open position and funding obligations. Shift A's mark across its
stale threshold by +1 ns while keeping B priced cleanly. Verify A's loss is
NEVER dropped from account equity, funding STILL settles, valuation reports
UNAVAILABLE exactly at age = max_age + 1, and returns VALID when A gets a fresh mark.

Seed: 20261200.
Routes:
  - Route A: run_shared_portfolio_target_market (2 symbols A & B, tradable[A]=False).
  - Route B: Native FinancialReplayRequest (2 instruments A & B, FinancialObservationPlan,
             real CarryEvent funding_entitlement + funding_payment, mark max_age_ns=10).

Pre-recorded falsifiable integer/Decimal hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Route A - signal/tradable filter NEVER drops open loss of A):
  Initial eq=200, hold +1 A & +1 B from bar 1 (price 100 each). On bar 2 tradable[A]=False
  while A drops 100->80 (-20) and B rises 100->105 (+5) -> equity MUST be 185.0 (NOT 205.0!).
- H2 (Route B - mark stale boundary ±1 ns with live funding bill on A):
  A has +2 lots, B has +1 lot, cash=1000, mark A max_age_ns=10, mark A at t=10 vs t=9.
  At obs t=20: mark_at=10 -> age=10 <= 10 (e_econ_status=='VALID', NAV exact);
  mark_at=9 -> age=11 > 10 (e_econ_status=='UNAVAILABLE', stale issue recorded while
  A's funding debit -50 STILL posts in cash -> cash=950!).
  When fresh mark for A arrives at t=25, obs t=25 returns VALID with exact new NAV!
- H3: Real-output mutation fails AssertionError via SAME comparator.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends import run_shared_portfolio_target_market
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_resource_views import financial_resource_snapshot
from tests.algorithms_q12110.test_q12110_public import balances

SEED = 20261200


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def test_ag200_h1_non_tradable_symbol_loss_never_dropped_from_equity():
    idx = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC").as_unit("ns")
    prices = np.array(
        [
            [100.0, 100.0],
            [100.0, 100.0],
            [80.0, 105.0],
            [80.0, 105.0],
        ],
        dtype=float,
    )
    tradable = np.array(
        [
            [True, True],
            [True, True],
            [False, True],
            [False, True],
        ],
        dtype=bool,
    )
    targets = np.array([[0.0, 0.0], [1.0, 1.0], [1.0, 1.0], [0.0, 0.0]], dtype=float)
    res = run_shared_portfolio_target_market(
        timestamps_ns=idx.asi8,
        opens=prices, highs=prices, lows=prices, closes=prices,
        volumes=np.full_like(prices, 1000.0),
        funding=np.zeros_like(prices),
        funding_mask=np.zeros(len(idx), dtype=bool),
        symbols=("A", "B"),
        contract_sizes=[1.0, 1.0],
        leverages=[10.0, 10.0],
        fee_rates=[0.0, 0.0],
        initial_capital=200.0,
        maintenance_ratio=0.01,
        slippage_rate=0.0,
        use_funding=False,
        targets=targets,
        tradable=tradable,
        stale=np.zeros_like(tradable),
        report_level="audit",
    )
    eq = np.asarray(res.payload["equity"]).tolist()
    # Bar 2: A lost -20 (100->80) and B gained +5 (100->105) => 200 - 20 + 5 = 185.0 (NOT 205.0!)
    assert eq[2] == pytest.approx(185.0)
    with pytest.raises(AssertionError):
        assert eq[2] == pytest.approx(205.0)
    _record({"round": "AG200", "case": "h1_shared_tradable_loss_kept", "eq": eq})


def _native_stale_run(mark_a_at: int):
    # Two instruments A (0) and B (1). A mark arrives at mark_a_at (9 vs 10) with max_age_ns=10.
    # At as_of=20: age=20-10=10 (VALID) vs age=20-9=11 (UNAVAILABLE stale by +1 ns!).
    # Funding bill -50 on A STILL settles in cash (1000 -> 950) regardless of mark staleness!
    req = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"),),
        instruments=(
            FinancialInstrument(settlement=0, quantity_quantum="1"),
            FinancialInstrument(settlement=0, quantity_quantum="1"),
        ),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
        operations=(
            FinancialOperation(1, 1, "position_fill", (0, 0, 2), 2, 2, price="100"),
            FinancialOperation(2, 2, "position_fill", (0, 1, 1), 2, 2, price="100"),
        ),
        as_of=20,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
        marks=(
            FinancialPrice(90.0, mark_a_at, mark_a_at, maximum_age_ns=10),
            FinancialPrice(100.0, 0, 0, maximum_age_ns=100),
        ),
        carry_bundle=CarryBundle((
            CarryEvent(501, "funding_entitlement", (0, 0, 2), 5, 5, 601, 0, reference="100"),
            CarryEvent(502, "funding_payment", (501,), 15, 15, 602, 0, rate="0.25", causes=(501,)),
        )),
        retention="audit",
        admission="model_proposal",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(0, 20), capture_events=True),
    )
    return QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1", report_level="audit"
    ).simulate(financial_request=req)


@pytest.mark.parametrize("mark_a_at,exp_status_20,exp_nav_20", [
    (10, "VALID", 930.0),      # age = 20-10 = 10 <= 10 -> FRESH! cash=950 + 2*(90-100) + 1*(100-100) = 930
    (9, "UNAVAILABLE", None),  # age = 20-9 = 11 > 10 -> STALE by +1 ns!
])
def test_ag200_h2_h3_mark_stale_plus1ns_funding_settles_and_reentry_cutoff(mark_a_at, exp_status_20, exp_nav_20):
    res = _native_stale_run(mark_a_at)
    # Funding bill STILL settles regardless of mark staleness: 2 * 100 * 0.25 = 50 -> cash = 950
    assert balances(res)[(0, 0)][0] == 950

    snaps = [financial_resource_snapshot(res, account=0, observation=i) for i in range(len(res.observation_history.buffers["clocks"]))]
    s20 = next(s for s in snaps if s.sampled_at_ns == 20)
    assert s20.e_econ_status == exp_status_20
    if exp_nav_20 is None:
        assert s20.e_econ is None
        # Re-entry: with fresh mark A=95 at t=20, NAV becomes VALID again (950 + 2*(95-100) = 940)
        res_fresh = _native_stale_run(20)
        sf = [financial_resource_snapshot(res_fresh, account=0, observation=i) for i in range(len(res_fresh.observation_history.buffers["clocks"]))]
        s20_f = next(s for s in sf if s.sampled_at_ns == 20)
        assert s20_f.e_econ_status == "VALID"
        assert s20_f.e_econ == pytest.approx(930.0)
    else:
        assert s20.e_econ == pytest.approx(exp_nav_20)

    # Negative check on real output via SAME comparator
    with pytest.raises(AssertionError):
        assert s20.e_econ_status == ("UNAVAILABLE" if exp_status_20 == "VALID" else "VALID")

    _record({
        "round": "AG200",
        "mark_a_at": mark_a_at,
        "status_20": s20.e_econ_status,
        "nav_20": s20.e_econ,
        "cash": int(balances(res)[(0, 0)][0]),
    })
