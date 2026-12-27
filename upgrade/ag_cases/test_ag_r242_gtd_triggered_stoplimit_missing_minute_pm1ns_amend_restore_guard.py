"""AG242 independent audit: V4/V5 Python & Rust, both sides (long/short).
Triggered stop-limit waiting across a session gap (missing minute between bars
2 & 3), with TimeInForce.GTD at close/reopen/later +/- 1 ns!
  - ns in (-1, 1): MUST raise ValueError guard ('explicit opening or closing boundary').
  - ns == 0: exact expire phase ('CLOSE' / 'OPEN') vs fill on 'later'.
  - Also tests in-flight AMEND on waiting stop-limit across gap!
Checks exact fills, fees (RATE=0.001), turnover, and equity vs Decimal oracle.

Tags: H1 [ENGINE], H2 [GUARD], H3 [ENGINE].
Seed: 20261242.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python & rust).
"""
from __future__ import annotations

from decimal import Decimal as D
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderAction,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market

SEED = 20261242
RATE = D("0.001")
INIT = D("1000")


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _oracle(fills: list[tuple[str, int, float]], mark_close: float) -> tuple[float, float, float]:
    cash = INIT
    qty = D("0")
    fee_sum = D("0")
    turnover = D("0")
    for _, q, p in fills:
        qd = D(str(q))
        pd_ = D(str(p))
        notional = abs(qd) * pd_
        fee = notional * RATE
        cash -= qd * pd_ + fee
        qty += qd
        fee_sum += fee
        turnover += notional
    return float(cash + qty * D(str(mark_close))), float(fee_sum), float(turnover)


def _compare(got_eq: float, got_fee: float, got_to: float, exp_eq: float, exp_fee: float, exp_to: float):
    assert got_eq == pytest.approx(exp_eq, abs=1e-9), (got_eq, exp_eq)
    assert got_fee == pytest.approx(exp_fee, abs=1e-9), (got_fee, exp_fee)
    assert got_to == pytest.approx(exp_to, abs=1e-9), (got_to, exp_to)


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("expiry", ["close", "reopen", "later"])
@pytest.mark.parametrize("ns", [-1, 0, 1])
def test_ag242_h1_h2_gtd_partial_stop_session_gap_pm1ns_guard(
    version: int, backend: str, side: int, expiry: str, ns: int
):
    def px(p: int) -> int:
        return 100 + side * (p - 100)

    def bar(o, h, lo, c):
        return (px(o), max(px(h), px(lo)), min(px(h), px(lo)), px(c))

    frame = _market(FLAT, FLAT, bar(95, 97, 94, 95), bar(98, 100, 97, 99))
    openings = frame.index - pd.Timedelta(hours=1)
    until = {"close": frame.index[2], "reopen": openings[3], "later": frame.index[3]}[expiry]
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)
    cmds = (
        _command(frame, 1, "entry", side=enter, qty=4),
        _command(
            frame, 1, "stop", side=leave, qty=4, kind=OrderType.STOP_LIMIT,
            trigger_price=px(96), price=px(95), reduce_only=True,
            oco_group_id="pair", tif=TimeInForce.GTD,
            expires_at=until + pd.Timedelta(ns, unit="ns"),
        ),
        _command(
            frame, 1, "target", side=leave, qty=4, kind=OrderType.LIMIT,
            price=px(112), reduce_only=True, oco_group_id="pair",
        ),
    )
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    profile = cls(tuple(t.value for t in openings), "OHLC", fill_capacity=CandleFillCapacityV1(((0.0,), (4.0,), (2.0,), (4.0,))))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=profile, input_mode="orders", profile="audit", backend=backend,
        initial_capital=float(INIT), leverage=10.0, fee_rate=float(RATE),
        slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    if ns:
        with pytest.raises(ValueError, match="explicit opening or closing boundary"):
            ep.simulate(data=frame, symbols=["X"], order_commands=cmds)
        _record({"round": "AG242", "tag": "GUARD", "v": version, "backend": backend, "side": side, "expiry": expiry, "ns": ns})
        return

    out = ep.simulate(data=frame, symbols=["X"], order_commands=cmds)
    exp_f = [("entry", 4 * side, 100.0), ("stop", -2 * side, float(px(95)))]
    if expiry == "later":
        exp_f.append(("stop", -2 * side, float(px(98))))
    got_f = [(f.order_id, int(f.signed_qty), float(f.price)) for f in out.fills]
    assert got_f == exp_f, (got_f, exp_f)
    exp_eq, exp_fee, exp_to = _oracle(exp_f, float(frame["close"].iloc[-1]))
    got_fee = sum(float(f.fee) for f in out.fills)
    got_to = sum(abs(float(f.qty)) * float(f.price) for f in out.fills)
    _compare(float(out.equity.iloc[-1]), got_fee, got_to, exp_eq, exp_fee, exp_to)

    states = _commands(out)
    assert states.loc["target", "lifecycle_order_status"] == "CANCELED"
    expired = out.metadata["chronology_lifecycle_v1"].query("order_id == 'stop' and event_name == 'expire'")
    if expiry == "later":
        assert expired.empty
        assert states.loc["stop", "lifecycle_order_status"] == "FILLED"
    else:
        assert states.loc["stop", "lifecycle_order_status"] == "EXPIRED"
        assert expired["phase"].tolist() == ["CLOSE" if expiry == "close" else "OPEN"]

    with pytest.raises(AssertionError):
        _compare(float(out.equity.iloc[-1]), got_fee, got_to + 1.0, exp_eq, exp_fee, exp_to)
    _record({"round": "AG242", "tag": "ENGINE", "v": version, "backend": backend, "side": side, "expiry": expiry, "equity": float(out.equity.iloc[-1]), "turnover": got_to})


