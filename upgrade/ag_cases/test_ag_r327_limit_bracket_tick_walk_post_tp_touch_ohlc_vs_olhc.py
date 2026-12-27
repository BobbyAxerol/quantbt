"""AG327 independent audit: Limit bracket tick walk where bar 2 crosses TP
BEFORE filling the limit entry (on OHLC for long / OLHC for short), then fills
entry @ 99/101, and either revisits TP on the final segment (`L->C` / `H->C`) or
stays open. Compares long/short and OHLC/OLHC on identical OHLC bars against an
independent integer tick-by-tick walk oracle recording the exact post-entry exit
segment.

Hypotheses:
  - H1 [new, ENGINE] (32 cases): runtime in (python, rust),
    contract in (ChronologicalOHLCV1, CloseIngressOHLCV1),
    side in (BUY, SELL), path in (OHLC, OLHC),
    close_mode in (revisit_tp, stay_open).
    Verifies exact fills, post-entry TP vs open, fees, equity, and real-`got`
    mutation.
  - H2 [regression, ENGINE] (4 cases): A03 gap OCO priority (python, rust,
    ChronologicalOHLCV1, OHLC, gap in (False, True)).
  - H3 [new, GUARD] (2 cases): invalid non-positive initial_capital rejected by
    real endpoint (python, rust).

Seed: 20261327.
Route: event_driven_chronological (python & rust, Chronological/CloseIngress).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_same_bar_bracket_ownership import (
    FEE,
    INDEX,
    OPENING,
    SYMBOL,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    _commands,
    _frame,
    _spec,
)

SEED = 20261327


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "final_pos", "fees", "equity"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("close_mode", ("revisit_tp", "stay_open"))
def test_ag327_h1_limit_post_tp_touch_and_revisit_tick_walk(
    request, runtime: str, contract, side, path: str, close_mode: str
):
    sign = int(side.sign)

    def px(level: int) -> int:
        return 100 + sign * (level - 100)

    c_lvl = 105 if close_mode == "revisit_tp" else 104
    frame = _frame(side, OrderType.LIMIT)
    h, lo = sorted((px(106), px(99)), reverse=True)
    frame.iloc[2, :4] = [100, h, lo, px(c_lvl)]
    frame.iloc[3, :4] = px(c_lvl)
    placed = INDEX[1] if contract is CloseIngressOHLCV1 else INDEX[2]
    spec = replace(
        _spec(side, OrderType.LIMIT, timestamp=placed),
        entry_price=px(99),
        take_profit_price=px(105),
        stop_loss_price=px(98),
    )
    entry, tp, sl = _commands(spec)
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, path),
        input_mode="orders",
        backend=runtime,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        use_funding=False,
    )
    result = ep.simulate(data={SYMBOL: frame}, order_commands=(entry, sl, tp))

    # Independent integer tick-by-tick walk tracking exact post-entry exit segment.
    pts = dict(O=100, H=h, L=lo, C=px(c_lvl))
    exp_fills = []
    exit_seg = None
    for s_ch, e_ch in zip(path, path[1:]):
        a, b = pts[s_ch], pts[e_ch]
        step = 1 if a < b else -1
        for tick in range(a + step, b + step, step):
            if not exp_fills and tick == px(99):
                exp_fills.append([entry.order_id, float(tick)])
            elif len(exp_fills) == 1 and tick in (px(105), px(98)):
                exp_fills.append([(tp if tick == px(105) else sl).order_id, float(tick)])
                exit_seg = f"{s_ch}->{e_ch}"

    exp_pos = float(sign) if len(exp_fills) == 1 else 0.0
    exp_pnl = 0.0 if not exp_fills else float(sign) * ((exp_fills[1][1] if len(exp_fills) == 2 else float(px(c_lvl))) - float(px(99)))
    exp_fees = FEE * sum(p for _, p in exp_fills)
    exp_eq = 1000.0 + exp_pnl - exp_fees

    got = {
        "fills": [[f.order_id, float(f.price)] for f in result.fills],
        "final_pos": float(result.positions.iloc[-1, 0]),
        "fees": round(float(result.fees.sum()), 12),
        "equity": round(float(result.equity.iloc[-1]), 10),
    }
    exp = {
        "fills": exp_fills,
        "final_pos": exp_pos,
        "fees": round(exp_fees, 12),
        "equity": round(exp_eq, 10),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["equity"] += 0.5
    assert _first_diff(bad, exp) == "equity"

    _record(
        {
            "round": "AG327",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "runtime": runtime,
                "contract": contract.__name__,
                "side": side.name,
                "path": path,
                "close_mode": close_mode,
                "exit_seg": exit_seg,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("gap", (False, True))
def test_ag327_h2_reg_gap_oco_priority(request, runtime: str, gap: bool):
    from quantbt.core.orders import OrderCommand

    frame = _frame(OrderSide.BUY, OrderType.MARKET)
    frame.iloc[2, :4] = [92 if gap else 100, 100, 91, 93]
    frame.iloc[3, :4] = 93
    orders = tuple(
        OrderCommand(
            timestamp=INDEX[1],
            order_id=name,
            symbol=SYMBOL,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            price=level,
            qty=qty,
            oco_group_id="entries",
        )
        for name, level, qty in (("deep", 95.0, 2.0), ("near", 98.0, 1.0))
    )
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"),
        input_mode="orders",
        backend=runtime,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        use_funding=False,
    ).simulate(data={SYMBOL: frame}, order_commands=orders)
    (winner,) = res.fills
    expected = orders[0] if gap else orders[1]
    assert (winner.order_id, winner.qty, winner.price) == (expected.order_id, expected.qty, 92 if gap else 98)
    _record(
        {
            "round": "AG327",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"runtime": runtime, "gap": gap},
        }
    )


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag327_h3_invalid_initial_capital_rejected(request, runtime: str):
    with pytest.raises(ValueError, match="initial_capital|positive|capital"):
        QuantBTEndpoint.event_driven_chronological(
            chronology=ChronologicalOHLCV1(OPENING, "OHLC"),
            input_mode="orders",
            backend=runtime,
            initial_capital=-100.0,
            leverage=10.0,
            fee_rate=FEE,
            use_funding=False,
        )
    _record(
        {
            "round": "AG327",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"runtime": runtime},
            "expected": "ValueError",
        }
    )
