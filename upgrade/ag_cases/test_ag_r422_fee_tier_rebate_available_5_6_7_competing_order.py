"""AG422 independent audit: Fee tier working cash & competing order
(`test_fee_tier_working_cash.py` & `AG373`). Keeps order `10` waiting to `t=6`
(maker) and `t=8` (taker), rebate schedule `effective_at=5` shifting
`available_at in (5, 6, 7)`. Inserts a competing order `11` (`lots=1, price=100,
t=7`) between maker `t=6` and taker `t=8`, testing TWO cash levels straddling
the exact reserve boundary (`gap in (-1, 0)`) computed from remaining reserve!
Also isolates report delay (`delay in (0, 4)`), verifies signed fee, volume,
free & locked cash at `cut in (4, 7)`, and guards against order-11 altering
depth ordering.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): available in (5, 6, 7), delay in (0, 4),
    gap in (-1, 0), cut in (4, 7).
    Computes exact spendable cash boundary after `t=6` maker fill so order `11`
    at `t=7` is rejected at `gap=-1` (`INSUFFICIENT_NATIVE_CURRENCY`) and
    accepted at `gap=0` (locking 1 lot at new unit price `104` if `available<=6`
    else `101`!).
  - H2 [regression, ENGINE] (4 cases): reference `test_tier_then_signed_maker_schedule_with_cold_restore`
    subset (available in (5, 7), delay in (0, 4), cut=7).
  - H3 [new, GUARD] (2 cases): at `available=7` (after `t=6` maker fill),
    `t=6` fill still pays positive fee `+1` (NOT rebate `-1`!) across `delay in (0, 4)`.

Seed: 20261422.
Route: NativeFinancialStreamSessionV2 / fee tier working cash.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution_rules import OrderExecutionFeeSchedule, OrderExecutionFeeTier
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_fee_tier_working_cash import crossing, restore
from tests.q12116.test_modeled_opportunity_eligibility import _audited, _quote, _simulate
from tests.q12116.test_order_depth_cash_path import fee

SEED = 20261422


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _build(available: int, delay: int, cash: int, *, compete: bool = True):
    raw = crossing("quote", 3, 1, cash=cash, delay=delay)
    b = raw.order_bundle
    (old,) = b.fee_profiles
    newer = OrderExecutionFeeSchedule(
        revision=2,
        effective_at=5,
        available_at=available,
        tiers=(
            OrderExecutionFeeTier(
                minimum_committed_count=0,
                maker_fees=(replace(fee(0, 0), rate="-0.01"),),
                taker_fees=(fee(0, 4),),
            ),
        ),
    )
    quotes = (
        *b.opportunities,
        _quote(52, 6, age=1, lots=1, role="maker"),
        _quote(53, 8, age=1, lots=2),
    )
    cmds = b.scheduled_commands + ((place(11, 7, price=100, lots=1),) if compete else ())
    profile = replace(old, schedules=(*old.schedules, newer))
    return replace(
        raw,
        order_bundle=replace(b, fee_profiles=(profile,), opportunities=quotes, scheduled_commands=cmds),
    )


@pytest.mark.parametrize("available", [5, 6, 7])
@pytest.mark.parametrize("delay", [0, 4])
@pytest.mark.parametrize("gap", [-1, 0])
@pytest.mark.parametrize("cut", [4, 7])
def test_ag422_h1_rebate_available_5_6_7_competing_cash_boundary(
    request, available: int, delay: int, gap: int, cut: int
):
    bridge = -1 if available <= 6 else 1
    # At t=7, after t=3 fill (200+3) and t=6 fill (100+bridge):
    # - order 10 (already resting from t=1) holds 2 * o10_unit (104 if available<=6 else 101).
    # - competing order 11 (arriving at t=7) sees the new schedule (available_at<=7 -> taker=4, unit=104)!
    o10_unit = 104 if available <= 6 else 101
    o11_unit = 104
    cash = 200 + 3 + 100 + bridge + 2 * o10_unit + o11_unit + gap
    raw = _build(available, delay, cash, compete=True)
    full = _audited(raw, 20)
    prefix = _audited(raw, cut)
    known = _simulate(prefix)
    direct = _simulate(full)
    cold = restore(prefix, full)
    assert reports(direct) == reports(cold)

    # At t=8 (quote 53, taker fee=4 -> 208 for 2 lots):
    # - When available in (5, 6), order 10 already re-reserved 2*104=208 at t=6 -> fills 2@100.
    # - When available == 7 and gap == -1, order 11 was rejected at t=7 (103 free cash) -> order 10 fills 2@100.
    # - When available == 7 and gap == 0, order 11 locked all 104 free cash while order 10 still held
    #   only 2*101=202 (reserves reconcile on admission/fill/amend, not on schedule arrival); at t=8,
    #   order 10 hits INSUFFICIENT_NATIVE_CURRENCY (releases 202) and order 11 fills 1@100 (fee=4)!
    exp_accepted_11 = gap >= 0
    o10_shortfall = available == 7 and gap == 0
    if o10_shortfall:
        exp_fills = [[10, 100, 2], [10, 100, 1], [11, 100, 1]]
        exp_volume = [400]
        exp_held_term = 0
        exp_cash_free_term = 202
        exp_nav = 602
    else:
        exp_fills = [[10, 100, 2], [10, 100, 1], [10, 100, 2]]
        exp_volume = [500]
        exp_held_term = o11_unit if exp_accepted_11 else 0
        exp_cash_free_term = cash - (200 + 3 + 100 + bridge + 200 + 4) - exp_held_term
        exp_nav = cash - 3 - bridge - 4

    exp_pre_held = 3 * 101 if cut == 4 else (2 * o10_unit + (o11_unit if exp_accepted_11 else 0))
    exp_pre_total = (cash - 203) if cut == 4 else (cash - 203 - 100 - bridge)

    got = {
        "pre_cash": [int(x) for x in balances(known)[0, 0][:2]],
        "fills": [list(x) for x in fills(cold)],
        "fees": list(cold.native.order_execution.report_fee_counts.tolist()),
        "volume": list(cold.native.order_execution.fee_volume_counts.tolist()),
        "o10_rejected_t8": any(
            r["order_id"] == 10 and r["economic_at"] == 8 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
            for r in reports(cold)
        ),
        "o11_rejected": any(r["command_id"] == 11 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in reports(cold)),
        "term_cash": [int(x) for x in balances(cold)[0, 0][:2]],
        "nav_exact": format(Decimal(str(cold.nav)).normalize(), "f"),
    }
    exp = {
        "pre_cash": [exp_pre_total - exp_pre_held, exp_pre_held],
        "fills": exp_fills,
        "fees": [3, bridge, 4],
        "volume": exp_volume,
        "o10_rejected_t8": o10_shortfall,
        "o11_rejected": not exp_accepted_11,
        "term_cash": [exp_cash_free_term, exp_held_term],
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["o11_rejected"] = not bad["o11_rejected"]
    assert bad["nav_exact"] == got["nav_exact"]
    assert _first_diff(bad, exp) == "o11_rejected"

    _record(
        {
            "round": "AG422",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"available": available, "delay": delay, "gap": gap, "cut": cut, "cash": cash},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("available", [5, 7])
@pytest.mark.parametrize("delay", [0, 4])
def test_ag422_h2_reg_tier_signed_maker_baseline(request, available: int, delay: int):
    raw = _build(available, delay, 1000, compete=False)
    full = _audited(raw, 20)
    out = restore(_audited(raw, 7), full)
    bridge = -1 if available <= 6 else 1
    assert out.native.order_execution.report_fee_counts.tolist() == [3, bridge, 4]
    assert out.nav == 993 - bridge
    _record(
        {
            "round": "AG422",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"available": available, "delay": delay},
        }
    )


@pytest.mark.parametrize("delay", [0, 4])
def test_ag422_h3_late_available_7_pays_positive_fee_at_t6(request, delay: int):
    raw = _build(7, delay, 1000, compete=False)
    out = _simulate(_audited(raw, 20))
    assert out.native.order_execution.report_fee_counts.tolist() == [3, 1, 4]
    assert out.nav == 992
    _record(
        {
            "round": "AG422",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"delay": delay},
            "expected": "available_7_no_premature_rebate_at_t6",
        }
    )
