"""AG546. Check partial take-profit and first-fill sibling cancellation on two instruments."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderAction,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.orders import order_intents_to_lifecycle_commands
from quantbt.core.structured_orders import build_bracket_order_plan

from tests.q12116.test_same_bar_bracket_ownership import FEE, INDEX, OPENING, SYMBOL, _spec

OTHER = "ETHUSDT-PERP.BINANCE"
SEED = 20261546
IDX5 = pd.date_range("2026-02-01T06:00Z", freq="h", periods=5)
OPEN5 = tuple((IDX5 - pd.Timedelta(hours=1)).as_unit("ns").asi8)


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG546",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD_1000",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _build(reversed_tape: bool, tp_shift: int, *, bar4_close: float = 100.0):
    data = {}
    legs = []
    for symbol, base, target_bar in ((SYMBOL, 100.0, 2), (OTHER, 200.0, 3)):
        frame = pd.DataFrame(base, index=IDX5, columns=["open", "high", "low", "close"]).assign(volume=100.0)
        frame.loc[IDX5[target_bar], "high"] = base + 10.0
        if symbol == SYMBOL:
            # Keep bar 3 high above shifted TP (105 + tp_shift) so residual 1 lot exits cleanly
            frame.loc[IDX5[3], "high"] = base + 10.0
            frame.loc[IDX5[4], ["open", "high", "low", "close"]] = [
                bar4_close, max(bar4_close, base), min(bar4_close, base), bar4_close
            ]
        data[symbol] = frame
        plan = build_bracket_order_plan(BracketOrderSpec(
            symbol=symbol, entry_timestamp=IDX5[1], qty=2.0, side=OrderSide.BUY,
            take_profit_price=base + 5.0, stop_loss_price=base - 5.0,
        ))
        legs.append(plan.orders)
    raw = tuple(order for pkg in (reversed(legs) if reversed_tape else legs) for order in pkg)
    cmds = list(order_intents_to_lifecycle_commands(raw))
    # Amend BTC TP leg BEFORE touch (at bar 1 close, effective before bar 2)
    btc_tp = next(c for c in cmds if c.symbol == SYMBOL and c.metadata["leg_role"] == "take_profit")
    if tp_shift != 0:
        cmds.append(OrderCommand(
            timestamp=IDX5[1],
            action=OrderAction.AMEND,
            symbol=SYMBOL,
            target_order_id=btc_tp.order_id,
            price=105.0 + tp_shift,
        ))
    # Partial exit capacity ONLY on BTCUSDT bar 2 (entry bar 1 has 2., bar 2 has 1., bar 3 has 2., bar 4 has 2.)
    cap = CandleFillCapacityV1(tuple((2.0, 2.0) if i != 2 else (1.0, 2.0) for i in range(len(IDX5))))
    return data, tuple(cmds), cap, btc_tp


def _run_case(runtime: str, contract, reversed_tape: bool, tp_shift: int, *, bar4_close: float = 100.0):
    data, cmds, cap, btc_tp = _build(reversed_tape, tp_shift, bar4_close=bar4_close)
    entries = {c.symbol: c.order_id for c in cmds if c.action is OrderAction.PLACE and c.metadata["leg_role"] == "entry"}
    oco_ids = {c.oco_group_id for c in cmds if c.action is OrderAction.PLACE and c.oco_group_id}
    assert len(oco_ids) == 2
    for c in cmds:
        if c.action is OrderAction.PLACE and c.reduce_only:
            assert c.parent_order_id == entries[c.symbol]
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPEN5, "OHLC", fill_capacity=cap),
        input_mode="orders", backend=runtime,
        initial_capital=1000.0, leverage=10.0, fee_rate=FEE, use_funding=False,
    )
    res = ep.simulate(data=data, order_commands=cmds)
    return res, cmds, btc_tp


def _measure(res, cmds):
    all_fills = [
        {"sym": f.symbol, "side": "BUY" if f.side is OrderSide.BUY else "SELL", "bar": int(IDX5.get_loc(f.timestamp)), "qty": int(f.qty), "px": float(f.price)}
        for f in res.fills
    ]
    all_fills_sorted = sorted(all_fills, key=lambda r: (r["bar"], r["sym"], r["side"]))
    sells_sorted = [dict(r) for r in all_fills_sorted if r["side"] == "SELL"]
    lc = res.metadata["chronology_lifecycle_v1"]
    cancels = lc.query("event_name == 'cancel'")
    btc_sl = next(c.order_id for c in cmds if c.action is OrderAction.PLACE and c.symbol == SYMBOL and c.metadata["leg_role"] == "stop_loss")
    eth_sl = next(c.order_id for c in cmds if c.action is OrderAction.PLACE and c.symbol == OTHER and c.metadata["leg_role"] == "stop_loss")
    sl_cancel_bars = {
        SYMBOL: int(IDX5.get_loc(cancels.loc[cancels["order_id"] == btc_sl, "timestamp"].iloc[0])),
        OTHER: int(IDX5.get_loc(cancels.loc[cancels["order_id"] == eth_sl, "timestamp"].iloc[0])),
    }
    return {
        "raw_row_count": len(all_fills_sorted),
        "raw_total_lots": sum(r["qty"] for r in all_fills_sorted),
        "fills": all_fills_sorted,
        "sells": sells_sorted,
        "final_pos": [int(x) for x in res.positions.iloc[-1].tolist()],
        "sl_cancel_bars": sl_cancel_bars,
        "fees_rounded": round(float(res.fees.sum()), 9),
        "equity_rounded": round(float(res.equity.iloc[-1]), 9),
    }


def _oracle(tp_shift: int):
    tp_btc = Fraction(105 + tp_shift)
    tp_eth = Fraction(205)
    # BTC: buy 2@100 (bar 1), sell 1@tp_btc (bar 2, partial) -> SL canceled at bar 2 under declared cancel_sibling_on_first_exit_fill!
    #      sell 1@tp_btc (bar 3) completes exit!
    # ETH: buy 2@200 (bar 1), sell 2@205 (bar 3) -> SL canceled at bar 3!
    all_fills = sorted([
        {"sym": SYMBOL, "side": "BUY", "bar": 1, "qty": 2, "px": 100.0},
        {"sym": OTHER, "side": "BUY", "bar": 1, "qty": 2, "px": 200.0},
        {"sym": SYMBOL, "side": "SELL", "bar": 2, "qty": 1, "px": float(tp_btc)},
        {"sym": SYMBOL, "side": "SELL", "bar": 3, "qty": 1, "px": float(tp_btc)},
        {"sym": OTHER, "side": "SELL", "bar": 3, "qty": 2, "px": float(tp_eth)},
    ], key=lambda r: (r["bar"], r["sym"], r["side"]))
    sells = [dict(r) for r in all_fills if r["side"] == "SELL"]
    fee_f = Fraction(1, 1000) * (2 * 100 + 2 * tp_btc + 2 * 200 + 2 * tp_eth)
    pnl_f = 2 * (tp_btc - 100) + 2 * (tp_eth - 200)
    return {
        "raw_row_count": 5,
        "raw_total_lots": 8,
        "fills": all_fills,
        "sells": sells,
        "final_pos": [0, 0],
        "sl_cancel_bars": {SYMBOL: 2, OTHER: 3},
        "fees_rounded": round(float(fee_f), 9),
        "equity_rounded": round(float(Fraction(1000) + pnl_f - fee_f), 9),
    }


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("contract", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("reversed_tape", [False, True])
@pytest.mark.parametrize("tp_shift", [-1, 0, 1])
def test_ag546_h1a_two_brackets_partial_and_pre_touch_amend(
    request, runtime: str, contract, reversed_tape: bool, tp_shift: int
):
    res, cmds, _ = _run_case(runtime, contract, reversed_tape, tp_shift)
    got = _measure(res, cmds)
    exp = _oracle(tp_shift)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["sells"][0]["px"] += 1.0
    assert _first_diff(mut, exp) == "root.sells[0].px"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"runtime": runtime, "contract": contract.__name__, "reversed_tape": reversed_tape, "tp_shift": tp_shift},
        "clock": {"entry_bar": 1, "btc_partial_bar": 2, "final_exit_bar": 3},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": [dict(r) for r in got["sells"]],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {"parent_oco_bound": True, "oco_policy": "cancel_sibling_on_first_exit_fill", "sl_canceled_on_first_fill": True, "mut_check": "root.sells[0].px"},
    })


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("tp_shift", [-1, 1])
def test_ag546_h1b_future_bar4_divergence_invariance(request, runtime: str, tp_shift: int):
    d_lo, _, _, _ = _build(False, tp_shift, bar4_close=100.0)
    d_hi, _, _, _ = _build(False, tp_shift, bar4_close=120.0)
    assert float(d_lo[SYMBOL].loc[IDX5[4], "close"]) != float(d_hi[SYMBOL].loc[IDX5[4], "close"])

    r_lo, c_lo, _ = _run_case(runtime, ChronologicalOHLCV1, False, tp_shift, bar4_close=100.0)
    r_hi, c_hi, _ = _run_case(runtime, ChronologicalOHLCV1, False, tp_shift, bar4_close=120.0)
    got_lo = _measure(r_lo, c_lo)
    got_hi = _measure(r_hi, c_hi)
    assert _first_diff(got_lo, got_hi) is None

    mut = deepcopy(got_lo)
    mut["equity_rounded"] += 1.0
    assert _first_diff(mut, got_hi) == "root.equity_rounded"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"runtime": runtime, "tp_shift": tp_shift},
        "clock": {"future_bar": 4, "bar4_closes": [100.0, 120.0]},
        "got": got_lo,
        "exp": got_hi,
        "fills": got_lo["fills"],
        "exits": [dict(r) for r in got_lo["sells"]],
        "raw_row_count": got_lo["raw_row_count"],
        "raw_total_lots": got_lo["raw_total_lots"],
        "branch_evidence": {"mut_check": "root.equity_rounded"},
    })


@pytest.mark.parametrize("runtime", ["python", "rust"])
def test_ag546_h2_regression_default_bracket_ids(request, runtime: str):
    data = {}
    legs = []
    for symbol, price, target_bar in ((SYMBOL, 100.0, 2), (OTHER, 200.0, 3)):
        frame = pd.DataFrame(price, index=INDEX, columns=["open", "high", "low", "close"]).assign(volume=100.0)
        frame.loc[INDEX[target_bar], "high"] = price + 10.0
        data[symbol] = frame
        legs.append(build_bracket_order_plan(BracketOrderSpec(
            symbol=symbol, entry_timestamp=INDEX[1], qty=1.0, side=OrderSide.BUY,
            take_profit_price=price + 5.0, stop_loss_price=price - 5.0,
        )).orders)
    raw = tuple(o for pkg in legs for o in pkg)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"), input_mode="orders", backend=runtime,
        initial_capital=1000.0, leverage=10.0, fee_rate=FEE, use_funding=False,
    ).simulate(data=data, orders=raw)
    assert [(r.symbol, r.qty, r.price) for r in res.fills if r.side is OrderSide.SELL] == [
        (SYMBOL, 1.0, 105.0), (OTHER, 1.0, 205.0),
    ]
    assert res.equity.iloc[-1] == pytest.approx(1010.0 - 0.61)
    h2_fills = [
        {"sym": f.symbol, "side": "BUY" if f.side is OrderSide.BUY else "SELL", "bar": int(INDEX.get_loc(f.timestamp)), "qty": int(f.qty), "px": float(f.price)}
        for f in res.fills
    ]
    h2_exits = [dict(r) for r in h2_fills if r["side"] == "SELL"]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"runtime": runtime},
        "clock": {"baseline": "test_shared_default_bracket_ids_bind_parent_and_oco_by_instrument"},
        "got": {"equity": round(float(res.equity.iloc[-1]), 9)},
        "exp": {"equity": 1009.39},
        "fills": h2_fills,
        "exits": h2_exits,
        "raw_row_count": len(h2_fills),
        "raw_total_lots": sum(r["qty"] for r in h2_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("guard_kind", ["ambiguous_parent_tag", "implicit_v2_oco"])
def test_ag546_h3_guards_with_nearest_valid(request, guard_kind: str):
    if guard_kind == "ambiguous_parent_tag":
        parent, tp, _ = build_bracket_order_plan(_spec(OrderSide.BUY, OrderType.MARKET)).orders
        parent = replace(parent, order_id="owned-entry")
        ambiguous = replace(parent, order_id="unrelated", tag=parent.tag)
        with pytest.raises(ValueError, match="requires one parent in the order scope") as exc:
            order_intents_to_lifecycle_commands((parent, ambiguous, tp))
    else:
        spec = _spec(OrderSide.BUY, OrderType.LIMIT)
        frame = pd.DataFrame(100.0, index=INDEX, columns=["open", "high", "low", "close"]).assign(volume=100.0)
        ep = QuantBTEndpoint.native_event_bracket_orders(spec=spec, native_backend="rust", initial_capital=1000.0, fee_rate=FEE, use_funding=False)
        with pytest.raises(NotImplementedError, match="EVENT_LINKED_OCO_REQUIRES_EXECUTION_MODEL") as exc:
            ep.simulate(data=frame)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "clock": {"guard": guard_kind},
        "got": {"error": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": guard_kind},
    })
