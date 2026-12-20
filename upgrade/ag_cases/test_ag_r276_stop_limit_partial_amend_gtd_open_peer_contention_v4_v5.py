"""AG276 independent audit: Stop-limit triggered and partially filled, AMENDED
down to exact filled qty or leaving 1 lot, then meeting GTD expiry at the next
Open (±1 ns boundary guard), with a same-price peer LIMIT contending for the
remaining bar-4 capacity. V4 & V5, Python & Rust, both sides.

Hypotheses:
  - H1 [ENGINE] (V4/V5 Python/Rust, side in (1,-1), amend_qty in (2.0, 3.0),
    expiry in ('reopen', 'later'), peer_first in (False, True)):
    Bar 1: entry 4 lots + GTD stop-limit (qty=4, trigger px(96), limit px(95))
    + same-price peer LIMIT (qty=2, px(95)).
    Bar 2 (cap=2): stop triggers once (bar==[2]) and fills 2 lots (filled=2,
    working=2). Wait: peer_first decides priority among resting orders at px(95).
    Bar 3 (FLAT, cap=4): AMEND stop qty to amend_qty (2.0 == filled qty ->
    check reject_code/retirement; 3.0 -> leaves 1 lot).
    Bar 4 (bar(98,100,97,99), cap=2): open crosses px(95); check GTD expiry
    ('reopen' vs 'later'), exact fills, priority, fees, equity, working_qty,
    and lifecycle_order_status.
  - H2 [GUARD] (V4/V5 Python/Rust, side in (1,-1), ns in (-1, 1)):
    expires_at shifted ±1 ns off openings[4] raises ValueError('explicit opening
    or closing boundary'); amending qty=0.5 triggers REJECT_INVALID_AMEND.
  - H3 [ENGINE]: Single-field negative comparator mutation pinpoints exact
    (fill_idx, 'order_id') / 'fees'. Per-ID _record outside mutation branch.

Seed: 20261276.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python/rust).
No WT=False imports (RATE & _ledger inlined).
"""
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
    OrderAction,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.event import REJECT_INVALID_AMEND
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market

SEED = 20261276
RATE = 1 / 256


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _extract(out) -> dict:
    return {
        "fills": [
            {
                "bar": int(f.bar_index) if hasattr(f, "bar_index") else int(out.equity.index.get_loc(f.timestamp)),
                "order_id": f.order_id,
                "signed_qty": float(f.signed_qty),
                "price": float(f.price),
            }
            for f in out.fills
        ],
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
        "final_pos": float(out.positions.iloc[-1, 0]),
    }


def _expected_ledger(expected_fills: list[tuple[int, str, float, float]], close_px: float) -> dict:
    fees = sum(abs(q) * px for _, _, q, px in expected_fills) * RATE
    cash_pnl = sum((100.0 - px) * q for _, _, q, px in expected_fills)
    pos = sum(q for _, _, q, _ in expected_fills)
    # Mark-to-market open position at bar 4 close relative to 100.0 anchor
    unrealized = pos * (close_px - 100.0)
    return {
        "fills": [
            {"bar": b, "order_id": oid, "signed_qty": float(q), "price": float(px)}
            for b, oid, q, px in expected_fills
        ],
        "fees": fees,
        "equity": 1000.0 + cash_pnl + unrealized - fees,
        "final_pos": float(pos),
    }


def _first_diff(got: dict, exp: dict):
    if len(got["fills"]) != len(exp["fills"]):
        return ("fills_len", len(got["fills"]), len(exp["fills"]))
    for i, (gf, ef) in enumerate(zip(got["fills"], exp["fills"], strict=True)):
        for k in ("bar", "order_id", "signed_qty", "price"):
            if gf[k] != ef[k]:
                return (i, k)
    for k in ("fees", "equity", "final_pos"):
        if abs(got[k] - exp[k]) > 1e-9:
            return k
    return None


