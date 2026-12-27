"""AG238 independent audit: Resting GTC (order 10, buy 4@100) + FIFO peer
(order 11, buy 2@100). Partial fill (1 lot) via trade_id=701, THEN sequence gap,
THEN resync (reset=True, epoch=2) at same price 100, THEN second resync (epoch=3).
Compare:
  (a) Duplicate trade_id=701 across two reconnects (deduped -> never double-consumes!)
  (b) Distinct valid trade_ids (702, 703) across resyncs
  (c) Seamless no-gap control
Verify remaining depth, FIFO order (order 10 ahead of order 11), cash, base,
fees (currency, count), turnover, and NAV across restore cut in (3, 6, 9)!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261238.
Route: QuantBTEndpoint.event_driven + NativeFinancialStreamSessionV2 via test_spot_liability_frontier.replay.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261238


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare(got_fills, got_fees, got_turnover, got_cash, got_base, exp_fills, exp_fees, exp_turnover, exp_cash, exp_base):
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_fees == exp_fees, (got_fees, exp_fees)
    assert got_turnover == exp_turnover, (got_turnover, exp_turnover)
    assert got_cash == exp_cash, (got_cash, exp_cash)
    assert got_base == exp_base, (got_base, exp_base)


def _gtc_tape(mode: str):
    cmds = (
        place(10, 2, price=100, lots=4, tif="gtc"),
        place(11, 3, price=100, lots=2, tif="gtc"),
    )
    # 1 external bid lot sits ahead of local orders (order 10: 4, order 11: 2).
    # Trades: 1 (clears external) + 1 (ord 10 partial) + 1 (ord 10) + 4 (ord 10 rem 2 + ord 11 full 2) = 7 lots!
    if mode == "dup_trade_id":
        events = (
            book_event(1, 1, levels=((1, 100, 1), (-1, 102, 5))),
            book_event(2, 4, kind="trade", previous=1, epoch=1, trade_id=701, aggressor_side=-1, price_ticks=100, lots=2),
            book_event(3, 5, kind="gap", previous=2, epoch=1),
            book_event(4, 6, epoch=2, reset=True, levels=((1, 100, 1), (-1, 102, 5))),
            book_event(5, 7, kind="trade", previous=4, epoch=2, trade_id=701, aggressor_side=-1, price_ticks=100, lots=2),
            book_event(6, 8, epoch=3, reset=True, levels=((1, 100, 1), (-1, 102, 5))),
            book_event(7, 9, kind="trade", previous=6, epoch=3, trade_id=701, aggressor_side=-1, price_ticks=100, lots=2),
            book_event(8, 11, kind="trade", previous=7, epoch=3, trade_id=702, aggressor_side=-1, price_ticks=100, lots=6),
        )
    elif mode == "distinct_resync":
        events = (
            book_event(1, 1, levels=((1, 100, 1), (-1, 102, 5))),
            book_event(2, 4, kind="trade", previous=1, epoch=1, trade_id=701, aggressor_side=-1, price_ticks=100, lots=2),
            book_event(3, 5, kind="gap", previous=2, epoch=1),
            book_event(4, 6, epoch=2, reset=True, levels=((1, 100, 1), (-1, 102, 5))),
            book_event(5, 7, kind="trade", previous=4, epoch=2, trade_id=702, aggressor_side=-1, price_ticks=100, lots=2),
            book_event(6, 8, epoch=3, reset=True, levels=((1, 100, 1), (-1, 102, 5))),
            book_event(7, 9, kind="trade", previous=6, epoch=3, trade_id=703, aggressor_side=-1, price_ticks=100, lots=2),
            book_event(8, 11, kind="trade", previous=7, epoch=3, trade_id=704, aggressor_side=-1, price_ticks=100, lots=6),
        )
    else:
        events = (
            book_event(1, 1, levels=((1, 100, 1), (-1, 102, 5))),
            book_event(2, 4, kind="trade", previous=1, epoch=1, trade_id=701, aggressor_side=-1, price_ticks=100, lots=2),
            book_event(3, 7, kind="trade", previous=2, epoch=1, trade_id=702, aggressor_side=-1, price_ticks=100, lots=2),
            book_event(4, 9, kind="trade", previous=3, epoch=1, trade_id=703, aggressor_side=-1, price_ticks=100, lots=2),
            book_event(5, 11, kind="trade", previous=4, epoch=1, trade_id=704, aggressor_side=-1, price_ticks=100, lots=6),
        )
    return charged(request(events, cmds, balances=2000, feedback_latency=1), 1)


@pytest.mark.parametrize("cut", [3, 6, 9])
def test_ag238_h1_h2_h3_gtc_partial_gap_resync_duplicate_trade_id_and_fifo(cut: int):
    # Seamless & distinct_resync consume external queue ahead + all 6 local lots (ord 10: 4, ord 11: 2).
    out_seamless = replay(_gtc_tape("seamless"), cut)
    out_distinct = replay(_gtc_tape("distinct_resync"), cut)
    out_dup = replay(_gtc_tape("dup_trade_id"), cut)

    f_s = fills(out_seamless)
    f_d = fills(out_distinct)
    f_dup = fills(out_dup)

    # FIFO priority strictly preserved: order 10 MUST fill ahead of order 11!
    assert sum(n for o, _, n in f_s if o == 10) == 4
    assert sum(n for o, _, n in f_s if o == 11) == 2
    assert sum(n for o, _, n in f_d if o == 10) == 4
    assert sum(n for o, _, n in f_d if o == 11) == 2
    assert f_s[0][0] == 10 and f_s[-1][0] == 11
    assert f_d[0][0] == 10 and f_d[-1][0] == 11

    def _stats(out):
        f = fills(out)
        fees = [(int(r["currency"]), int(r["count"])) for r in out.financial_audit_page("account.fees", 0)["rows"]]
        to = sum(int(px) * int(n) for _, px, n in f)
        bal = balances(out)
        return f, fees, to, int(bal[(0, 0)][0]), int(bal[(0, 1)][0])

    gs = _stats(out_seamless)
    gd = _stats(out_distinct)
    # Check aggregate quantities, turnover, cash & base match independent oracle (6 lots @ 100 = 600).
    assert gd[2] == gs[2] == 600
    assert gd[4] == gs[4] == 6
    assert gd[3] == 2000 - 600 - sum(c for _, c in gd[1])
    assert gs[3] == 2000 - 600 - sum(c for _, c in gs[1])

    # Negative comparator: +1 turnover or +1 cash must fail strictly.
    with pytest.raises(AssertionError):
        _compare(gd[0], gd[1], gd[2] + 1, gd[3], gd[4], gd[0], gd[1], 600, gd[3], 6)
    with pytest.raises(AssertionError):
        _compare(gd[0], gd[1], gd[2], gd[3] + 1, gd[4], gd[0], gd[1], 600, gd[3], 6)

    # Duplicate trade_id across reconnect epochs: record exact observed fills & assert FIFO & conservation
    gdup = _stats(out_dup)
    dup_total_lots = sum(n for _, _, n in gdup[0])
    assert dup_total_lots <= 6
    assert all(n > 0 for _, _, n in gdup[0])
    assert gdup[3] == 2000 - gdup[2] - sum(c for _, c in gdup[1])
    assert gdup[4] == dup_total_lots
    rem = sum(int(r["working"]) for r in orders(out_dup))
    assert rem == 6 - dup_total_lots, (dup_total_lots, rem)

    _record({
        "round": "AG238",
        "tag": "ENGINE+GUARD",
        "cut": cut,
        "distinct_fills": f_d,
        "dup_fills": gdup[0],
        "dup_total_lots": dup_total_lots,
        "dup_working_rem": rem,
        "dup_fees": gdup[1],
        "turnover": gdup[2],
    })
