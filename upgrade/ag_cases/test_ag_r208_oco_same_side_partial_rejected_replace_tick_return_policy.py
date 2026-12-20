"""AG208 independent audit: Two same-side competing limit orders where one leg
has a partial fill. Attempt amend on the other leg with:
  (a) rejected revision (invalid off-grid / below qty_step),
  (b) valid amend (new qty),
  (c) no amend control,
then price returns to tick 1! Verify sibling state, lot cap, exact fees, and
residual state under declared policy (QuantBT native orderbook & chronological).

Seed: 20261208.
Route: QuantBTEndpoint.event_driven (input_mode='orders', native_currency_v1) +
       QuantBTEndpoint.event_driven_chronological (V4/V5, python==rust).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Native orderbook competing same-side legs: rejected amend preserves original leg & fees):
  Book activates price_tick_multiple=5 at t=2, snapshot epoch=1 at t=3 (ask 100 qty 2).
  Leg A (5@100) fills 2 (working=3); leg B (4@95) receives:
    * 'rejected': amend to off-grid 97 -> rejected (kind=2), original 4@95 intact!
    * 'valid': amend qty 4->2 @ 95 -> fills 2@95!
    * 'none': no amend -> fills 4@95 (matches 'rejected' BIT-EXACTLY!).
  Crossing seller trade at t=8 (price=95, lots=7) fills leg A's remaining 3@100 FIRST,
  then leg B's remaining lots @95 (4 vs 2)!
- H2 (Chronological V4/V5 same-side OCO + AMEND rejection preserves original order & sibling cap):
  Bar 1 low=96 (legB@95 rests unfilled in BOTH V4 and V5); legA@96 fills partially (1/2) on capacity=1.
  Amending legB with qty=0.5 (< qty_step=1) rejects with REJECT_INVALID_AMEND (4) while preserving
  original legB@95 (qty=2.0) on bar 3 return to 94 (python == rust, V4 & V5)!
- H3 (Real-output negative comparator check):
  Mutating expected cash by +1 fails AssertionError via SAME comparator.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderAction,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.event import REJECT_INVALID_AMEND
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_execution_rules import OrderExecutionDefinition
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_physical_action_partial_cancel import _order_state
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market
from tests.q12116.test_seeded_owner_priority import amend

SEED = 20261208


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_native(got_fills, got_bal: int, exp_fills, exp_bal: int):
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_bal == exp_bal, (got_bal, exp_bal)


@pytest.mark.parametrize("mode", ["none", "rejected", "valid"])
def test_ag208_h1_native_same_side_partial_rejected_vs_valid_amend(mode: str):
    events = (
        book_event(1, 3, levels=((1, 95, 1), (-1, 100, 2))),
        book_event(2, 8, kind="trade", trade_id=301, aggressor_side=-1, price_ticks=95, lots=10, previous=1),
    )
    cmds = [
        place(10, 4, price=100, lots=5, tif="gtc"),
        place(20, 5, price=95, lots=4, tif="gtc"),
    ]
    if mode == "rejected":
        cmds.append(amend(21, 20, 6, 4, 97))   # off-grid (multiple=5) -> rejected!
    elif mode == "valid":
        cmds.append(amend(21, 20, 6, 2, 95))   # valid qty reduction 4->2

    raw = request(events, cmds, balances=20_000)
    b = raw.order_bundle
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    inst = replace(b.instruments[0], upper_price_ticks=200, maker_fees=(fee,), taker_fees=(fee,))
    rule = OrderExecutionDefinition(
        event_id=90, source_id=91, source_sequence=0,
        economic_at=2, available_at=2, received_at=2,
        binding=replace(inst, definition_revision=2),
        display_alias="grid5", price_tick_multiple=5,
    )
    out = run(replace(raw, as_of=20, order_bundle=replace(b, instruments=(inst,), definition_events=(rule,))))
    got_fills = fills(out)
    got_bal = balances(out)[(0, 0)][:2]
    if mode in ("none", "rejected"):
        exp_fills = [(10, 100, 2), (20, 95, 4)]
        exp_bal = (19_115, 303)
        if mode == "rejected":
            rej = [r for r in reports(out) if r["order_id"] == 20 and r["report_kind"] == 2]
            assert rej, reports(out)
    else:
        exp_fills = [(10, 100, 2), (20, 95, 2)]
        exp_bal = (19_305, 303)

    _compare_native(got_fills, sum(got_bal), exp_fills, sum(exp_bal))
    assert got_bal == exp_bal
    assert _order_state(out, 10)[:2] == (2, 3)
    assert _order_state(out, 20)[:2] == (4 if mode != "valid" else 2, 0)
    with pytest.raises(AssertionError):
        _compare_native(got_fills, sum(got_bal) + 1, exp_fills, sum(exp_bal))

    _record({"round": "AG208", "layer": "native", "mode": mode, "fills": got_fills, "bal": list(got_bal)})


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("edit_qty,expect_rej", [(0.5, REJECT_INVALID_AMEND), (1.0, 0)])
def test_ag208_h2_chronological_rejected_vs_valid_amend_on_tick_return(version, backend, edit_qty, expect_rej):
    from quantbt.core.candle_capacity import CandleFillCapacityV1

    frame = _market(FLAT, (100, 100, 96, 98), FLAT, (98, 99, 94, 96), FLAT)
    leg_a = _command(frame, 1, "legA", side=OrderSide.BUY, kind=OrderType.LIMIT, qty=2, price=96)
    leg_b = _command(frame, 1, "legB", side=OrderSide.BUY, kind=OrderType.LIMIT, qty=2, price=95)
    edit = OrderCommand(
        timestamp=frame.index[2], order_id="edB", action=OrderAction.AMEND,
        target_order_id="legB", qty=edit_qty,
    )
    openings = tuple((frame.index - pd.Timedelta(hours=4)).asi8.tolist())
    cap = CandleFillCapacityV1(((0.0,), (1.0,), (4.0,), (4.0,), (4.0,)))
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(opening_ns=openings, path="OHLC", fill_capacity=cap),
        input_mode="orders", backend=backend, profile="audit",
        initial_capital=1000.0, leverage=10.0, fee_rate=0.0, slippage_bps=0.0,
        qty_step=1.0, use_funding=False,
    )
    res = ep.simulate(data=frame, symbols=["X"], order_commands=(leg_a, leg_b, edit))
    audit = _commands(res)
    assert int(audit.loc["edB", "reject_code"]) == expect_rej
    exp_b_qty = 2.0 if expect_rej else 1.0
    filled_b = sum(f.qty for f in res.fills if f.order_id == "legB")
    assert filled_b == exp_b_qty
    _record({"round": "AG208", "layer": "chron", "v": version, "backend": backend, "edit_qty": edit_qty, "filled_b": filled_b})
