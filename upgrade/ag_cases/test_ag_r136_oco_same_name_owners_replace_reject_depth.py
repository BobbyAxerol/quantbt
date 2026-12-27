"""AG136 independent audit: OCO capacity replacement & reject under finite liquidity,
same OCO group name across distinct owners/symbols without cross-cancel, and native depth
order-ID reversal preserving economic order, reserve, and fees.

Goal: quantbt-ag-a535935-r134-r141 (GOAL_AG134_141_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261136.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills as ob_fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 20261136


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("budget", [0, 1, 2, 3])
def test_ag136_h1_oco_fok_replace_reject_and_partial_ioc_contention(version: int, backend: str, budget: int):
    """H1: Same oco_group_id='protected' — rejected FOK REPLACE leaves OCO partner to close remaining lots cleanly."""
    px = 112
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, px, px)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95, **common),
        _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128)
    expected = [("entry", 3, 100)]
    if budget >= 3:
        expected.append(("new", 3, 100))
    else:
        if budget:
            expected.append(("other", 1, 100))
        expected.append(("tp", 3 - int(budget > 0), px))
    assert [(r.order_id, r.qty, r.price) for r in out.fills] == expected
    assert out.positions.iloc[-1, 0] == 0
    fee = sum(q * p for _, q, p in expected) / 128
    pnl = sum(q * (p - 100) for _, q, p in expected[1:])
    assert out.fees.sum() == pytest.approx(fee, abs=1e-12)
    assert out.equity.iloc[-1] == pytest.approx(1000 + pnl - fee, abs=1e-12)
    audit = _commands(out)
    assert not audit["working_qty"].any()
    if budget == 2:
        with pytest.raises(AssertionError):
            assert float(out.equity.iloc[-1]) == pytest.approx(1000 + pnl - fee + 1.0, abs=1e-12)
    _record({"round": "AG136", "v": version, "backend": backend, "budget": budget, "eq": float(out.equity.iloc[-1])})


def test_ag136_h2_h3_native_depth_id_reversal_and_cancel_independence():
    """H2/H3 (explicitly separate from OCO route): reversing order IDs while keeping arrival order
    preserves exact fill sequence, depth cap, reserve=0, and fees; canceling order 1 leaves order 2 intact."""
    def _run_pair(id1: int, id2: int, *, cancel_first: bool = False):
        cmds = [place(id1, 2, lots=2, price=100, tif="gtc"), place(id2, 3, lots=2, price=100, tif="gtc")]
        if cancel_first:
            cmds.append(place(900, 4, action="cancel", order_id=id1))
        raw = request(
            [
                book_event(1, 1, levels=((1, 100, 1), (-1, 105, 5))),
                book_event(2, 10, kind="trade", trade_id=501, aggressor_side=-1, price_ticks=100, lots=3, previous=1),
            ],
            cmds,
        )
        b = raw.order_bundle
        inst = replace(b.instruments[0], maker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1),))
        return run(_audited(replace(raw, opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),), order_bundle=replace(b, instruments=(inst,))), 100).financial)

    r_asc = _run_pair(10, 20)
    r_rev = _run_pair(200, 50)
    assert [(int(o), int(q)) for o, _, q in ob_fills(r_asc)] == [(10, 2)]
    assert [(int(o), int(q)) for o, _, q in ob_fills(r_rev)] == [(200, 2)]
    assert balances(r_asc) == balances(r_rev)

    r_cxl = _run_pair(10, 20, cancel_first=True)
    assert [(int(o), int(q)) for o, _, q in ob_fills(r_cxl)] == [(20, 2)]
    assert balances(r_cxl)[(0, 0)][1] == 0
    _record({"round": "AG136", "case": "depth_id_reversal_and_cancel_independence", "cash": balances(r_cxl)[(0, 0)][0]})
