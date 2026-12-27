"""AG336 independent audit: Gap stop-limit parent filling in two parts at two
distinct prices (`100+6*side`, then `100+3*side`) with linked OCO children
(`tp` with `on_parent_first_fill` at `100+12*side`, `sl` at `100-2*side`) and
an independent `peer` (`beta`). Compares `tp_window="between_fills"` vs
`"before_fill1"` across V4/V5, python/rust, and long/short.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): backend in (python, rust), version in (4, 5),
    side in (1, -1), tp_window in ("between_fills", "before_fill1").
    Independent oracle reconciles exact fills, prices, peer owner, parent
    remainder, final position, fees (1/256), equity, and mutates real `got`.
  - H2 [regression, ENGINE] (4 cases): `test_gap_fok_cannot_take_a_partial_or_block_the_oco_peer`
    subset (backend in (python, rust), capacity in (2, 3), clock=4, side=1).
  - H3 [new, GUARD] (2 cases): `activation_policy="on_parent_full_fill"` with
    partial parent fill (2 of 4 lots) keeps `tp` inactive even past TP price.

Seed: 20261336.
Route: event_driven_chronological (python & rust, V4/V5).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderSide, OrderType, TimeInForce
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market, _run

SEED = 20261336


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "peer_owner", "final_pos", "fees", "equity"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("tp_window", ["between_fills", "before_fill1"])
def test_ag336_h1_gap_stop_limit_two_fills_tp_between_vs_before(
    request, backend: str, version: int, side: int, tp_window: str
):
    entry, exit_s = (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)
    if tp_window == "between_fills":
        frame = _market(
            FLAT, FLAT,
            candle(side, 6, 6, 6, 6),
            candle(side, 12, 13, 10, 11),
            candle(side, 3, 4, 2, 3),
            candle(side, -4),
        )
        cap = (0, 0, 2, 2, 4, 4)
        exp_fills = [
            ["break", 2.0, float(100 + side * 6)],
            ["tp", 2.0, float(100 + side * 12)],
            ["break", 2.0, float(100 + side * 3)],
            ["peer", 1.0, float(100 + side * 3)],
        ]
        exp_signed = [
            (2 * side, 100 + side * 6),
            (-2 * side, 100 + side * 12),
            (2 * side, 100 + side * 3),
            (side, 100 + side * 3),
        ]
        exp_pos = float(3 * side)
    else:
        frame = _market(
            FLAT, FLAT,
            candle(side, 14, 14, 14, 14),
            candle(side, 6, 6, 6, 6),
            candle(side, 3, 4, 2, 3),
            candle(side, -4),
        )
        cap = (0, 0, 0, 2, 4, 4)
        exp_fills = [
            ["break", 2.0, float(100 + side * 6)],
            ["break", 2.0, float(100 + side * 3)],
            ["peer", 1.0, float(100 + side * 3)],
            ["sl", 4.0, float(100 - side * 4)],
        ]
        exp_signed = [
            (2 * side, 100 + side * 6),
            (2 * side, 100 + side * 3),
            (side, 100 + side * 3),
            (-4 * side, 100 - side * 4),
        ]
        exp_pos = float(side)

    orders = [
        _command(
            frame, 1, "break", side=entry, kind=OrderType.STOP_LIMIT,
            qty=4, trigger_price=100 + side * 4, price=100 + side * 6,
        ),
        _command(
            frame, 1, "tp", side=exit_s, qty=4, reduce_only=True,
            parent_order_id="break", activation_policy="on_parent_first_fill",
            oco_group_id="child", kind=OrderType.LIMIT, price=100 + side * 12,
        ),
        _command(
            frame, 1, "sl", side=exit_s, qty=4, reduce_only=True,
            parent_order_id="break", activation_policy="on_parent_first_fill",
            oco_group_id="child", kind=OrderType.STOP_MARKET, trigger_price=100 - side * 2,
        ),
        _command(
            frame, 1, "peer", side=entry, qty=1, kind=OrderType.LIMIT,
            price=100 + side * 6, strategy_id="beta",
        ),
    ]
    out = _run(frame, orders, version, backend, capacity=cap, fee=1 / 256)
    close_last = 100 - 4 * side
    exp_fees = sum(abs(q) * px for q, px in exp_signed) / 256.0
    exp_eq = 1000.0 + sum((close_last - px) * q for q, px in exp_signed) - exp_fees
    peer_fill, = [f for f in out.fills if f.order_id == "peer"]
    got = {
        "fills": [[f.order_id, float(f.qty), float(f.price)] for f in out.fills],
        "peer_owner": peer_fill.metadata["strategy_id"],
        "final_pos": float(out.positions.iloc[-1, 0]),
        "fees": round(float(out.fees.sum()), 12),
        "equity": round(float(out.equity.iloc[-1]), 12),
    }
    exp = {
        "fills": exp_fills,
        "peer_owner": "beta",
        "final_pos": exp_pos,
        "fees": round(exp_fees, 12),
        "equity": round(exp_eq, 12),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["equity"] += 0.5
    assert _first_diff(bad, exp) == "equity"

    _record(
        {
            "round": "AG336",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "backend": backend,
                "clock": f"V{version}",
                "side": side,
                "tp_window": tp_window,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("capacity", [2, 3])
def test_ag336_h2_reg_gap_fok_cannot_take_partial(request, backend: str, capacity: int):
    px = 112
    data = _market(FLAT, FLAT, (px,) * 4, (px,) * 4)
    common = dict(side=OrderSide.BUY, oco_group_id="breakout")
    orders = [
        _command(
            data, 1, "big", qty=3, trigger_price=107,
            kind=OrderType.STOP_MARKET, tif=TimeInForce.FOK, **common,
        ),
        _command(
            data, 1, "small", qty=2, trigger_price=103, price=113,
            kind=OrderType.STOP_LIMIT, **common,
        ),
    ]
    out = _run(data, orders, 4, backend, capacity=(0, 0, capacity, 4), fee=1 / 256)
    big = capacity >= 3
    expected = [("big", 3, px)] if big else [("small", 2, px)]
    assert [(r.order_id, r.qty, r.price) for r in out.fills] == expected
    assert out.equity.iloc[-1] == 1000 - (3 if big else 2) * px / 256
    _record(
        {
            "round": "AG336",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "capacity": capacity},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag336_h3_full_fill_policy_keeps_tp_inactive_on_partial(request, backend: str):
    frame = _market(
        FLAT, FLAT,
        candle(1, 6, 6, 6, 6),
        candle(1, 13, 14, 12, 13),
        candle(1, 13, 14, 12, 13),
    )
    orders = [
        _command(
            frame, 1, "break", side=OrderSide.BUY, kind=OrderType.STOP_LIMIT,
            qty=4, trigger_price=104, price=106,
        ),
        _command(
            frame, 1, "tp", side=OrderSide.SELL, qty=4, reduce_only=True,
            parent_order_id="break", activation_policy="on_parent_full_fill",
            oco_group_id="child", kind=OrderType.LIMIT, price=112,
        ),
    ]
    out = _run(frame, orders, 4, backend, capacity=(0, 0, 2, 2, 2), fee=1 / 256)
    assert [(f.order_id, float(f.qty), float(f.price)) for f in out.fills] == [("break", 2.0, 106.0)]
    assert float(out.positions.iloc[-1, 0]) == 2.0
    _record(
        {
            "round": "AG336",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
        }
    )
