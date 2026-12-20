"""AG256 independent audit: Fill-OCO partial 1 lot retires the sibling, then on
the NEXT bar (gap price, capacity=1) BOTH a REPLACE targeting the retired
sibling AND an independent IOC order (owner 'beta') arrive! Permute command
order on bar 3 ('replace_first', 'ioc_first', 'control_no_replace') across
V4/V5, python/rust, and sign in (1, -1). Verify exact reject code
(REJECT_UNKNOWN_ORDER), owner attribution, working_qty==0 on retired sibling,
independent IOC fills exact 1 lot on bar 3, 'first' fills 1 on bar 2 + 3 on
bar 4, exact Decimal fees/turnover/equity, and negative comparator check.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261256.
Route: tests.q12116.test_r3_b_chronology (QuantBTEndpoint.event_driven_chronological).
"""
from __future__ import annotations

from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from quantbt.core.event import REJECT_UNKNOWN_ORDER
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

RATE = 1 / 256


def _ledger(res, frame, expected):
    got = [
        (int(frame.index.get_loc(f.timestamp)), f.order_id, int(f.signed_qty), int(f.price))
        for f in res.fills
    ]
    assert got == expected, (got, expected)
    assert int(res.positions.iloc[-1, 0]) == sum(q for _, _, q, _ in expected)
    fees = sum(abs(q) * p for _, _, q, p in expected) * RATE
    assert float(res.fees.sum()) == pytest.approx(fees, abs=1e-12)
    last_close = float(frame["close"].iloc[-1])
    assert float(res.equity.iloc[-1]) == pytest.approx(
        1000.0 - sum(q * p for _, _, q, p in expected) - fees + int(res.positions.iloc[-1, 0]) * last_close,
        abs=1e-12,
    )

SEED = 20261256


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("cap4", [1, 4], ids=["cap4_1_first_wins", "cap4_4_ioc_gets_1"])
@pytest.mark.parametrize("order", ["replace_first", "ioc_first", "control_no_replace"])
def test_ag256_h1_h2_h3_oco_partial_1lot_replace_retired_sibling_same_bar_ioc(
    version: int, backend: str, sign: int, cap4: int, order: str
):
    side = OrderSide.BUY if sign > 0 else OrderSide.SELL
    px = 100 - sign * 4
    gap = 100 - sign * 8
    frame = _market(FLAT, FLAT, (px,) * 4, FLAT, (gap,) * 4, (gap,) * 4)
    linked = dict(side=side, kind=OrderType.LIMIT, qty=4, oco_group_id="pair")
    a = _command(frame, 1, "first", price=px, strategy_id="alpha", **linked)
    b = _command(frame, 1, "second", price=gap, strategy_id="alpha", **linked)

    replace_dead = _command(
        frame, 4, "rep_dead", action=OrderAction.REPLACE, target_order_id="second",
        price=gap, strategy_id="alpha", **linked,
    )
    indep_ioc = _command(
        frame, 4, "indep_ioc", side=side, kind=OrderType.LIMIT, price=gap, qty=2,
        tif=TimeInForce.IOC, strategy_id="beta",
    )

    if order == "replace_first":
        bar3 = [replace_dead, indep_ioc]
    elif order == "ioc_first":
        bar3 = [indep_ioc, replace_dead]
    else:
        bar3 = [indep_ioc]

    # Bar 2 capacity=1 (first gets 1 lot -> retires 'second').
    # Bar 3 FLAT (rep_dead rejected; indep_ioc waits for bar 4 open).
    # Bar 4 gap capacity=cap4 (1 -> resting 'first' takes 1, IOC gets 0; 4 -> 'first' takes 3, IOC gets 1!).
    # Bar 5 gap capacity=8 (any remaining 'first' lots fill).
    res = _run(frame, [a, b, *bar3], version, backend, capacity=(0, 4, 1, 0, cap4, 8), fee=RATE)
    audit = _commands(res)

    if order != "control_no_replace":
        assert int(audit.loc["rep_dead", "reject_code"]) == REJECT_UNKNOWN_ORDER
    assert float(audit.loc["second", "working_qty"]) == 0.0

    if cap4 == 1:
        exp_fills = [(2, "first", sign * 1, px), (4, "first", sign * 1, gap), (5, "first", sign * 2, gap)]
        exp_ioc = 0.0
    else:
        exp_fills = [(2, "first", sign * 1, px), (4, "first", sign * 3, gap), (4, "indep_ioc", sign * 1, gap)]
        exp_ioc = 1.0

    _ledger(res, frame, exp_fills)
    got_fills = [
        (int(frame.index.get_loc(f.timestamp)), f.order_id, int(f.signed_qty), int(f.price))
        for f in res.fills
    ]
    assert got_fills == exp_fills
    exp_turnover = sum(abs(q) * p for _, _, q, p in exp_fills)
    got_turnover = sum(abs(q) * p for _, _, q, p in got_fills)
    assert got_turnover == exp_turnover
    exp_fee = D(exp_turnover) * D(str(RATE))
    assert float(res.fees.sum()) == pytest.approx(float(exp_fee), abs=1e-12)

    assert float(audit.loc["indep_ioc", "fill_qty"]) == exp_ioc
    assert float(audit.loc["first", "fill_qty"]) == 4.0

    # Negative comparator: blaming 'second' for bar-4 fill fails!
    with pytest.raises(AssertionError):
        _ledger(res, frame, [exp_fills[0], (4, "second", exp_fills[1][2], gap), *exp_fills[2:]])

    _record({
        "round": "AG256",
        "tag": "ENGINE+GUARD",
        "version": version,
        "backend": backend,
        "sign": sign,
        "cap4": cap4,
        "order": order,
        "turnover": got_turnover,
        "fee": float(res.fees.sum()),
        "equity": float(res.equity.iloc[-1]),
    })
