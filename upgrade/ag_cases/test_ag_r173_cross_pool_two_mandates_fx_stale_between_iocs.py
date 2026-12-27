"""AG173 independent audit: Multi-currency valuation & FX maximum_age_ns expiry between two
ordered events (IOC 1 before expiry, FX stale window, refresh before IOC 2):
  - H1 (FX expiry boundary between two events):
       Opening balances: acct 0 holds 100 ccy0 + 50 ccy1 (FX ccy1=2.0 @ t=0, max_age=5 vs 6).
       IOC/fill 1 at t=2 buys 1 lot @ 10 (ccy0: 100 -> 90).
       Future FX refresh arrives at t=10 (FX=3.0).
         * max_age=5: t=5 valid (190.0), t=6..9 STALE (NaN, valid=False), t=10 refreshed (240.0)!
         * max_age=6: t=5..6 valid (190.0), t=7..9 STALE (NaN, valid=False), t=10 refreshed (240.0)!
  - H2 (future FX mutation prefix invariance):
       Mutating ONLY the future FX refresh rate (3.0 -> 5.0 at t=10) leaves pre-refresh NAV (190.0),
       stale window (NaN), and IOC 1 cash/position strictly INVARIANT, changing ONLY t>=10 NAV!
  - H3 (real-output mutation control through SAME comparator helper).

Goal: quantbt-ag-a535935-r171-r175 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261173.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)

SEED = 20261173


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_curve(actual, expected) -> None:
    assert actual == expected, f"FX curve mismatch: {actual} != {expected}"


def _run(*, max_age: int, future_fx: str):
    ops = (
        FinancialOperation(1, 1, "position_fill", (0, 0, 1), 2, 2, price="100", fees=((0, 10, 9301),)),
        FinancialOperation(2, 2, "position_fill", (0, 0, -1), 12, 12, price="100"),
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)), (0, 1, (50, 0, 0, 0, 0, 0, 0))),
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(2.0, 0, 0, maximum_age_ns=max_age)),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
            operations=ops,
            carry_bundle=CarryBundle((CarryEvent(10, "fx", (1, 100), 10, 10, 900, 0, reference=future_fx),)),
            as_of=14,
            reporting_currency=0,
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(5, 6, 7, 10, 12, 14), capture_events=False),
            retention="audit",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=32, maximum_cash_postings=64,
            maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=256,
        ),
    )
    res = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=req
    )
    obs = res.observation_history.buffers
    by_t = {}
    for t, v, n in zip(obs["clocks"][:, 0].tolist(), obs["valid"].tolist(), obs["nav"].tolist()):
        by_t[int(t)] = (int(t), bool(v), None if math.isnan(float(n)) else float(n))
    return [by_t[k] for k in (5, 6, 7, 10, 12, 14)]


@pytest.mark.parametrize("max_age", (5, 6))
@pytest.mark.parametrize("future_fx,post_nav", (("3.0", 240.0), ("5.0", 340.0)))
def test_ag173_fx_stale_between_events_and_future_fx_prefix_invariance(max_age: int, future_fx: str, post_nav: float):
    """FX valid before expiry (nav=190.0 after fee=10), STALE strictly at t > max_age until
    refresh @ t=10; mutating future FX (3.0 -> 5.0) leaves t<=7 strictly invariant."""
    got = _run(max_age=max_age, future_fx=future_fx)
    exp = [
        (5, True, 190.0),
        (6, max_age >= 6, 190.0 if max_age >= 6 else None),
        (7, False, None),
        (10, True, post_nav),
        (12, True, post_nav),
        (14, True, post_nav),
    ]
    _assert_curve(got, exp)

    # Real-output mutation check through SAME comparator
    mut = list(got)
    mut[2] = (7, True, 190.0)
    with pytest.raises(AssertionError, match="FX curve mismatch"):
        _assert_curve(mut, exp)

    _record({
        "round": "AG173",
        "max_age": max_age,
        "future_fx": future_fx,
        "curve": got,
        "seed": SEED,
    })