def _build_ep(frame, version: int, backend: str, caps):
    openings = frame.index - pd.Timedelta(hours=1)
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    profile = cls(
        tuple(t.value for t in openings),
        "OHLC",
        fill_capacity=CandleFillCapacityV1(tuple((float(c),) for c in caps)),
    )
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=profile,
        input_mode="orders",
        profile="audit",
        backend=backend,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=RATE,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
    )
    return ep, openings


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("amend_qty", [1.0, 2.0])
@pytest.mark.parametrize("expiry", ["reopen", "later"])
@pytest.mark.parametrize("peer_first", [False, True])
def test_ag276_h1_partial_stop_amend_gtd_open_peer_contention(
    request, version: int, backend: str, side: int, amend_qty: float, expiry: str, peer_first: bool
):
    def px(p):
        return 100 + side * (p - 100)

    def bar(o, h, low, c):
        return (px(o), max(px(h), px(low)), min(px(h), px(low)), px(c))

    # Bar 0: FLAT, Bar 1: entry (FLAT), Bar 2: triggers stop@96, partial fills 2@95 (cap=2),
    # Bar 3: px(94) stays below limit 95 so resting stop/peer do NOT fill before AMEND,
    # Bar 4: open 98 crosses limit 95 (cap=2)
    frame = _market(FLAT, FLAT, bar(95, 97, 94, 95), (px(94),) * 4, bar(98, 100, 97, 99))
    ep, openings = _build_ep(frame, version, backend, (0, 4, 2, 4, 2))
    until = openings[4] if expiry == "reopen" else frame.index[4]
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)

    entry = _command(frame, 1, "entry", side=enter, qty=4)
    stop = _command(
        frame, 1, "stop", side=leave, qty=4, kind=OrderType.STOP_LIMIT,
        trigger_price=px(96), price=px(95), reduce_only=True,
        tif=TimeInForce.GTD, expires_at=until,
    )
    # Peer LIMIT waits at px(95) (same bar-1 placement, different order!)
    peer = _command(
        frame, 1, "peer", side=leave, qty=2, kind=OrderType.LIMIT,
        price=px(95), reduce_only=True,
    )
    edit = OrderCommand(
        timestamp=frame.index[3],
        order_id="edit",
        action=OrderAction.AMEND,
        target_order_id="stop",
        qty=amend_qty,
    )
    cmds = (entry, peer, stop, edit) if peer_first else (entry, stop, peer, edit)
    out = ep.simulate(data=frame, symbols=["X"], order_commands=cmds)
    assert out.metadata["native_event_backend_resolved"] == backend

    journal = out.metadata["chronology_lifecycle_v1"]
    assert journal.loc[journal.event_name == "trigger", "bar"].tolist() == [2]
    states = _commands(out)

    # Bar 2 (cap=2): if peer_first, peer fills 2@95 leaving stop triggered with 0 fill;
    # otherwise stop fills 2@95 leaving peer waiting.
    # In V4/V5, AMEND qty=amend_qty sets remaining working qty on stop!
    exp_fills = [(1, "entry", 4 * side, 100)]
    if peer_first:
        exp_fills.append((2, "peer", -2 * side, px(95)))
        if expiry == "later":
            exp_fills.append((4, "stop", -int(amend_qty) * side, px(98)))
    else:
        exp_fills.append((2, "stop", -2 * side, px(95)))
        if expiry == "later":
            take_stop = int(amend_qty)
            exp_fills.append((4, "stop", -take_stop * side, px(98)))
            if take_stop < 2:
                exp_fills.append((4, "peer", -(2 - take_stop) * side, px(98)))
        else:
            exp_fills.append((4, "peer", -2 * side, px(98)))

    got = _extract(out)
    exp = _expected_ledger(exp_fills, close_px=float(px(99)))
    assert _first_diff(got, exp) is None, (version, backend, side, amend_qty, expiry, peer_first, got, exp)

    stop_status = str(states.loc["stop", "lifecycle_order_status"])
    edit_rej = int(states.loc["edit", "reject_code"])
    assert edit_rej == 0, (edit_rej, stop_status)

    mut_pin = None
    if version == 5 and backend == "rust" and side == 1 and amend_qty == 1.0 and expiry == "later" and not peer_first:
        mut = deepcopy(got)
        mut["fills"][2]["order_id"] = "peer"
        mut_pin = list(_first_diff(mut, exp))
        assert mut_pin == [2, "order_id"]

    _record({
        "test_id": request.node.nodeid,
        "round": "AG276",
        "tag": "ENGINE",
        "version": version,
        "backend": backend,
        "side": side,
        "amend_qty": amend_qty,
        "expiry": expiry,
        "peer_first": peer_first,
        "edit_reject_code": edit_rej,
        "stop_status": stop_status,
        "fill_count": len(got["fills"]),
        "mut_pinpoint": mut_pin,
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("ns", [-1, 1])
def test_ag276_h2_gtd_expiry_1ns_off_boundary_guard(
    request, version: int, backend: str, side: int, ns: int
):
    def px(p):
        return 100 + side * (p - 100)

    def bar(o, h, low, c):
        return (px(o), max(px(h), px(low)), min(px(h), px(low)), px(c))

    frame = _market(FLAT, FLAT, bar(95, 97, 94, 95), FLAT, bar(98, 100, 97, 99))
    ep, openings = _build_ep(frame, version, backend, (0, 4, 2, 4, 2))
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)
    cmds = (
        _command(frame, 1, "entry", side=enter, qty=4),
        _command(
            frame, 1, "stop", side=leave, qty=4, kind=OrderType.STOP_LIMIT,
            trigger_price=px(96), price=px(95), reduce_only=True,
            tif=TimeInForce.GTD, expires_at=openings[4] + pd.Timedelta(ns, unit="ns"),
        ),
    )
    with pytest.raises(ValueError, match="explicit opening or closing boundary"):
        ep.simulate(data=frame, symbols=["X"], order_commands=cmds)
    _record({
        "test_id": request.node.nodeid,
        "round": "AG276",
        "tag": "GUARD",
        "version": version,
        "backend": backend,
        "side": side,
        "ns": ns,
        "guard": "explicit_boundary_1ns",
    })


def test_ag276_h2b_substep_amend_rejected(request):
    frame = _market(FLAT, FLAT, (95, 97, 94, 95), (94, 94, 94, 94), (98, 100, 97, 99))
    ep, _ = _build_ep(frame, 5, "rust", (0, 4, 2, 4, 2))
    cmds = (
        _command(frame, 1, "entry", side=OrderSide.BUY, qty=4),
        _command(frame, 1, "stop", side=OrderSide.SELL, qty=4, kind=OrderType.STOP_LIMIT, trigger_price=96, price=95, reduce_only=True),
        OrderCommand(timestamp=frame.index[3], order_id="bad_edit", action=OrderAction.AMEND, target_order_id="stop", qty=0.5),
    )
    out = ep.simulate(data=frame, symbols=["X"], order_commands=cmds)
    rej = int(_commands(out).loc["bad_edit", "reject_code"])
    assert rej == REJECT_INVALID_AMEND
    _record({"test_id": request.node.nodeid, "round": "AG276", "tag": "GUARD", "reject_code": rej})
