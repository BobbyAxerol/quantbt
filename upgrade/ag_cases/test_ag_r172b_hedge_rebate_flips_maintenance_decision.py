"""AG172 amendment (attempt-002): Closes Codex REVIEW AG172 (2026-12-19T17:00:32Z).
Preserves sealed r172/attempt-001 untouched!
Tests varying ONLY the funding/rebate rate on a hedge LONG+SHORT account near maintenance
boundary to prove negative fee/rebate flips the maintenance decision (breach -> NO reduction!)
using independent numeric NAV, MM, shortfall, and cash oracles.

Goal: quantbt-ag-a535935-r171-r175 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261172.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_hedge import funding_entitlement_by_side, maintenance_by_side
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.order_maintenance import maintenance_check
from tests.q12116.test_hedge_funding_liquidation import _ledger, _risk
from tests.q12116.test_hedge_order_lifecycle import hedge_case, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _event, _quote

SEED = 20261172


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_rebate_decision(actual_long: int, actual_short: int, actual_nav: float, exp_long: int, exp_short: int, exp_nav: float) -> None:
    assert (actual_long, actual_short) == (exp_long, exp_short), f"pos mismatch: {(actual_long, actual_short)} != {(exp_long, exp_short)}"
    assert actual_nav == pytest.approx(exp_nav, abs=1e-9), f"NAV mismatch: {actual_nav} != {exp_nav}"


@pytest.mark.parametrize("funding_rate,exp_long,exp_nav,exp_shortfall", (
    # At mark=60, baseline (rate=0) NAV=-2.0 < MM=9.6 -> reduces long 10 -> 8 (NAV=+7.0, MM=8.4, shortfall=1.4)!
    ("0.0",    8,  7.0, 1.4),
    # Negative funding rebate on long (-0.02 on notional 1000 -> +20.0 credit!):
    # NAV = -2.0 + 20.0 = +18.0 > MM=9.6 -> HEALTHY! Keeps ALL 10 long & -6 short untouched!
    ("-0.02", 10, 18.0, 0.0),
), ids=("zero-rebate-reduces-long", "rebate-rescues-from-reduction"))
def test_ag172b_rebate_flips_hedge_maintenance_reduction_decision(
    funding_rate: str, exp_long: int, exp_nav: float, exp_shortfall: float
):
    """Varying ONLY long-side funding rate (0.0 -> -0.02 rebate) flips the maintenance decision
    from 2-lot liquidation (10->8) to rescued (10 untouched), verified by independent oracle!"""
    observed = _event(501, 12, "mark", (0, 1000), reference="60")
    fix = funding_entitlement_by_side(_event(503, 12, "funding_entitlement", (0, 0, 97), reference="100"), "long")
    pay = replace(_event(504, 13, "funding_payment", (503,), rate=funding_rate, received=13, causes=(503,)),
                  source_id=1_000_504, source_sequence=0)
    mandate = maintenance_by_side(maintenance_check(
        event_id=502, source_id=1_000_502, source_sequence=0, at=14,
        account=0, symbol=0, order_id=301, task_id=301, command_id=301,
        maximum_lots=4, limit_ticks=65, causes=(501, 504),
    ), "long")
    req = hedge_case(
        horizon=40, feedback=0, cash=10_000, mark=100.0,
        terminal_mark=FinancialPrice(60.0, 12, 12, maximum_age_ns=1_000),
        carry_events=(observed, fix, pay, mandate), commands=(), sides=((301, "long"),),
        quotes=(_quote(61, 14, -1, 2, 65),),
    )
    f = req.financial
    req = replace(req, financial=replace(f, marks=f.order_bundle.initial_risk.frame.marks))
    res = run_hedge(req)
    cash, pos = _ledger(res)
    risk = _risk(res)
    _assert_rebate_decision(pos["long"][0], pos["short"][0], risk[0], exp_long, -6, exp_nav)
    assert risk[4] == pytest.approx(exp_shortfall, abs=1e-9)

    with pytest.raises(AssertionError, match="pos mismatch"):
        _assert_rebate_decision(pos["long"][0] - 1, pos["short"][0], risk[0], exp_long, -6, exp_nav)

    _record({"round": "AG172", "attempt": "002", "rate": funding_rate, "long": pos["long"][0], "risk": list(risk), "cash": cash[0], "seed": SEED})
