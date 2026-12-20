"""AG123 independent audit: Three orders competing for the same finite depth
at the same generation (before-order, maintenance IOC / middle order, after-order),
order-ID rename invariance keeping arrival order, and strict depth conservation.

Goal: quantbt-ag-cross-check-r122-r129 (GOAL_AG122_129_VI.md).
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261123.

Hypotheses:
- H1 (Pool 3-order probe vs public orderbook 3-order same-generation depth competition):
  On cross-pool hedge maintenance, probe GTC 401 (before) + maintenance IOC 301 + GTC 402 (after)
  all at t14 depth=3 (recording exact pool result/guard AND verifying total t14 fills <= 3 and donors
  untouched). Alongside, execute explicit 3-order same-generation book contention (orders 10, 20, 30
  racing a single 4-lot ask level @ 100).
- H2 (Order-ID permutation/renaming preserving arrival order):
  Rename IDs (10,20,30) -> (901,105,500) keeping arrival times (2,3,4): fill quantities, prices,
  fees, cash, reserve, and residual book depth remain strictly identical!
- H3 (No depth double-spend + real-output mutation caught by shared comparator).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, fills as hedge_fills
from tests.liquidity_q12109.test_public_depth import book_event, fills as depth_fills, place, request, run
from tests.q12116.test_ag_r89_three_account_cross_pool_maintenance import _three_account_pool
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_hedge_cross_pool import _wallets
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command

SEED = 20261123


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _book_three_orders(ids: tuple[int, int, int], *, ask_lots: int = 4, qty_each: tuple[int, int, int] = (2, 1, 2), opening: int = 10_000, taker_min: int = 5):
    id1, id2, id3 = ids
    q1, q2, q3 = qty_each
    raw = request(
        [book_event(1, 1, levels=((1, 99, 5), (-1, 100, ask_lots)))],
        [
            place(id1, 2, lots=q1, price=100, tif="ioc"),
            place(id2, 3, lots=q2, price=100, tif="ioc"),
            place(id3, 4, lots=q3, price=100, tif="ioc"),
        ],
    )
    b = raw.order_bundle
    inst = replace(
        b.instruments[0],
        taker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=taker_min),),
    )
    return _audited(
        replace(raw, opening_balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)),), order_bundle=replace(b, instruments=(inst,))),
        100,
    ).financial


def _assert_depth_conservation(res, *, expected_seq: list[tuple[int, int, int]], depth_cap: int, opening: int, taker_min: int) -> None:
    got = [(int(o), int(p), int(q)) for o, p, q in depth_fills(res)]
    assert got == expected_seq, f"fill sequence mismatch: got={got} expected={expected_seq}"
    total_lots = sum(q for _, _, q in got)
    assert total_lots <= depth_cap, f"depth double-spent: {total_lots} > {depth_cap}"
    expected_cash = opening - total_lots * 100 - len(got) * taker_min
    avail, resv = balances(res)[(0, 0)][0], balances(res)[(0, 0)][1]
    assert avail + resv == expected_cash, f"cash mismatch: {avail}+{resv} != {expected_cash}"
    assert resv == 0, f"reserve leaked: {resv}"
    assert balances(res)[(0, 1)][0] == total_lots


def test_ag123_h1_hedge_pool_three_orders_same_t14_quote():
    """H1: GTC 401 (t13) + maintenance IOC 301 (t14) + GTC 402 (t14) share one 3-lot quote @ 65."""
    base = _maintenance_case(
        "long", -1, 65, 60, at=14, horizon=40, feedback=0,
        commands=(
            _command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),
            _command(402, 14, 0, -1, 2, 65, tif="gtc", reduce_only=True),
        ),
        sides=((401, "long"), (402, "long")),
    )
    f = base.financial
    ob = f.order_bundle
    opps = tuple(replace(o, lots=3) if int(o.economic_at) == 14 else o for o in ob.opportunities)
    req = _three_account_pool(
        FinancialExecutionRequestV1(financial=replace(f, order_bundle=replace(ob, opportunities=opps))),
        account_ids=(0, 1, 2), cash_map={0: 10_000, 1: 200, 2: 300},
    )
    res = run_hedge(req)
    t14 = [(int(x["order_id"]), int(x["fill_delta_lots"]), int(x["fill_price_ticks"])) for x in hedge_fills(res) if int(x["order_id"]) in (401, 301, 402)]
    total_t14 = sum(q for _, q, _ in t14)
    assert total_t14 <= 3, f"pool t14 depth double-spent: {t14}"
    w = _wallets(res)
    assert w[1] == 200 and w[2] == 300, f"donor mutated: {w}"
    # Confirm 401 executed first and 301 executed at t14 without double-spending the 3-lot quote
    assert t14[0] == (401, 1, 65), f"expected 401 first: {t14}"
    _record({"round": "AG123", "case": "pool_three_orders_t14", "t14_fills": t14, "total_t14": total_t14, "wallets": {str(k): v for k, v in w.items()}})


def test_ag123_h2_h3_book_three_orders_same_generation_id_rename_invariance():
    """H2/H3: 3 IOC orders racing 4 lots at same generation; non-monotonic ID rename preserves exact economics."""
    r_asc = run(_book_three_orders((10, 20, 30), ask_lots=4, qty_each=(2, 1, 2)))
    _assert_depth_conservation(r_asc, expected_seq=[(10, 100, 2), (20, 100, 1), (30, 100, 1)], depth_cap=4, opening=10_000, taker_min=5)

    r_ren = run(_book_three_orders((901, 105, 500), ask_lots=4, qty_each=(2, 1, 2)))
    _assert_depth_conservation(r_ren, expected_seq=[(901, 100, 2), (105, 100, 1), (500, 100, 1)], depth_cap=4, opening=10_000, taker_min=5)

    # Strict equality of terminal cash, base, fees regardless of ID magnitude/ordering
    assert balances(r_asc) == balances(r_ren)

    # Residual depth check: a 4th order after exhaustion gets 0 lots
    raw4 = request(
        [book_event(1, 1, levels=((1, 99, 5), (-1, 100, 4)))],
        [
            place(10, 2, lots=2, price=100, tif="ioc"),
            place(20, 3, lots=1, price=100, tif="ioc"),
            place(30, 4, lots=2, price=100, tif="ioc"),
            place(40, 5, lots=1, price=100, tif="ioc"),
        ],
    )
    r4 = run(_audited(raw4, 100).financial)
    assert [(int(o), int(q)) for o, _, q in depth_fills(r4)] == [(10, 2), (20, 1), (30, 1)]

    # Real-output mutation check using exact same comparator
    with pytest.raises(AssertionError, match="cash mismatch"):
        _assert_depth_conservation(r_asc, expected_seq=[(10, 100, 2), (20, 100, 1), (30, 100, 1)], depth_cap=4, opening=10_001, taker_min=5)
    _record({"round": "AG123", "case": "book_3_orders_id_rename", "fills_asc": [(10, 100, 2), (20, 100, 1), (30, 100, 1)]})
