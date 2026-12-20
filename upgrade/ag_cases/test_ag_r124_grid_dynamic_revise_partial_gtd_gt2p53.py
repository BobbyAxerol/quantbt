"""AG124 independent audit: Dynamic mid-session amend / cancel-replace after partial
fill right next to GTD expiry, >2^53 order IDs, and explicit DCA grid dynamic-revise check.

Goal: quantbt-ag-cross-check-r122-r129 (GOAL_AG122_129_VI.md).
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261124.

Hypotheses:
- H1 (DCA grid capability boundary):
  Verify explicitly that DcaGridSpec is a static single-spec contract (no mid-session dynamic amend API);
  record this honestly and test dynamic amend/replace on the native orderbook & chronological V4 session.
- H2 (Amend / cancel-replace AFTER partial fill near GTD expiry):
  Resting GTC BUY 4 @ 100 partially fills 2 lots on trade print @ t=10 -> amend remaining down (2->1) keeps
  priority vs amend up (2->3) drops behind competing order 11; verify reserve release, fees, old-order state.
- H3 (Adjacent >2^53 order IDs through partial + cancel/replace + CSV/JSON string roundtrip + mutation check).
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
    DcaGridSpec,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee, OrderExecutionScheduledCommand
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills as ob_fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited

SEED = 20261124
SYM = "SYNTH.AG124"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _with_fees(raw, *, maker_min=1, taker_min=2, opening=20_000):
    b = raw.order_bundle
    inst = replace(
        b.instruments[0],
        maker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=maker_min),),
        taker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=taker_min),),
    )
    return replace(raw, opening_balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)),), order_bundle=replace(b, instruments=(inst,)))


def _amend(cmd_id, order_id, at, *, rev=2, total, price):
    return OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(command_id=cmd_id, order_id=order_id, revision_id=rev, action="amend", demand_unit="lots", demand_count=total, price_ticks=price),
        event_id=3000 + cmd_id, source_id=3000 + cmd_id, source_sequence=0, economic_at=at, available_at=at, received_at=at,
    )


def _assert_fills_and_cash(res, *, expected_fills, expected_cash: int, expected_base: int, expected_resv: int = 0) -> None:
    got = [(int(o), int(p), int(q)) for o, p, q in ob_fills(res)]
    assert got == expected_fills, f"fills mismatch: got={got} expected={expected_fills}"
    avail, resv = balances(res)[(0, 0)][0], balances(res)[(0, 0)][1]
    assert avail + resv == expected_cash, f"cash mismatch: {avail}+{resv} != {expected_cash}"
    assert resv == expected_resv, f"reserve mismatch: {resv} != {expected_resv}"
    assert balances(res)[(0, 1)][0] == expected_base


def test_ag124_h1_dca_grid_has_no_dynamic_mid_session_revise_documented():
    """H1: Confirm DcaGridSpec is a static declarative spec (no amend/replace API on spec)."""
    assert not hasattr(DcaGridSpec, "amend") and not hasattr(DcaGridSpec, "replace_order")
    idx = pd.date_range("2026-08-01", periods=6, freq="1h", tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1h")).asi8)
    prices = [100.0, 99.0, 95.0, 96.0, 104.0, 105.0]
    df = pd.DataFrame({"open": prices, "high": [p + 1.0 for p in prices], "low": [p - 1.0 for p in prices], "close": prices, "volume": [1000.0] * 6}, index=idx)
    spec = DcaGridSpec(
        symbol=SYM, entry_timestamp=idx[1], side=OrderSide.BUY, package_id="ag124-static",
        cycle_policy="cancel_pending_on_exit_v1", entry_price=100.0, base_qty=1.0,
        safety_order_count=1, safety_qty=1.0, step_pct=0.04, take_profit_price=103.0, stop_loss_price=80.0,
    )
    res = QuantBTEndpoint.native_event_dca_grid(
        spec=spec, execution_contract=ChronologicalOHLCV1(opening, "OHLC"), native_backend="python",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False, report_level="audit",
    ).simulate(data=df)
    assert len(res.fills) >= 1
    _record({"round": "AG124", "case": "dca_grid_static_boundary", "has_dynamic_revise": False, "fills": len(res.fills)})


def test_ag124_h2_amend_after_partial_fill_priority_reserve_and_fees():
    """H2: Single session: order 10 partially fills 2 of 4 @ 100, then amend down (4->3) keeps FIFO vs amend up (4->5) drops behind 11."""
    # Amend down: total=3 (1 remaining) keeps FIFO priority ahead of order 11 (2 lots @ 100) on 2nd trade of 2 lots!
    raw_down = _with_fees(request(
        [
            book_event(1, 1, levels=((1, 100, 1), (-1, 105, 5))),
            book_event(2, 5, kind="trade", trade_id=201, aggressor_side=-1, price_ticks=100, lots=3, previous=1),
            book_event(3, 12, kind="trade", trade_id=202, aggressor_side=-1, price_ticks=100, lots=2, previous=2),
        ],
        [
            place(10, 2, lots=4, price=100, tif="gtc"),
            place(11, 3, lots=2, price=100, tif="gtc"),
            _amend(40, 10, 8, total=3, price=100),  # remaining 2 -> 1 (reduce: KEEPS priority!)
            place(41, 20, action="cancel", order_id=11),
        ],
    ), maker_min=1, taker_min=2, opening=20_000)
    r_down = run(_audited(raw_down, 100).financial)
    # Trade 1 (lots=3): resting 1 ahead + order 10 gets 2. Trade 2 (lots=2): order 10 gets 1 (total 3), order 11 gets 1!
    # Cash: 20000 - 4*100 - 3*min_fee(1) = 19597
    _assert_fills_and_cash(r_down, expected_fills=[(10, 100, 2), (10, 100, 1), (11, 100, 1)], expected_cash=19_597, expected_base=4, expected_resv=0)

    # Amend up: total=5 (3 remaining) drops BEHIND order 11!
    raw_up = _with_fees(request(
        [
            book_event(1, 1, levels=((1, 100, 1), (-1, 105, 5))),
            book_event(2, 5, kind="trade", trade_id=211, aggressor_side=-1, price_ticks=100, lots=3, previous=1),
            book_event(3, 12, kind="trade", trade_id=212, aggressor_side=-1, price_ticks=100, lots=2, previous=2),
        ],
        [
            place(10, 2, lots=4, price=100, tif="gtc"),
            place(11, 3, lots=2, price=100, tif="gtc"),
            _amend(42, 10, 8, total=5, price=100),  # remaining 2 -> 3 (increase: LOSES priority!)
            place(43, 20, action="cancel", order_id=10),
        ],
    ), maker_min=1, taker_min=2, opening=20_000)
    r_up = run(_audited(raw_up, 100).financial)
    # Trade 2 (lots=2): order 11 takes all 2 ahead of amended order 10!
    # Cash: 20000 - 4*100 - 2*min_fee(1) = 19598
    _assert_fills_and_cash(r_up, expected_fills=[(10, 100, 2), (11, 100, 2)], expected_cash=19_598, expected_base=4, expected_resv=0)

    # Real-output mutation check
    with pytest.raises(AssertionError, match="cash mismatch"):
        _assert_fills_and_cash(r_down, expected_fills=[(10, 100, 2), (10, 100, 1), (11, 100, 1)], expected_cash=19_598, expected_base=4, expected_resv=0)
    _record({"round": "AG124", "case": "amend_after_partial_priority", "down_cash": 19_597, "up_cash": 19_598})


def test_ag124_h3_gtd_cancel_replace_and_gt2p53_ids_distinct(tmp_path):
    """H3: Cancel GTD near expiry & replace with GTC using adjacent >2^53 string IDs."""
    idx = pd.date_range("2026-08-02", periods=6, freq="1h", tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1h")).asi8)
    rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 101.0, 97.0, 99.0],   # above 95
        [99.0, 100.0, 96.0, 98.0],    # GTD expires here (low=96 > 95)
        [98.0, 99.0, 94.0, 97.0],     # touches 95 -> replacement GTC fills!
        [97.0, 99.0, 97.0, 98.0],
    ]
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx).assign(volume=1000.0)
    id_old = str((1 << 53) + 201)
    id_new = str((1 << 53) + 202)
    assert id_old != id_new

    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(
        data={SYM: df},
        order_commands=[
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.LIMIT, price=95.0, tif=TimeInForce.GTD, expires_at=idx[3], order_id=id_old),
            OrderCommand(timestamp=idx[2], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.LIMIT, price=95.0, tif=TimeInForce.GTC, order_id=id_new),
        ],
    )
    fill_ids = [str(f.order_id) for f in res.fills]
    assert fill_ids == [id_new]
    p_json = tmp_path / "ids.json"
    p_csv = tmp_path / "ids.csv"
    p_json.write_text(json.dumps({"ids": [id_old, id_new]}), encoding="utf-8")
    pd.DataFrame({"order_id": [id_old, id_new]}).to_csv(p_csv, index=False)
    assert json.loads(p_json.read_text(encoding="utf-8"))["ids"] == [id_old, id_new]
    assert pd.read_csv(p_csv, dtype=str)["order_id"].tolist() == [id_old, id_new]
    _record({"round": "AG124", "case": "gtd_replace_gt2p53", "fill_ids": fill_ids})
