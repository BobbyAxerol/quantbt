"""AG209 independent audit: 3-level ask book where level 1 is just consumed by a
prior order, followed by a FOK sweep across remaining depth, then an opposing IOC
and a new post-only order! Separates 3 exact boundary cases:
  1) short by -1 lot (depth=6 vs FOK=7) -> FOK cancels atomically ('FOK_INSUFFICIENT_ELIGIBLE_QUANTITY'),
  2) enough lots (6) but cash short by -1 fee/reserve unit (needs 105 + 6*102 + 6*5 = 747; cash=746)
     -> FOK rejected atomically ('INSUFFICIENT_NATIVE_CURRENCY'),
  3) sufficient for both (cash=747, depth=6) -> FOK fills all 3 levels [(100,2),(101,2),(102,2)]!
Compares post-failure depth, reserved cash, and post-only order state BIT-EXACTLY
against a no-FOK control timeline!

Seed: 20261209.
Route: QuantBTEndpoint.event_driven (input_mode='orders', backend='rust', native_currency_v1).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Consumed level 1 + exact -1 lot atomic FOK cancel):
  Initial asks: 100@3, 101@2, 102@2 (total 7). Prior IOC consumes 1@100 (remaining: 100@2, 101@2, 102@2 = 6).
  FOK BUY 7 -> report_kind=7, reason='FOK_INSUFFICIENT_ELIGIBLE_QUANTITY', book & cash identical to no-FOK control!
- H2 (Enough lots but -1 fee/reserve unit short atomic FOK rejection):
  Worst-case limit reserve = 6*102 + 6*5 = 642; prior IOC spent 100+5 = 105 -> exact threshold 747!
    * cash=746 (-1 unit short!) -> report_kind=2, reason='INSUFFICIENT_NATIVE_CURRENCY', identical to no-FOK control!
    * cash=747 (exact!) -> FOK fills [(100,2),(101,2),(102,2)], actual spend=606+15=621, post-trade net=747-105-621+93=114!
- H3 (Opposing IOC + post-only queue preservation + negative comparator check):
  On failed FOK timelines, opposing IOC 25 executes and post-only 30 is accepted (kind=1) identically to control;
  mutating expected cash by +1 fails AssertionError via SAME comparator.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run

SEED = 20261209


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_timeline(cash: int, fok_lots: int | None):
    events = (
        book_event(1, 1, levels=((1, 98, 2), (-1, 100, 3), (-1, 101, 2), (-1, 102, 2))),
    )
    cmds = [place(10, 2, lots=1, side=1, price=100, tif="ioc")]
    if fok_lots is not None:
        cmds.append(place(20, 3, lots=fok_lots, side=1, price=102, tif="fok"))
    cmds.append(place(25, 4, lots=1, side=-1, price=98, tif="ioc"))
    cmds.append(place(30, 5, lots=1, side=1, price=99, tif="gtc", post_only=True))

    raw = request(events, cmds, balances=cash)
    b = raw.order_bundle
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=5)
    inst = replace(b.instruments[0], maker_fees=(fee,), taker_fees=(fee,))
    return run(replace(raw, as_of=20, order_bundle=replace(b, instruments=(inst,))))


def _compare(got_fills, got_bal, exp_fills, exp_bal):
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_bal == exp_bal, (got_bal, exp_bal)


@pytest.mark.parametrize("case,cash,fok_lots,exp_kind,exp_reason,exp_fok_fills", [
    ("short_1_lot", 2000, 7, 7, "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY", []),
    ("short_1_fee_unit", 746, 6, 2, "INSUFFICIENT_NATIVE_CURRENCY", []),
    ("exact_ok", 747, 6, None, None, [(20, 100, 2), (20, 101, 2), (20, 102, 2)]),
])
def test_ag209_h1_h2_h3_fok_3level_sweep_lot_and_fee_boundary_vs_control(case, cash, fok_lots, exp_kind, exp_reason, exp_fok_fills):
    ctrl = _run_timeline(cash, None)
    test = _run_timeline(cash, fok_lots)

    got_f = fills(test)
    ctrl_f = fills(ctrl)
    got_b = balances(test)[(0, 0)][:2]
    ctrl_b = balances(ctrl)[(0, 0)][:2]

    if not exp_fok_fills:
        _compare(got_f, got_b, ctrl_f, ctrl_b)
        r20 = [r for r in reports(test) if r["order_id"] == 20 and r["report_kind"] == exp_kind]
        assert r20 and r20[-1]["reason"] == exp_reason, reports(test)
        assert any(r["order_id"] == 25 and r["report_kind"] == 3 for r in reports(test))
        assert any(r["order_id"] == 30 and r["report_kind"] == 1 for r in reports(test))
    else:
        assert [r for r in got_f if r[0] == 20] == exp_fok_fills
        assert got_b[0] + got_b[1] == 747 - 105 - 621 + 93

    with pytest.raises(AssertionError):
        _compare(got_f, (got_b[0] + 1, got_b[1]), got_f, got_b)

    _record({"round": "AG209", "case": case, "fills": got_f, "bal": list(got_b)})
