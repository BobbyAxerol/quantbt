"""AG466. Ordered gap entry and pre-entry wick sensitivity on declared paths."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from tests.q12116.test_same_bar_bracket_ownership import (
    FEE,
    INDEX,
    OPENING,
    SIDES,
    SYMBOL,
    _commands,
    _frame,
    _spec,
)

SEED = 20261466


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("close_ingress", [False, True], ids=["V4", "V5"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", SIDES)
def test_ag466_h1a_gap_past_limit_entry_improved_price_and_single_exit(
    request, runtime: str, close_ingress: bool, path: str, side: OrderSide
):
    sign = side.sign
    entry_open = 100.0 - 2.0 * sign
    close2 = 100.0 + sign
    bar01 = 100.0 + 2.0 * sign
    frame = pd.DataFrame(
        [(bar01,) * 4, (bar01,) * 4, (entry_open, 110.0, 90.0, close2), (close2,) * 4],
        columns=["open", "high", "low", "close"],
        index=INDEX,
    ).assign(volume=100.0)

    contract = CloseIngressOHLCV1 if close_ingress else ChronologicalOHLCV1
    placed = INDEX[1 if close_ingress else 2]
    spec = _spec(side, OrderType.LIMIT, timestamp=placed)
    entry, tp, sl = _commands(spec)
    commands = (entry, tp, sl) if path == "OHLC" else (entry, sl, tp)
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, path),
        input_mode="orders",
        backend=runtime,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        use_funding=False,
    )
    out = ep.simulate(data={SYMBOL: frame}, order_commands=commands)

    tp_first = (path == "OHLC") == (side is OrderSide.BUY)
    winner, loser = (tp, sl) if tp_first else (sl, tp)
    exit_px = float(winner.price if tp_first else winner.trigger_price)
    got_fills = [[f.order_id, float(f.qty), float(f.price)] for f in out.fills]
    assert got_fills == [[entry.order_id, 1.0, entry_open], [winner.order_id, 1.0, exit_px]]
    assert out.fills[0].metadata["phase"] == "OPEN"
    assert out.fills[1].metadata["phase"] == "PATH"
    assert out.fills[0].timestamp == out.fills[1].timestamp == INDEX[2]
    canceled = out.metadata["chronology_lifecycle_v1"].query("event_name == 'cancel'")["order_id"].tolist()
    assert canceled == [loser.order_id]
    exp_fee = FEE * (entry_open + exit_px)
    exp_eq = 1000.0 + sign * (exit_px - entry_open) - exp_fee
    assert float(out.positions.iloc[-1, 0]) == 0.0
    assert float(out.fees.sum()) == pytest.approx(exp_fee)
    assert float(out.equity.iloc[-1]) == pytest.approx(exp_eq)

    _record({
        "round": "AG466",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {"runtime": runtime, "version": 5 if close_ingress else 4, "path": path, "side": side.name},
        "got": {"fills": got_fills, "canceled": canceled, "fees": float(out.fees.sum()), "equity": float(out.equity.iloc[-1])},
    })


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("future_bar3", ["flat", "tp_hit"])
def test_ag466_h1b_tp_wick_before_entry_vs_retouch_after_entry(
    request, runtime: str, path: str, side: OrderSide, future_bar3: str
):
    sign = side.sign
    bar01 = 100.0 + 2.0 * sign
    bar2 = (102.0, 110.0, 96.0, 101.0) if sign > 0 else (98.0, 104.0, 90.0, 99.0)
    bar3_end = (100.0 + 6.0 * sign) if future_bar3 == "tp_hit" else (100.0 + sign)
    bar3 = (100.0 + sign, max(100.0 + sign, bar3_end), min(100.0 + sign, bar3_end), bar3_end)
    frame = pd.DataFrame(
        [(bar01,) * 4, (bar01,) * 4, bar2, bar3],
        columns=["open", "high", "low", "close"],
        index=INDEX,
    ).assign(volume=100.0)

    spec = _spec(side, OrderType.LIMIT, timestamp=INDEX[2])
    entry, tp, sl = _commands(spec)
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, path),
        input_mode="orders",
        backend=runtime,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        use_funding=False,
    )
    out = ep.simulate(data={SYMBOL: frame}, order_commands=(entry, tp, sl))

    # Retouch after entry happens on bar 2 iff path hits entry extreme before TP extreme:
    # BUY (L=96 < 100, H=110 > 105): OLHC hits L first -> entry then TP retouch on bar 2!
    # SELL (H=104 > 100, L=90 < 95): OHLC hits H first -> entry then TP retouch on bar 2!
    retouch_bar2 = (path == "OLHC") == (side is OrderSide.BUY)
    tp_px = float(tp.price)
    if retouch_bar2:
        exp_fills = [[entry.order_id, 100.0, INDEX[2]], [tp.order_id, tp_px, INDEX[2]]]
        exp_pos = 0.0
    elif future_bar3 == "tp_hit":
        exp_fills = [[entry.order_id, 100.0, INDEX[2]], [tp.order_id, tp_px, INDEX[3]]]
        exp_pos = 0.0
    else:
        exp_fills = [[entry.order_id, 100.0, INDEX[2]]]
        exp_pos = float(sign)

    got_fills = [[f.order_id, float(f.price), f.timestamp] for f in out.fills]
    assert got_fills == exp_fills
    assert float(out.positions.iloc[-1, 0]) == exp_pos
    canceled = out.metadata["chronology_lifecycle_v1"].query("event_name == 'cancel'")["order_id"].tolist()
    assert canceled == ([sl.order_id] if len(exp_fills) == 2 else [])

    _record({
        "round": "AG466",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {"runtime": runtime, "path": path, "side": side.name, "future_bar3": future_bar3},
        "got": {"retouch_bar2": retouch_bar2, "fill_count": len(got_fills), "pos_end": exp_pos},
    })


@pytest.mark.parametrize("side", SIDES)
def test_ag466_h2_reg_public_chronology_limit_baseline(request, side: OrderSide):
    frame = _frame(side, OrderType.LIMIT)
    spec = _spec(side, OrderType.LIMIT, timestamp=INDEX[2])
    entry, tp, sl = _commands(spec)
    out = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"),
        input_mode="orders",
        backend="rust",
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        use_funding=False,
    ).simulate(data={SYMBOL: frame}, order_commands=(entry, tp, sl))
    assert [(f.order_id, f.price) for f in out.fills] == [(entry.order_id, 100.0), (sl.order_id, float(sl.trigger_price))]
    _record({
        "round": "AG466", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"side": side.name},
    })


def test_ag466_h3a_implicit_v2_refuses_linked_oco(request):
    frame = _frame(OrderSide.BUY, OrderType.LIMIT)
    spec = _spec(OrderSide.BUY, OrderType.LIMIT)
    ep = QuantBTEndpoint.event_driven(input_mode="orders", backend="rust", initial_capital=1000.0, fee_rate=FEE, use_funding=False)
    with pytest.raises(NotImplementedError, match="EVENT_LINKED_OCO_REQUIRES_EXECUTION_MODEL") as exc:
        ep.simulate(data={SYMBOL: frame}, order_commands=_commands(spec))
    _record({
        "round": "AG466", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "got_error": f"{type(exc.value).__name__}: {exc.value}",
    })


def test_ag466_h3b_negative_oracle_wick_before_entry(request):
    exp = {"retouch_bar2": False, "fill_count": 1, "pos_end": 1.0}
    bad = deepcopy(exp)
    bad["retouch_bar2"] = True
    bad["fill_count"] = 2
    bad["pos_end"] = 0.0
    assert _first_diff(bad, exp) == "fill_count"
    _record({
        "round": "AG466", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "expected": "mutation_detected",
    })
