"""AG547. Follow price crossings only after entry on mirrored bracket paths."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, OrderSide, OrderType, QuantBTEndpoint
from quantbt.core.orders import OrderCommand

from tests.q12116.test_same_bar_bracket_ownership import FEE, INDEX, OPENING, SYMBOL, _commands, _frame, _spec

SEED = 20261547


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
            "round": "AG547",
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


def _tick_oracle(side: OrderSide, path: str, h_raw: int, l_raw: int, c_raw: int, entry_id: str, tp_id: str, sl_id: str):
    sign = int(side.sign)
    px = lambda lv: 100 + sign * (lv - 100)
    h, l = sorted((px(h_raw), px(l_raw)), reverse=True)
    route = {"O": 100, "H": h, "L": l, "C": px(c_raw)}
    seq = []
    for a_k, b_k in zip(path, path[1:]):
        a, b = route[a_k], route[b_k]
        step = 1 if a < b else -1
        for tick in range(a + step, b + step, step):
            if not seq and tick == px(99):
                seq.append({"order_id": entry_id, "px": tick})
            elif len(seq) == 1 and tick in (px(105), px(98)):
                seq.append({"order_id": tp_id if tick == px(105) else sl_id, "px": tick})
    pos = sign if len(seq) == 1 else 0
    exit_px = seq[1]["px"] if len(seq) == 2 else px(c_raw)
    pnl = Fraction(0) if not seq else Fraction(sign * (exit_px - px(99)))
    fees = Fraction(1, 1000) * sum(r["px"] for r in seq)
    eq = Fraction(1000) + pnl - fees
    return {
        "raw_row_count": len(seq),
        "raw_total_lots": len(seq),
        "fills": seq,
        "final_pos": pos,
        "fees_rounded": round(float(fees), 10),
        "equity_rounded": round(float(eq), 10),
    }


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("contract", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("h_raw,l_raw,c_raw", [(105, 97, 99), (105, 99, 104)])
def test_ag547_h1a_identical_ohlc_pre_vs_post_entry_tp_walk(
    request, runtime: str, contract, side: OrderSide, path: str, h_raw: int, l_raw: int, c_raw: int
):
    sign = int(side.sign)
    px = lambda lv: 100 + sign * (lv - 100)
    frame = _frame(side, OrderType.LIMIT)
    h, l = sorted((px(h_raw), px(l_raw)), reverse=True)
    frame.iloc[2, :4] = [100, h, l, px(c_raw)]
    frame.iloc[3, :4] = px(c_raw)
    placed = INDEX[1] if contract is CloseIngressOHLCV1 else INDEX[2]
    spec = replace(_spec(side, OrderType.LIMIT, timestamp=placed), entry_price=px(99), take_profit_price=px(105), stop_loss_price=px(98))
    entry, tp, sl = _commands(spec)
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, path), input_mode="orders", backend=runtime,
        initial_capital=1000.0, leverage=10.0, fee_rate=FEE, use_funding=False,
    )
    res = ep.simulate(data={SYMBOL: frame}, order_commands=(entry, sl, tp))
    got = {
        "raw_row_count": len(res.fills),
        "raw_total_lots": int(sum(f.qty for f in res.fills)),
        "fills": [{"order_id": f.order_id, "px": int(f.price)} for f in res.fills],
        "final_pos": int(res.positions.iloc[-1, 0]),
        "fees_rounded": round(float(res.fees.sum()), 10),
        "equity_rounded": round(float(res.equity.iloc[-1]), 10),
    }
    exp = _tick_oracle(side, path, h_raw, l_raw, c_raw, entry.order_id, tp.order_id, sl.order_id)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["fills"][0]["px"] += 1
    assert _first_diff(mut, exp) == "root.fills[0].px"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"runtime": runtime, "contract": contract.__name__, "side": side.name, "path": path, "hlc": [h_raw, l_raw, c_raw]},
        "clock": {"bar": 2, "entry_px": px(99), "tp_px": px(105), "sl_px": px(98)},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": got["fills"][1:],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {"explicit_tick_walk_oracle": True, "mut_check": "root.fills[0].px"},
    })


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag547_h1b_future_bar3_divergence_invariance(request, runtime: str, path: str):
    f_lo = _frame(OrderSide.BUY, OrderType.LIMIT)
    f_lo.iloc[2, :4] = [100, 105, 97, 99]
    f_lo.iloc[3, :4] = 99
    f_hi = f_lo.copy()
    f_hi.iloc[3, :4] = 110
    assert float(f_lo.iloc[3, 3]) != float(f_hi.iloc[3, 3])

    spec = replace(_spec(OrderSide.BUY, OrderType.LIMIT, timestamp=INDEX[2]), entry_price=99, take_profit_price=105, stop_loss_price=98)
    cmds = _commands(spec)
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, path), input_mode="orders", backend=runtime,
        initial_capital=1000.0, leverage=10.0, fee_rate=FEE, use_funding=False,
    )
    r_lo = ep.simulate(data={SYMBOL: f_lo}, order_commands=cmds)
    r_hi = ep.simulate(data={SYMBOL: f_hi}, order_commands=cmds)
    got_lo = {"fills": [(f.order_id, int(f.price)) for f in r_lo.fills], "eq": round(float(r_lo.equity.iloc[-1]), 10)}
    got_hi = {"fills": [(f.order_id, int(f.price)) for f in r_hi.fills], "eq": round(float(r_hi.equity.iloc[-1]), 10)}
    assert _first_diff(got_lo, got_hi) is None
    mut = deepcopy(got_lo)
    mut["eq"] += 1.0
    assert _first_diff(mut, got_hi) == "root.eq"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"runtime": runtime, "path": path},
        "clock": {"future_bar": 3, "closes": [99, 110]},
        "got": got_lo,
        "exp": got_hi,
        "fills": [],
        "exits": [],
        "raw_row_count": len(r_lo.fills),
        "raw_total_lots": int(sum(f.qty for f in r_lo.fills)),
        "branch_evidence": {"future_input_diff": True},
    })


@pytest.mark.parametrize("gap", [False, True])
def test_ag547_h2_regression_gap_oco_priority(request, gap: bool):
    frame = _frame(OrderSide.BUY, OrderType.MARKET)
    frame.iloc[2, :4] = [92 if gap else 100, 100, 91, 93]
    frame.iloc[3, :4] = 93
    orders = tuple(OrderCommand(timestamp=INDEX[1], order_id=name, symbol=SYMBOL, side=OrderSide.BUY,
                                order_type=OrderType.LIMIT, price=level, qty=qty, oco_group_id="entries")
                   for name, level, qty in (("deep", 95.0, 2.0), ("near", 98.0, 1.0)))
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"), input_mode="orders", backend="rust",
        initial_capital=1000.0, leverage=10.0, fee_rate=FEE, use_funding=False,
    ).simulate(data={SYMBOL: frame}, order_commands=orders)
    winner, = res.fills
    exp_id, exp_px = ("deep", 92.0) if gap else ("near", 98.0)
    assert (winner.order_id, winner.price) == (exp_id, exp_px)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"gap": gap},
        "clock": {"regression": "a03_gap_oco"},
        "got": {"winner": winner.order_id, "px": float(winner.price)},
        "exp": {"winner": exp_id, "px": exp_px},
        "fills": [{"order_id": winner.order_id, "px": float(winner.price)}],
        "exits": [],
        "raw_row_count": 1,
        "raw_total_lots": int(winner.qty),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("bad_path", ["BADP", ""])
def test_ag547_h3_invalid_path_guard(request, bad_path: str):
    with pytest.raises((ValueError, TypeError)) as exc:
        ChronologicalOHLCV1(OPENING, bad_path)
    valid = ChronologicalOHLCV1(OPENING, "OHLC")
    assert valid.path == "OHLC"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"bad_path": bad_path},
        "clock": {"guard": "invalid_chronology_path"},
        "got": {"error": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"nearest_valid": "OHLC"},
    })
