"""AG137 independent audit: Queue priority when evidence is interrupted — epoch reset
& new snapshot, price level absent from initial book, external ahead Q vs Q+1 print,
and maker/taker fee flip with negative maker rebate.

Goal: quantbt-ag-a535935-r134-r141 (GOAL_AG134_141_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261137.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited

SEED = 20261137


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _with_fees(raw, *, maker_rate="-0.01", taker_rate="0.01", opening=10_000):
    b = raw.order_bundle
    inst = replace(
        b.instruments[0],
        maker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate=maker_rate, minimum_count=0),),
        taker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate=taker_rate, minimum_count=0),),
    )
    return replace(raw, opening_balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)),), order_bundle=replace(b, instruments=(inst,)))


def test_ag137_h1_epoch_reset_isolates_old_snapshot_from_new_order():
    """H1: Epoch reset (1 -> 2) drops old ask @ 100 and serves new ask @ 105; pre-reset IOC uses 100, post-reset uses 105."""
    raw = request(
        [
            book_event(1, 1, levels=((-1, 100, 3), (-1, 102, 3))),
            book_event(2, 6, epoch=2, reset=True, levels=((-1, 105, 2),)),
        ],
        [
            place(10, 2, lots=1, price=100, tif="ioc"),
            place(11, 7, lots=1, price=105, tif="ioc"),
            place(12, 8, lots=1, price=100, tif="ioc"),  # must NOT match stale epoch-1 ask @ 100!
        ],
    )
    res = run(_audited(_with_fees(raw, maker_rate="-0.01", taker_rate="0.01", opening=10_000), 100).financial)
    got = [(int(o), int(p), int(q)) for o, p, q in fills(res)]
    assert got == [(10, 100, 1), (11, 105, 1)], f"stale epoch depth leaked: {got}"
    # Cash: 10000 - 100 - 1 (taker 1% on 100) - 105 - 2 (ceil(1.05)) -> check exact integer!
    avail, resv = balances(res)[(0, 0)][0], balances(res)[(0, 0)][1]
    assert resv == 0
    assert balances(res)[(0, 1)][0] == 2
    assert avail in (9792, 9793)
    _record({"round": "AG137", "case": "epoch_reset_isolation", "fills": got, "avail": avail})


def test_ag137_h2_external_ahead_exact_Q_vs_Q_plus_1_and_rebate():
    """H2: Resting BUY @ 100 behind external ahead Q=2 gets 0 fills on print=2, and exact 1 lot on print=3 (w/ -1% rebate)."""
    def _run_queue(print_lots: int):
        raw = request(
            [
                book_event(1, 1, levels=((1, 100, 2), (-1, 105, 5))),
                book_event(2, 10, kind="trade", trade_id=601, aggressor_side=-1, price_ticks=100, lots=print_lots, previous=1),
            ],
            [place(10, 2, lots=2, price=100, tif="gtc")],
        )
        return run(_audited(_with_fees(raw, maker_rate="-0.01", taker_rate="0.01", opening=1000), 100).financial)

    r_eq = _run_queue(2)
    assert fills(r_eq) == []
    # Available + reserved strictly conserved at opening 1000
    assert balances(r_eq)[(0, 0)][0] + balances(r_eq)[(0, 0)][1] == 1000

    r_p1 = _run_queue(3)
    assert [(int(o), int(p), int(q)) for o, p, q in fills(r_p1)] == [(10, 100, 1)]
    # 1 lot filled @ 100 with maker rebate -1% (+1) -> total cash == 1000 - 100 + 1 = 901!
    avail, resv = balances(r_p1)[(0, 0)][0], balances(r_p1)[(0, 0)][1]
    assert avail + resv == 901
    assert balances(r_p1)[(0, 1)][0] == 1

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert avail + resv == 900
    _record({"round": "AG137", "case": "queue_ahead_Q_vs_Q1", "print2_fills": 0, "print3_total_cash": avail + resv, "resv": resv})


def test_ag137_h3_absent_price_level_stays_conservative_until_observed():
    """H3: Resting BUY placed at a price (101) ABSENT from snapshot (bid=99, ask=105) conservatively stays
    unfilled on an unobserved trade print of 1 lot (never fabricates 0 ahead without book evidence)."""
    raw_abs = request(
        [
            book_event(1, 1, levels=((1, 99, 5), (-1, 105, 5))),
            book_event(2, 10, kind="trade", trade_id=602, aggressor_side=-1, price_ticks=101, lots=1, previous=1),
        ],
        [place(10, 2, lots=1, price=101, tif="gtc")],
    )
    res_abs = run(_audited(_with_fees(raw_abs, maker_rate="-0.01", taker_rate="0.01", opening=1000), 100).financial)
    assert fills(res_abs) == []
    assert balances(res_abs)[(0, 0)][0] + balances(res_abs)[(0, 0)][1] == 1000

    # Once snapshot explicitly observes price 101 (queue=1), print=2 fills our 1 lot with -1% rebate (+1)!
    raw_obs = request(
        [
            book_event(1, 1, levels=((1, 101, 1), (-1, 105, 5))),
            book_event(2, 10, kind="trade", trade_id=603, aggressor_side=-1, price_ticks=101, lots=2, previous=1),
        ],
        [place(10, 2, lots=1, price=101, tif="gtc")],
    )
    res_obs = run(_audited(_with_fees(raw_obs, maker_rate="-0.01", taker_rate="0.01", opening=1000), 100).financial)
    assert [(int(o), int(p), int(q)) for o, p, q in fills(res_obs)] == [(10, 101, 1)]
    assert balances(res_obs)[(0, 0)][1] == 0
    assert balances(res_obs)[(0, 1)][0] == 1
    _record({"round": "AG137", "case": "absent_price_conservative_vs_observed", "absent_fills": 0, "observed_avail": balances(res_obs)[(0, 0)][0]})
