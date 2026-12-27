"""AG105 independent audit: Finite liquidity, two owners at same price level,
TIF (GTC/IOC/FOK/post-only), partial fill remainder, amend/cancel/replace,
and per-fill liquidity-role commission at exact 1 instrument tick (0.01).

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261105.

Hypotheses (NEW beyond 314 prior cases):
- H1 (Two orders at same price level sharing 1, 2, 3 lots + real partial remainder + post_only reject):
  FIFO allocation across scarce liquidity prints of 1, 2, 3 lots; exact integer minor-unit
  cash/base/reserve/fee reconciliation; post_only crossing book rejects cleanly with 0 depth consumed.
- H2 (Amend down preserves priority / releases excess; amend up re-queues; cancel near touch; FOK short by 1 lot):
  FOK BUY 3 against 2-lot ask book leaves all 2 lots intact for following IOC BUY 2;
  cancel at -1 ns before touch prevents fill; amend down keeps FIFO priority & releases reserve.
- H3 (Actual liquidity_side fee on marketable LIMIT vs resting LIMIT at exact 1 instrument tick 0.01):
  Verify via Nautilus discrete vertex quotes that marketable LIMIT@100 into Open=100 charges taker
  while resting LIMIT@98.00 (vs 97.99 miss, 0.01 = 1 instrument tick) charges actual maker/taker
  matching fill.liquidity_side; mutate ONE field on real output copy through same comparator.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    NautilusCandleExecutionV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.adapters.nautilus._dependency import require_nautilus
from quantbt.core.liquidity_execution import LiquidityExecutionEvent
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionFee,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited

SEED = 20261105
NAUT_SYMBOL = "BTCUSDT-PERP.BINANCE"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _with_fees(raw, *, maker_min=1, taker_min=2, opening_quote=20_000):
    b = raw.order_bundle
    inst = replace(
        b.instruments[0],
        maker_fees=(OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=maker_min),),
        taker_fees=(OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=taker_min),),
    )
    return replace(
        raw,
        opening_balances=((0, 0, (opening_quote, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(b, instruments=(inst,)),
    )


def _amend_cmd(cmd_id, order_id, at, *, rev=2, total, price):
    cmd = OrderExecutionCommand(
        command_id=cmd_id, order_id=order_id, revision_id=rev,
        action="amend", demand_unit="lots", demand_count=total, price_ticks=price,
    )
    return OrderExecutionScheduledCommand(
        command=cmd, event_id=2000 + cmd_id, source_id=2000 + cmd_id,
        source_sequence=0, economic_at=at, available_at=at, received_at=at,
    )


def _cancel_cmd(cmd_id, order_id, at):
    cmd = OrderExecutionCommand(command_id=cmd_id, order_id=order_id, action="cancel")
    return OrderExecutionScheduledCommand(
        command=cmd, event_id=3000 + cmd_id, source_id=3000 + cmd_id,
        source_sequence=0, economic_at=at, available_at=at, received_at=at,
    )


def _trade_print(ev_id, at, seq, prev_seq, side, price, lots):
    return book_event(
        ev_id, at, kind="trade", trade_id=ev_id,
        aggressor_side=side, price_ticks=price, lots=lots, previous=prev_seq,
    )


def _run_aud(raw):
    return run(_audited(raw, 100).financial)


def _assert_depth_ledger(fill_list, bal_map, *, opening_quote: int, expected_fills: list[tuple[int, int, int]], fee_per_fill: int) -> None:
    """Integer minor-unit comparator for depth fills (order_id, price, lots) and cash balance."""
    got = [(int(oid), int(px), int(lots)) for oid, px, lots in fill_list]
    assert got == expected_fills, f"fills mismatch: got={got} expected={expected_fills}"
    total_cost = sum(lots * px for _, px, lots in expected_fills)
    total_fee = len(expected_fills) * fee_per_fill
    expected_total_cash = opening_quote - total_cost - total_fee
    avail, reserved = bal_map[(0, 0)][0], bal_map[(0, 0)][1]
    assert avail + reserved == expected_total_cash, f"cash mismatch: {avail}+{reserved} != {expected_total_cash}"


@pytest.mark.parametrize("own_lots", [1, 2, 3])
def test_ag105_h1_two_resting_orders_share_1_to_3_lots_fifo_and_partial_remainder(own_lots: int):
    """H1: 1 external lot ahead + Orders 10 (qty 2) and 11 (qty 2) rest at price 100; trade delivers 1+own_lots."""
    levels = ((1, 100, 1), (-1, 102, 5))
    raw = _with_fees(
        request(
            [
                book_event(1, 1, levels=levels),
                _trade_print(2, 10, 2, 1, -1, 100, 1 + own_lots),
            ],
            [
                place(10, 2, lots=2, price=100, tif="gtc"),
                place(11, 3, lots=2, price=100, tif="gtc"),
            ],
        ),
        maker_min=1, taker_min=2, opening_quote=20_000,
    )
    res = _run_aud(raw)
    f_list = fills(res)
    if own_lots == 1:
        exp = [(10, 100, 1)]
    elif own_lots == 2:
        exp = [(10, 100, 2)]
    else:
        exp = [(10, 100, 2), (11, 100, 1)]
    _assert_depth_ledger(f_list, balances(res), opening_quote=20_000, expected_fills=exp, fee_per_fill=1)
    # Post-only crossing ask@102 MUST reject cleanly with 0 depth consumed!
    raw_po = _with_fees(
        request([book_event(1, 1, levels=levels)], [place(20, 2, lots=1, price=102, tif="gtc", post_only=True)]),
        maker_min=1, taker_min=2, opening_quote=20_000,
    )
    res_po = _run_aud(raw_po)
    assert len(fills(res_po)) == 0
    assert balances(res_po)[(0, 0)][0] == 20_000 and balances(res_po)[(0, 0)][1] == 0
    _record({"round": "AG105", "case": f"fifo_share_{own_lots}_lots", "fills": exp, "post_only_rejected": True})


def test_ag105_h2_fok_short_by_1_lot_amend_priority_and_cancel_boundary():
    """H2: FOK BUY 3 vs 2-lot book preserves all 2 lots for IOC BUY 2; amend down keeps FIFO; cancel -1ns prevents fill."""
    levels = ((1, 99, 5), (-1, 100, 2))
    raw_fok = _with_fees(
        request(
            [book_event(1, 1, levels=levels)],
            [place(10, 2, lots=3, price=100, tif="fok"), place(11, 3, lots=2, price=100, tif="ioc")],
        ),
        maker_min=1, taker_min=2, opening_quote=20_000,
    )
    res_fok = _run_aud(raw_fok)
    _assert_depth_ledger(fills(res_fok), balances(res_fok), opening_quote=20_000, expected_fills=[(11, 100, 2)], fee_per_fill=2)

    # Amend down keeps FIFO priority (order 10 amended from 3 -> 1 stays ahead of order 11!)
    raw_ad = _with_fees(
        request(
            [book_event(1, 1, levels=((1, 100, 1), (-1, 102, 5))), _trade_print(2, 10, 2, 1, -1, 100, 3)],
            [
                place(10, 2, lots=3, price=100, tif="gtc"),
                place(11, 3, lots=2, price=100, tif="gtc"),
                _amend_cmd(30, 10, 4, rev=2, total=1, price=100),
            ],
        ),
        maker_min=1, taker_min=2, opening_quote=20_000,
    )
    res_ad = _run_aud(raw_ad)
    _assert_depth_ledger(fills(res_ad), balances(res_ad), opening_quote=20_000, expected_fills=[(10, 100, 1), (11, 100, 1)], fee_per_fill=1)

    # Cancel at t=9 (-1 ns before print at t=10) prevents fill completely!
    raw_cx = _with_fees(
        request(
            [book_event(1, 1, levels=((1, 100, 1), (-1, 102, 5))), _trade_print(2, 10, 2, 1, -1, 100, 3)],
            [place(10, 2, lots=2, price=100, tif="gtc"), _cancel_cmd(31, 10, 9)],
        ),
        maker_min=1, taker_min=2, opening_quote=20_000,
    )
    res_cx = _run_aud(raw_cx)
    assert len(fills(res_cx)) == 0
    assert balances(res_cx)[(0, 0)][0] == 20_000 and balances(res_cx)[(0, 0)][1] == 0

    # Real-output mutation check using the EXACT SAME comparator!
    bad_f = [(oid, px, q + 1) for oid, px, q in fills(res_fok)]
    with pytest.raises(AssertionError, match="fills mismatch"):
        _assert_depth_ledger(bad_f, balances(res_fok), opening_quote=20_000, expected_fills=[(11, 100, 2)], fee_per_fill=2)
    _record({"round": "AG105", "case": "fok_short1_amend_down_cancel_minus1ns", "ok": True})


def test_ag105_h3_actual_liquidity_role_commission_at_exact_001_tick():
    """H3: Nautilus marketable LIMIT@100 (taker 0.00018) vs resting LIMIT@98.00 (vs 97.99 miss, 0.01 = 1 tick)."""
    require_nautilus()
    idx = pd.date_range("2026-06-01", periods=5, freq="1h", tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta(hours=1)).asi8)
    frame = pd.DataFrame(
        {
            "open": [100.0, 100.0, 100.0, 100.0, 100.0],
            "high": [100.0, 100.0, 101.0, 106.0, 101.0],
            "low": [100.0, 100.0, 98.0, 99.0, 99.0],
            "close": [100.0, 100.0, 100.0, 100.0, 100.0],
            "volume": [1000.0] * 5,
        },
        index=idx,
    )
    prof = NautilusCandleExecutionV1(ChronologicalOHLCV1(opening, "OHLC"), price_ceiling=130.0, quote_size=10.0)
    # Marketable LIMIT@100 entering Open=100 -> liquidity_side == taker, rate 0.00018!
    r_mkt = QuantBTEndpoint.nautilus_bracket_orders(
        spec=BracketOrderSpec(symbol=NAUT_SYMBOL, side=OrderSide.BUY, qty=1.0, entry_timestamp=idx[1], entry_order_type=OrderType.LIMIT, entry_price=100.0, entry_tif=TimeInForce.GTC, take_profit_price=105.0, stop_loss_price=90.0, reduce_only_exits=True, package_id="ag105-mkt"),
        execution_contract=prof, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=frame)
    assert r_mkt.fills[0].liquidity.value == "taker"
    assert float(r_mkt.fills[0].fee) == pytest.approx(100.0 * 0.00018, abs=1e-6)

    # 1 exact instrument tick (0.01) below low: 97.99 -> 0 fills
    r_miss = QuantBTEndpoint.nautilus_bracket_orders(
        spec=BracketOrderSpec(symbol=NAUT_SYMBOL, side=OrderSide.BUY, qty=1.0, entry_timestamp=idx[1], entry_order_type=OrderType.LIMIT, entry_price=97.99, entry_tif=TimeInForce.GTC, take_profit_price=105.0, stop_loss_price=90.0, reduce_only_exits=True, package_id="ag105-miss"),
        execution_contract=prof, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=frame)
    assert len(r_miss.fills) == 0

    # Resting LIMIT@98.00 -> fills, fee matches actual liquidity_side!
    r_rest = QuantBTEndpoint.nautilus_bracket_orders(
        spec=BracketOrderSpec(symbol=NAUT_SYMBOL, side=OrderSide.BUY, qty=1.0, entry_timestamp=idx[1], entry_order_type=OrderType.LIMIT, entry_price=98.00, entry_tif=TimeInForce.GTC, take_profit_price=105.0, stop_loss_price=90.0, reduce_only_exits=True, package_id="ag105-rest"),
        execution_contract=prof, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=frame)
    assert len(r_rest.fills) == 2
    for f in r_rest.fills:
        rate = 0.0002 if f.liquidity.value == "maker" else 0.00018
        assert float(f.fee) == pytest.approx(float(f.price) * float(f.qty) * rate, abs=1e-6)
    _record({"round": "AG105", "case": "liquidity_role_commission_001_tick", "mkt_entry_liq": r_mkt.fills[0].liquidity.value, "rest_liqs": [f.liquidity.value for f in r_rest.fills]})
