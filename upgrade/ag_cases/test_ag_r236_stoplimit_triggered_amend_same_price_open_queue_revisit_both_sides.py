"""AG236 independent audit: V4/V5 Python & Rust, both sides (long/short).
A stop-limit triggers on bar 2 gap (outside limit -> unfilled). A second resting
limit order (ord2) is AMENDED to the SAME price px(95) at amend_bar in (1, 2),
competing at bar 3 Open (capacity=1.0 lot) and bar 4 revisit (capacity=4.0 lots).
Verify single trigger (len==1), scarce Open queue winner vs bar 4 revisit fill,
exact fees (RATE=0.001), turnover, equity vs Decimal oracle, and post-fill bar 5
wick mutation prefix invariance!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261236.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python & rust).
"""
from __future__ import annotations

from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market, _run

SEED = 20261236
RATE = D("0.001")
INITIAL_CAPITAL = D("1000")


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _oracle_equity(fills: list[tuple[str, int, float, float]], mark_close: float) -> tuple[float, float, float]:
    """Independent Decimal ledger: returns (equity, total_fee, total_turnover)."""
    cash = INITIAL_CAPITAL
    qty = D("0")
    fee_sum = D("0")
    turnover = D("0")
    for _, _, q, p in fills:
        qd = D(str(q))
        pd_ = D(str(p))
        notional = abs(qd) * pd_
        fee = notional * RATE
        cash -= qd * pd_ + fee
        qty += qd
        fee_sum += fee
        turnover += notional
    eq = cash + qty * D(str(mark_close))
    return float(eq), float(fee_sum), float(turnover)


def _compare(got_trigs: int, got_eq: float, got_fee: float, got_to: float, exp_trigs: int, exp_eq: float, exp_fee: float, exp_to: float):
    assert got_trigs == exp_trigs, (got_trigs, exp_trigs)
    assert got_eq == pytest.approx(exp_eq, abs=1e-9), (got_eq, exp_eq)
    assert got_fee == pytest.approx(exp_fee, abs=1e-9), (got_fee, exp_fee)
    assert got_to == pytest.approx(exp_to, abs=1e-9), (got_to, exp_to)


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("amend_bar", [1, 2])
def test_ag236_h1_h2_h3_stoplimit_amend_same_price_open_queue_revisit_prefix(
    version: int, backend: str, side: int, amend_bar: int
):
    def px(p: float) -> float:
        return 100.0 + side * (p - 100.0)

    def bar(o, h, lo, c):
        return (px(o), max(px(h), px(lo)), min(px(h), px(lo)), px(c))

    def _exec(bar5_wick: float):
        # Bar 2: gaps to px(112) -> triggers stop_limit (trigger=px(110), limit=px(95)) without filling.
        # Bar 3: Open at px(95), scarce capacity=1.0 -> only 1 lot fills!
        # Bar 4: revisits px(95), capacity=4.0 -> remaining lots fill!
        # Bar 5: post-fill wick mutated to verify strict prefix invariance at iloc[4].
        frame = _market(
            FLAT,
            FLAT,
            bar(112, 112, 112, 112),
            bar(95, 96, 95, 95),
            bar(95, 96, 95, 95),
            bar(95, bar5_wick, 95, 95),
        )
        ord_side = OrderSide.BUY if side == 1 else OrderSide.SELL
        sl = _command(
            frame, 1, "sl", side=ord_side, kind=OrderType.STOP_LIMIT,
            qty=2, trigger_price=px(110), price=px(95), tif=TimeInForce.GTC,
        )
        ord2 = _command(
            frame, 1, "ord2", side=ord_side, kind=OrderType.LIMIT,
            qty=2, price=px(90), tif=TimeInForce.GTC,
        )
        amend = _command(
            frame, amend_bar, "amend_ord2", action=OrderAction.AMEND,
            target_order_id="ord2", side=ord_side, kind=OrderType.LIMIT, qty=2, price=px(95), tif=TimeInForce.GTC,
        )
        return frame, _run(frame, (sl, ord2, amend), version, backend, capacity=(0, 0, 5, 1, 4, 5), fee=float(RATE))

    frame1, r1 = _exec(100.0)
    _, r2 = _exec(130.0)

    lc = r1.metadata["chronology_lifecycle_v1"]
    trigs = lc[lc["event_name"] == "trigger"]["bar"].tolist()
    assert trigs == [2], trigs

    f1 = [(f.order_id, int(frame1.index.get_loc(f.timestamp)), float(f.qty) * side, float(f.price)) for f in r1.fills]
    f2 = [(f.order_id, int(frame1.index.get_loc(f.timestamp)), float(f.qty) * side, float(f.price)) for f in r2.fills]
    assert f1 == f2
    assert float(r1.equity.iloc[4]) == pytest.approx(float(r2.equity.iloc[4]), abs=1e-9)

    # Total filled MUST equal 4 signed lots (sl=2, ord2=2) at limit px(95)
    assert sum(q for _, _, q, _ in f1) == pytest.approx(4.0 * side, abs=1e-9)
    assert sum(q for o, _, q, _ in f1 if o == "sl") == pytest.approx(2.0 * side, abs=1e-9)
    assert sum(q for o, _, q, _ in f1 if o == "ord2") == pytest.approx(2.0 * side, abs=1e-9)
    assert all(p == pytest.approx(px(95), abs=1e-9) for _, _, _, p in f1)
    # Bar 3 scarce capacity == 1.0 lot strictly!
    bar3_qty = sum(abs(q) for _, b, q, _ in f1 if b == 3)
    assert bar3_qty == pytest.approx(1.0, abs=1e-9), f1

    exp_eq, exp_fee, exp_to = _oracle_equity(f1, float(frame1["close"].iloc[-1]))
    got_fee = sum(float(f.fee) for f in r1.fills)
    got_to = sum(abs(float(f.qty)) * float(f.price) for f in r1.fills)
    _compare(len(trigs), float(r1.equity.iloc[-1]), got_fee, got_to, 1, exp_eq, exp_fee, exp_to)

    with pytest.raises(AssertionError):
        _compare(len(trigs) + 1, float(r1.equity.iloc[-1]), got_fee, got_to, 1, exp_eq, exp_fee, exp_to)
    with pytest.raises(AssertionError):
        _compare(len(trigs), float(r1.equity.iloc[-1]), got_fee, got_to + 1.0, 1, exp_eq, exp_fee, exp_to)

    _record({
        "round": "AG236",
        "tag": "ENGINE",
        "v": version,
        "backend": backend,
        "side": side,
        "amend_bar": amend_bar,
        "triggers": trigs,
        "fills": f1,
        "fee": got_fee,
        "turnover": got_to,
        "equity": float(r1.equity.iloc[-1]),
    })