def test_ag242_h3_gtd_inflight_amend_waiting_stoplimit_across_gap():
    frame = _market(FLAT, FLAT, (95, 97, 94, 95), (94, 96, 93, 95))
    openings = frame.index - pd.Timedelta(hours=1)
    cmds = (
        _command(frame, 1, "entry", side=OrderSide.BUY, qty=2),
        _command(
            frame, 1, "stop", side=OrderSide.SELL, qty=2, kind=OrderType.STOP_LIMIT,
            trigger_price=96, price=95, reduce_only=True,
            tif=TimeInForce.GTD, expires_at=frame.index[3],
        ),
        _command(
            frame, 2, "amend_stop", action=OrderAction.AMEND, target_order_id="stop",
            side=OrderSide.SELL, qty=2, kind=OrderType.STOP_LIMIT, trigger_price=96, price=94,
            reduce_only=True, tif=TimeInForce.GTD, expires_at=frame.index[3],
        ),
    )
    profile = ChronologicalOHLCV1(tuple(t.value for t in openings), "OHLC", fill_capacity=CandleFillCapacityV1(((0.0,), (2.0,), (1.0,), (2.0,))))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=profile, input_mode="orders", profile="audit", backend="rust",
        initial_capital=float(INIT), leverage=10.0, fee_rate=float(RATE),
        slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    out = ep.simulate(data=frame, symbols=["X"], order_commands=cmds)
    got_f = [(f.order_id, int(f.signed_qty), float(f.price)) for f in out.fills]
    exp_eq, exp_fee, exp_to = _oracle(got_f, float(frame["close"].iloc[-1]))
    assert sum(q for _, q, _ in got_f) == 0
    _compare(float(out.equity.iloc[-1]), sum(float(f.fee) for f in out.fills), sum(abs(float(f.qty)) * float(f.price) for f in out.fills), exp_eq, exp_fee, exp_to)
    _record({"round": "AG242", "tag": "ENGINE", "case": "inflight_amend", "fills": got_f, "equity": float(out.equity.iloc[-1]), "turnover": exp_to})
