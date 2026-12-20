"""AG281 independent audit: Crossing a fee-tier volume threshold (<, ==, >) where
a subsequent order competes for scarce spendable cash or base-currency fee
inventory (1 unit short vs exact-fit vs omit-failed control), keeping quote-fee
tiers (maker vs taker) and base-currency fee inventory rights cleanly separated.

Hypotheses:
  - H1 [ENGINE] (regression — `crossing` matrix, 36 cases):
    Crossing fill of 2 lots @ 100 commits fee_volume_counts==[200]; next GTC
    succeeds when gap>=0 and rejects INSUFFICIENT_NATIVE_CURRENCY when gap<0.
  - H1b [ENGINE] (new — distinct maker/taker tier crossing + failed FOK + IOC retry, 6 cases):
    threshold in (199, 200, 201), omit_failed in (False, True).
    Maker stays 1, taker jumps 3 -> 5 at threshold. After fill 1 (2 @ 100, fee=3, vol=200),
    remaining cash=104. When threshold <= 200, FOK 1 @ 100 needs 105 > 104 (rejects
    INSUFFICIENT_NATIVE_CURRENCY, preserving depth), then IOC 1 @ 99 fills (fee=5, b0=0)
    IDENTICALLY to omit_failed=True. When threshold == 201, taker stays 3 so FOK fills
    1 @ 100 (fee=3, b0=1) vs omit_failed=True filling IOC 1 @ 99 (fee=3, b0=2).
  - H2 [ENGINE] (regression — base-currency fee inventory rights, 18 cases):
    Sell principal + base fee share one inventory; failed FOK leaks zero lots.
  - H2b [ENGINE] (new — base-currency fee short-1 FOK + IOC retry vs omit_failed, 4 cases):
    minimum in (1, 2), omit_failed in (False, True).
    Failed FOK (short by 1 unit of base fee) preserves full inventory for subsequent
    exact-fit IOC `sale(13, 4, 7-2*minimum, tif='ioc', reduce=True, price=99)`.
  - H3 [GUARD] (regression — unfunded crossing fill rollback, 2 cases):
    Rolls back fill & volume (fee_volume_counts==[0]).

Seed: 20261281.
Route: native Q121 spot depth/quote fee tier (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution_rules import (
    OrderExecutionFeeProfile,
    OrderExecutionFeeSchedule,
    OrderExecutionFeeTier,
)
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as depth_req, run
from tests.q12116.test_fee_inventory_rights import charged, check, sale
from tests.q12116.test_fee_tier_working_cash import crossing
from tests.q12116.test_order_depth_cash_path import fee

SEED = 20261281


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "fees", "fee_volume", "balances", "nav", "working", "rejected"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("path", ["depth", "quote"])
@pytest.mark.parametrize("before,after", [(3, 1), (1, 3)])
@pytest.mark.parametrize("threshold", [199, 200, 201])
@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_ag281_h1_fee_tier_crossing_working_cash(
    request, path: str, before: int, after: int, threshold: int, gap: int
):
    unit = 100 + (after if 200 >= threshold else before)
    cash = 200 + before + 4 * unit + gap
    out = run(crossing(path, before, after, cash=cash, threshold=threshold, second=True))
    held = (3 + int(gap >= 0)) * unit
    got = {
        "fills": fills(out),
        "fees": out.native.order_execution.report_fee_counts.tolist(),
        "fee_volume": out.native.order_execution.fee_volume_counts.tolist(),
        "balances": (balances(out)[0, 0][:2], balances(out)[0, 1][:2]),
        "nav": int(out.nav),
        "working": sum(r["working"] for r in orders(out)),
        "rejected": any(r["command_id"] == 11 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in reports(out)),
    }
    exp = {
        "fills": [(10, 100, 2)],
        "fees": [before],
        "fee_volume": [200],
        "balances": ((cash - 200 - before - held, held), (2, 0)),
        "nav": cash - before,
        "working": 3 + int(gap >= 0),
        "rejected": gap < 0,
    }
    assert _first_diff(got, exp) is None, (got, exp)

    mut_pin = None
    if path == "depth" and before == 3 and threshold == 200 and gap == 0:
        mut = deepcopy(got)
        mut["fee_volume"] = [199]
        mut_pin = _first_diff(mut, exp)
        assert mut_pin == "fee_volume"

    _record({
        "test_id": request.node.nodeid,
        "round": "AG281",
        "kind": "regression",
        "tag": "ENGINE",
        "path": path,
        "before": before,
        "after": after,
        "threshold": threshold,
        "gap": gap,
        "fee_volume": got["fee_volume"],
        "rejected": got["rejected"],
        "mut_pinpoint": mut_pin,
    })


@pytest.mark.parametrize("threshold", [199, 200, 201])
@pytest.mark.parametrize("omit_failed", [False, True])
def test_ag281_h1b_maker_taker_tier_short1_fok_and_ioc_retry(
    request, threshold: int, omit_failed: bool
):
    prof = OrderExecutionFeeProfile(
        account=0, currency=0, opening_volume_count=0,
        schedules=(OrderExecutionFeeSchedule(
            revision=1, effective_at=0, available_at=0,
            tiers=(
                OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=(fee(0, 1),), taker_fees=(fee(0, 3),)),
                OrderExecutionFeeTier(minimum_committed_count=threshold, maker_fees=(fee(0, 1),), taker_fees=(fee(0, 5),)),
            ),
        ),),
    )
    cmds = [place(10, 2, price=100, lots=2, tif="ioc")]
    if not omit_failed:
        cmds.append(place(11, 5, price=100, lots=1, tif="fok"))
    cmds.append(place(12, 6, price=99, lots=1, tif="ioc"))
    evs = [
        book_event(1, 1, levels=((-1, 100, 3),)),
        book_event(2, 6, previous=1, levels=((-1, 99, 1), (-1, 100, 1))),
    ]
    raw = depth_req(evs, cmds, balances=307)
    out = run(replace(raw, order_bundle=replace(raw.order_bundle, fee_profiles=(prof,))))

    r11 = [r["reason"] for r in reports(out) if r["order_id"] == 11 and r["reason"]]
    crossed = threshold <= 200
    if crossed:
        exp_fills = [(10, 100, 2), (12, 99, 1)]
        exp_fees = [3, 5]
        exp_vol = [299]
        exp_b0 = (0, 0)
        exp_r11 = [] if omit_failed else ["INSUFFICIENT_NATIVE_CURRENCY"]
    elif not omit_failed:
        exp_fills = [(10, 100, 2), (11, 100, 1)]
        exp_fees = [3, 3]
        exp_vol = [300]
        exp_b0 = (1, 0)
        exp_r11 = []
    else:
        exp_fills = [(10, 100, 2), (12, 99, 1)]
        exp_fees = [3, 3]
        exp_vol = [299]
        exp_b0 = (2, 0)
        exp_r11 = []

    assert fills(out) == exp_fills
    assert out.native.order_execution.report_fee_counts.tolist() == exp_fees
    assert out.native.order_execution.fee_volume_counts.tolist() == exp_vol
    assert balances(out)[0, 0][:2] == exp_b0
    assert int(out.native.order_execution.liquidity.counters[3]) == 3
    assert r11 == exp_r11

    _record({
        "test_id": request.node.nodeid,
        "round": "AG281",
        "kind": "new",
        "tag": "ENGINE",
        "threshold": threshold,
        "omit_failed": omit_failed,
        "fills": [list(x) for x in exp_fills],
        "fees": exp_fees,
        "fee_volume": exp_vol,
        "r11": r11,
        "lots_consumed": 3,
    })


@pytest.mark.parametrize("minimum", [1, 2, 3])
@pytest.mark.parametrize("size", [4, 5, 6])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_ag281_h2_base_currency_fee_short1_inventory_rights(
    request, minimum: int, size: int, tif: str
):
    opening = 7 - minimum if minimum > 1 else 0
    raw = depth_req(
        [book_event(1, 1, levels=((1, 99, 10), (-1, 100, 10)))],
        [
            *([place(11, 2, lots=7, tif="ioc")] if not opening else []),
            sale(12, 3, size, tif=tif, reduce=True, price=99),
        ],
    )
    out = run(charged(raw, 1, minimum, opening=opening))
    actual = min(size, 7 - 2 * minimum)
    if actual < size and tif == "fok":
        actual = 0
    expected = ([] if opening else [(11, 100, 7)]) + ([(12, 99, actual)] if actual else [])
    check(out, expected, 1, [minimum] * len(expected), opening)
    assert not any(row[1] for row in balances(out).values())
    _record({
        "test_id": request.node.nodeid,
        "round": "AG281",
        "kind": "regression",
        "tag": "ENGINE",
        "minimum": minimum,
        "size": size,
        "tif": tif,
        "actual": actual,
    })


@pytest.mark.parametrize("minimum", [1, 2])
@pytest.mark.parametrize("omit_failed", [False, True])
def test_ag281_h2b_base_fee_short1_fok_then_ioc_retry_control(
    request, minimum: int, omit_failed: bool
):
    opening = 7 - minimum
    retry_sz = 7 - 2 * minimum
    short1_sz = retry_sz + 1
    cmds = []
    if not omit_failed:
        cmds.append(sale(12, 3, short1_sz, tif="fok", reduce=True, price=99))
    cmds.append(sale(13, 4, retry_sz, tif="ioc", reduce=True, price=99))
    raw = depth_req([book_event(1, 1, levels=((1, 99, 10), (-1, 100, 10)))], cmds)
    out = run(charged(raw, 1, minimum, opening=opening))

    assert fills(out) == [(13, 99, retry_sz)]
    assert out.native.order_execution.report_fee_counts.tolist() == [minimum]
    assert balances(out)[0, 0][:2] == (20000 + 99 * retry_sz, 0)
    assert balances(out)[0, 1][:2] == (0, 0)
    assert int(out.native.order_execution.liquidity.counters[3]) == retry_sz

    _record({
        "test_id": request.node.nodeid,
        "round": "AG281",
        "kind": "new",
        "tag": "ENGINE",
        "minimum": minimum,
        "omit_failed": omit_failed,
        "retry_sz": retry_sz,
        "fills": [[13, 99, retry_sz]],
        "fees": [minimum],
    })


@pytest.mark.parametrize("path", ["depth", "quote"])
def test_ag281_h3_unfunded_tier_rollback_guard(request, path: str):
    out = run(crossing(path, 1, 3, cash=509))
    assert fills(out) == []
    assert out.native.order_execution.fee_volume_counts.tolist() == [0]
    assert balances(out)[0, 0][:2] == (509, 0)
    assert any(r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in reports(out))
    _record({
        "test_id": request.node.nodeid,
        "round": "AG281",
        "kind": "regression",
        "tag": "GUARD",
        "path": path,
        "fee_volume": [0],
    })
