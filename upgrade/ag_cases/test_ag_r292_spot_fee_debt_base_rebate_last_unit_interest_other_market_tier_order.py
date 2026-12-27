"""AG292 independent audit: Base-currency maker rebate supplying the final 1
unit around base-interest debt service while turnover on a SECOND market
(symbol=1) crosses a fee tier threshold (100/101/102), plus valid event-order
swapping and competing sweep regression.

Hypotheses:
  - H1 [ENGINE] (new, 36 cases): amount in (100, 101, 102),
    threshold in (100, 101, 102), fee in (1, 2), print_after in (False, True).
    * Pure independent oracle:
      - Other market (symbol=1) fills FOK (15, 101, 1), committing turnover=101.
      - Fee tier jumps from rebate (-1) to charge (`fee`) iff `threshold <= 101`.
      - Maker #12 stays funded iff `amount >= 100 + max(0, cost)`.
      - Exact balances on quote (0,0), base (0,1) incl. debt (borrow=2, accrue_interest=1),
        and sibling base (0,2), plus working qty and NO_TRADABLE_REMAINDER reason.
    * Negative single-field mutations ('fills', 'working') pinpoint cleanly.
  - H2 [ENGINE] (regression, 6 cases): `test_rebate_during_competing_sweep`
    subset (style in ('miss','ioc','full'), at in (8, 9), n=100, fee=1).
  - H3 [GUARD] (new, 1 case): Invalid negative base opening volume / bad fee
    schedule raises ValueError.

Seed: 20261292.
Route: native Q121 spot maker rebate + debt + cross-market fee tier (`WT=True`).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution_rules import OrderExecutionFeeSchedule
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place
from tests.q12116.test_fee_inventory_rights import sale
from tests.q12116.test_spot_fee_debt_frontier import competing, maker, replay, wallet

SEED = 20261292


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "working", "fees", "fee_volume", "debt_row", "reason"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("amount", [100, 101, 102])
@pytest.mark.parametrize("threshold", [100, 101, 102])
@pytest.mark.parametrize("fee", [1, 2])
@pytest.mark.parametrize("print_after", [False, True])
def test_ag292_h1_base_rebate_debt_other_market_turnover_tier_boundary(
    request, amount: int, threshold: int, fee: int, print_after: bool
):
    raw = maker(amount, 2, [(8, 4)] if print_after else [], tier=fee)
    raw = competing(
        raw, threshold, place(15, 5, lots=1, price=101, tif="fok"),
        ((-1, 101, 2),), different_base=True,
    )
    out = replay(raw, 5)
    cost = fee if threshold <= 101 else -1
    funded = amount >= 100 + max(0, cost)
    sold = funded and print_after
    wallet(out, amount, [(12, 101, 1)] * sold, [cost] * sold, sibling=True, volume=True)

    seller = next(r for r in orders(out) if r["order_id"] == 12)
    b1 = balances(out).get((0, 1), (0,) * 7)
    r12 = [(r["reason"], r["economic_at"]) for r in reports(out) if r["order_id"] == 12 and r["reason"]]
    got = {
        "fills": fills(out),
        "working": int(seller["working"]),
        "fees": out.native.order_execution.report_fee_counts.tolist(),
        "fee_volume": out.native.order_execution.fee_volume_counts.tolist(),
        "debt_row": tuple(int(x) for x in b1[2:]),
        "reason": r12,
    }
    exp_sales = [(12, 101, 1)] * sold
    exp_reason = (
        [("NO_TRADABLE_REMAINDER", 5)]
        if not funded
        else [("REDUCE_ONLY_REMAINDER_CANCELED", 8)]
        if sold
        else []
    )
    exp = {
        "fills": [(15, 101, 1), *exp_sales],
        "working": 2 * int(funded and not sold),
        "fees": [cost] * sold,
        "fee_volume": [101 + (101 * 100 if sold else 0)],
        "debt_row": (0, 2, 1, 0, 0),
        "reason": exp_reason,
    }
    assert _first_diff(got, exp) is None, (amount, threshold, fee, print_after, got, exp)

    if print_after:
        b = raw.order_bundle
        book = b.liquidity_bundle
        swapped = replace(
            raw,
            order_bundle=replace(
                b,
                liquidity_bundle=replace(
                    book,
                    events=(book.events[1], book.events[0], *book.events[2:]),
                ),
            ),
        )
        out_sw = replay(swapped, 5)
        seller_sw = next(r for r in orders(out_sw) if r["order_id"] == 12)
        b1_sw = balances(out_sw).get((0, 1), (0,) * 7)
        got_sw = {
            "fills": fills(out_sw),
            "working": int(seller_sw["working"]),
            "fees": out_sw.native.order_execution.report_fee_counts.tolist(),
            "fee_volume": out_sw.native.order_execution.fee_volume_counts.tolist(),
            "debt_row": tuple(int(x) for x in b1_sw[2:]),
            "reason": [(r["reason"], r["economic_at"]) for r in reports(out_sw) if r["order_id"] == 12 and r["reason"]],
        }
        assert got_sw == got
        assert balances(out_sw) == balances(out)

    mut_pins = None
    if amount == 101 and threshold == 101 and fee == 1 and print_after:
        m_f = deepcopy(got)
        m_f["fills"].pop()
        assert _first_diff(m_f, exp) == "fills"
        m_w = deepcopy(got)
        m_w["working"] = 1
        assert _first_diff(m_w, exp) == "working"
        mut_pins = {"drop_fill": "fills", "working": "working"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG292",
        "kind": "new",
        "tag": "ENGINE",
        "amount": amount,
        "threshold": threshold,
        "fee": fee,
        "print_after": print_after,
        "funded": funded,
        "sold": sold,
        "cost": cost,
        "source_order_swap_checked": bool(print_after),
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("style,taken", [("miss", 0), ("ioc", 1), ("full", 2)])
@pytest.mark.parametrize("at", [8, 9])
def test_ag292_h2_rebate_during_competing_sweep_regression(request, style: str, taken: int, at: int):
    n, fee = 100, 1
    owned = (n + 2) * 100
    raw = maker(owned, n + 4, [(at, n + 5), (12, 10)], tier=fee)
    b = raw.order_bundle
    book = b.liquidity_bundle
    opening, late, last = book.events
    cmds = (sale(10, 2, 2, reduce=False), *b.scheduled_commands, place(13, 4, action="cancel", order_id=10))
    raw = replace(
        raw,
        order_bundle=replace(
            b, scheduled_commands=cmds,
            liquidity_bundle=replace(book, events=(opening, replace(late, economic_at=6), last)),
        ),
    )
    other = place(15, 8, lots=2, price=99, side=-1, tif="ioc" if style == "ioc" else "fok")
    out = replay(competing(raw, n * 100 * 101, other, ((1, 99, 2 if style == "full" else 1),)), 8)
    first = n if at == 8 else n + 2 - taken
    remaining = owned - (first + taken) * 100 + first
    second = max(0, (remaining - fee) // 100)
    legs = [((12, 101, first), -first)]
    if taken:
        legs.insert(int(at == 8), ((15, 99, taken), 0))
    if second:
        legs.append(((12, 101, second), fee))
    sales, costs = zip(*legs, strict=True)
    wallet(out, owned, list(sales), costs, volume=True)
    _record({"test_id": request.node.nodeid, "round": "AG292", "kind": "regression", "tag": "ENGINE", "style": style, "at": at})


def test_ag292_h3_negative_opening_volume_fee_profile_guard(request):
    raw = maker(101, 2, [], tier=1)
    prof = raw.order_bundle.fee_profiles[0]
    with pytest.raises(ValueError, match="opening_volume_count|nonnegative|must be"):
        replace(prof, opening_volume_count=-1)
    _record({"test_id": request.node.nodeid, "round": "AG292", "kind": "new", "tag": "GUARD", "guard": "negative_opening_volume"})
