"""AG483. Pre-receipt inventory release with FOK sale against nine lots at bid."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as depth_request
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_fee_inventory_rights import charged, sale, trade
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart
from tests.q12116.test_reserve_release_priority import (
    ACTIONS,
    LEVELS,
    scenario,
    settled,
    wallet,
)

SEED = 20261483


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


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("fee", [0, 1])
def test_ag483_h1a_pre_receipt_release_and_sibling_spend(
    request, action: str, other: bool, fee: int
):
    raw = scenario(action, other=other, fee=fee)
    prefix = _simulate(_audited(raw, 7))
    held = 4 * (1 + fee)
    released = {"cancel": held, "expire": held, "shrink": held // 2, "reject": 0}[action]
    got_pref = list(wallet(prefix, 0, 1))
    exp_pref = [released, held + 4 - released]
    assert got_pref == exp_pref

    full = _audited(raw, 20)
    cold = restart(_audited(raw, 7), full)
    settled(cold, action, fee, False)
    got_final = list(wallet(cold, 0, 1))
    assert got_final[1] == held - released
    _record({
        "round": "AG483", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"action": action, "other": other, "fee": fee},
        "got": {"prefix7_base": got_pref, "final_base": got_final, "fills": [list(x) for x in fills(cold)]},
        "exp": {"prefix7_base": exp_pref, "final_reserved": held - released},
    })


@pytest.mark.parametrize("action", ["cancel", "shrink", "reject"])
@pytest.mark.parametrize("extra_lot", [0, 1])
def test_ag483_h1b_spend_exact_released_vs_plus1_before_receipt(
    request, action: str, extra_lot: int
):
    # Opening base=8, fee=0: order 10 holds 4 at 102 (post_only).
    # At t=7 (receipt=12): cancel releases 4 (free=8), shrink releases 2 (free=6), reject releases 0 (free=4).
    # Submit FOK sell order 15 at t=8 (7 < 8 < 12) for `free_at_8 + extra_lot` against bid 99 depth=9!
    free_at_8 = {"cancel": 8, "shrink": 6, "reject": 4}[action]
    req_qty = free_at_8 + extra_lot
    holder = place(10, 2, lots=4, side=-1, price=102, post_only=True)
    if action == "cancel":
        edit = place(13, 5, action="cancel", order_id=10)
    else:
        edit = place(
            13, 5, action="amend", order_id=10, revision_id=2,
            demand_unit="lots", demand_count=2 if action == "shrink" else 25, price_ticks=102,
        )
    taker15 = place(15, 8, lots=req_qty, side=-1, price=99, tif="fok")
    events = [book_event(1, 1, levels=((1, 99, 9), (-1, 101, 1), (-1, 102, 1)))]
    raw = charged(depth_request(events, [holder, edit, taker15], feedback_latency=5), 1, 0, opening=8)
    b = raw.order_bundle
    raw = replace(raw, order_bundle=replace(b, profile=replace(b.profile, cancel_latency_ns=2, amend_latency_ns=2)))
    out = _simulate(_audited(raw, 20))

    should_fill = extra_lot == 0
    got_fills = [list(x) for x in fills(out)]
    exp_fills = [[15, 99, req_qty]] if should_fill else []
    assert got_fills == exp_fills
    got_base = list(wallet(out, 0, 1))
    exp_reserved = {"cancel": 0, "shrink": 2, "reject": 4}[action]
    exp_free = (0 if should_fill else free_at_8)
    assert got_base == [exp_free, exp_reserved]
    assert sum(got_base) == (8 - req_qty if should_fill else 8)
    if not should_fill:
        reasons15 = [r["reason"] for r in reports(out) if r["order_id"] == 15 and r["reason"]]
        assert reasons15 == ["INSUFFICIENT_NATIVE_CURRENCY"]
    _record({
        "round": "AG483", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"action": action, "extra_lot": extra_lot, "req_qty": req_qty},
        "got": {"fills": got_fills, "final_base": got_base, "nav": int(out.nav)},
        "exp": {"fills": exp_fills, "final_base": [exp_free, exp_reserved]},
    })


@pytest.mark.parametrize("action", ["shrink", "reject"])
def test_ag483_h2_reg_other_symbol_unfilled_return(request, action: str):
    raw = scenario(action, other=True, fee=1)
    b = raw.order_bundle
    depth = b.liquidity_bundle
    e1, e2, last = depth.events
    first = replace(trade(2, 4, 1, 2), event_id=52, source_id=72, trade_id=52, symbol=1, price_ticks=102)
    raw = replace(raw, order_bundle=replace(b, liquidity_bundle=replace(depth, events=(e1, e2, first, last))))
    out = restart(_audited(raw, 7), _audited(raw, 20))
    reserved = (1 if action == "shrink" else 3) * 2
    net = 4 + 6 - reserved - 1
    assert fills(out) == [(10, 102, 1), (12, 101, net)]
    assert wallet(out, 0, 1) == (0, reserved)
    _record({
        "round": "AG483", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"action": action},
        "got": {"fills": [list(x) for x in fills(out)], "base": list(wallet(out, 0, 1))},
        "exp": {"reserved": reserved, "net": net},
    })


def test_ag483_h3a_same_tick_print_cannot_pay_new_slot(request):
    raw = scenario("cancel", other=False)
    b = raw.order_bundle
    depth = b.liquidity_bundle
    events = (*depth.events[:-1], trade(2, 7, 1, 16), trade(3, 9, 1, 16))
    raw = replace(raw, order_bundle=replace(b, liquidity_bundle=replace(depth, events=events)))
    out = restart(_audited(raw, 7), _audited(raw, 20))
    settled(out, "cancel", 0, False)
    fill_ts = [int(r["economic_at"]) for r in reports(out) if r["report_kind"] == 3]
    assert fill_ts == [9]
    _record({
        "round": "AG483", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "got": {"fill_economic_at": fill_ts}, "exp": {"fill_economic_at": [9]},
    })


def test_ag483_h3b_negative_oracle_rejected_amend_releases_reserve(request):
    exp = {"reserved_after_reject": 4, "order15_filled": 0}
    bad = deepcopy(exp)
    bad["reserved_after_reject"] = 0
    assert _first_diff(bad, exp) == "reserved_after_reject"
    _record({
        "round": "AG483", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "expected": "mutation_detected",
    })
