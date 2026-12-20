"""AG286 independent audit: After stop-limit partial fill (3/5 @ bar 4) and a
rejected REPLACE (`late`, reject_code=16 @ bar 3), cancel using the OLD alias
(`first`) vs the never-accepted alias (`late`) vs no cancel (`None`), either
BEFORE the price return (bar 5, cap=0) or AT the price return (bar 6, cap=5).
Checkpoint and cold-restore around reject & partial (`i in (2, 3, 4)`).

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): clock in (ChronologicalOHLCV1, CloseIngressOHLCV1),
    side in (-1, 1), cancel_target in ('first', 'late', None), cancel_bar in (5, 6).
    * Old alias 'first' resolves to live stop-limit 'stop' and cancels remaining 2 lots
      before bar-6 return if submitted on bar 5 or at bar 6 Open. Both the
      marked remainder and a fill at the final price give equity=1000+68-fees.
      At bar 6 Close, the fill has consumed the remaining order.
    * Never-accepted alias 'late' rejects cancel, leaving 'stop' alive to fill remaining
      2 lots @ 100+4*side on bar 6 (final pos=0, equity=1000+68-fees), IDENTICAL to None.
    * Trigger fires strictly once; negative mutations ('fills', 'equity') pinpoint cleanly.
  - H2 [ENGINE] (regression, 4 cases): Baseline `test_reopen_stop_checkpoint` parity
    across side in (-1, 1), waiting in (False, True).
  - H3 [GUARD] (new, 1 case): Corrupted `expected_sha256` on restore raises ValueError.

Seed: 20261286.
Route: `RustReactiveSessionAdapter` bar-input checkpoint/restore (`WT=True` only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderAction,
    OrderActivationPolicy,
    OrderCommand,
    OrderType,
    TimeInForce,
)
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter as Session
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.preprocessor import PreparedMarketArrays
from tests.q12116.test_reopen_expiry import interrupted

SEED = 20261286
FEE_RATE = 1.0 / 256.0


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _session_args(df, clock, caps, fee_rate):
    idx = df.index.as_unit("ns")
    px = df[["open"]].to_numpy()
    symbols = ("X",)
    market = PreparedMarketArrays(
        idx, symbols, px, px, px, np.zeros_like(px), np.zeros(len(idx), dtype=bool), "gtd-reopen",
    )
    return idx, dict(
        idx=idx,
        symbols=symbols,
        market_arrays=market,
        opens_arr=px,
        volumes_arr=px * 10,
        constraints=QuantityConstraints(symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1),
        leverages=np.ones(1),
        fee_rates=np.array([fee_rate], dtype=float),
        initial_capital=1000.0,
        maintenance_ratio=0.0,
        slippage=0.0,
        use_funding=False,
        chronology=clock(
            tuple((idx - pd.Timedelta(hours=4)).asi8.tolist()),
            "OHLC",
            fill_capacity=CandleFillCapacityV1(tuple((float(v),) for v in caps)),
        ),
        retain_terminal_orders=True,
        bar_input_policy=BarInputPolicyV1(16, 32),
    )


def _extend_7bars(side: int):
    df0, entry, stop = interrupted(side, OrderType.STOP_LIMIT)
    # Insert flat bar 5 (100 - 14*side, cap=0) between bar 4 (100 + 20*side, cap=3) and return bar (100 + 4*side, cap=5)
    t5 = df0.index[4] + pd.Timedelta(hours=4)
    t6 = t5 + pd.Timedelta(hours=4)
    vals = list(df0["open"].tolist())
    vals7 = vals[:5] + [100.0 - 14.0 * side, vals[5]]
    idx7 = pd.DatetimeIndex([*df0.index[:5], t5, t6])
    df7 = pd.DataFrame(
        {"open": vals7, "high": vals7, "low": vals7, "close": vals7, "volume": [1000.0] * 7},
        index=idx7,
    )
    return df7, entry, stop


def _first_diff(got: dict, exp: dict):
    if got["fills"] != exp["fills"]:
        return "fills"
    if got["pos_path"] != exp["pos_path"]:
        return "pos_path"
    if abs(got["equity"] - exp["equity"]) > 1e-9:
        return "equity"
    if got["trigger_count"] != exp["trigger_count"]:
        return "trigger_count"
    return None


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cancel_target", ["first", "late", None])
@pytest.mark.parametrize("cancel_bar", [5, 6])
def test_ag286_h1_old_alias_vs_never_accepted_cancel_and_restore(
    request, clock, side: int, cancel_target, cancel_bar: int
):
    df, entry, stop = _extend_7bars(side)
    idx, args = _session_args(df, clock, (0, 5, 0, 0, 3, 0, 5), FEE_RATE)
    prior = replace(stop, order_id="first")
    active = replace(stop, action=OrderAction.REPLACE, target_order_id="first")
    stale = replace(
        stop, timestamp=idx[3], order_id="late", action=OrderAction.REPLACE,
        target_order_id="first", tif=TimeInForce.GTD, expires_at=idx[2],
    )
    cxl = (
        OrderCommand(timestamp=idx[cancel_bar], order_id="cxl", action=OrderAction.CANCEL, target_order_id=cancel_target)
        if cancel_target is not None else None
    )
    schema = "test.ag286.v1"
    session = Session(**args)
    try:
        for i in range(7):
            if i == 1:
                session.schedule(i, (entry, prior, active))
            if i == 3:
                session.schedule(i, (stale,))
            if cxl is not None and i == cancel_bar:
                session.schedule(i, (cxl,))
            session.process_bar(i)
            if i in (2, 3, 4):
                packet = session.checkpoint_bar_inputs(caller_schema=schema, caller_state=bytes([i]))
                session.close()
                session, state = Session.restore_bar_inputs_checkpoint(
                    packet, expected_sha256=sha256(packet).digest(), caller_schema=schema, **args
                )
                assert state == bytes([i])
        session.finalize_bar_inputs()

        got = {
            "fills": [(r.order_id, float(r.price), float(r.qty)) for r in session.fills],
            "pos_path": [int(x) for x in session.pos_path[:, 0].tolist()],
            "equity": float(session.equity_path[-1]),
            "trigger_count": sum(1 for e in session.events if e.event_name == "trigger"),
        }
        rej = [e for e in session.events if e.event_name == "reject"]
        assert any(e.order_id == "late" and e.target_order_id == "first" and e.metadata["reject_code"] == 16 for e in rej)
    finally:
        session.close()

    # V4 (ChronologicalOHLCV1): bar-6 cancel arrives at bar-6 OPEN (before bar-6 fill).
    # V5 (CloseIngressOHLCV1): bar-6 cancel arrives at bar-6 CLOSE (after bar-6 fill).
    canceled_ok = cancel_target == "first" and (cancel_bar == 5 or clock is ChronologicalOHLCV1)
    # Verify explicit reject events: 'late' replace always rejects (code=16);
    # 'cxl' rejects (code=3) when targeting never-accepted 'late' OR when V5 arrives after bar-6 fill.
    exp_rejs = [("late", "first", 16)]
    if cancel_target == "late" or (cancel_target == "first" and cancel_bar == 6 and clock is CloseIngressOHLCV1):
        exp_rejs.append(("cxl", cancel_target, 3))
    assert [(e.order_id, e.target_order_id, e.metadata["reject_code"]) for e in rej] == exp_rejs
    # Pure independent oracle derived from tape
    exp_fills = [("entry", 100.0, 5.0), ("stop", 100.0 + side * 20.0, 3.0)]
    if not canceled_ok:
        exp_fills.append(("stop", 100.0 + side * 4.0, 2.0))
    fees = sum(px * qty for _, px, qty in exp_fills) * FEE_RATE
    # Terminal close mark is 100 + side * 4; unrealized PnL on remaining 2 lots is 2 * 4 = 8
    exp = {
        "fills": exp_fills,
        "pos_path": [0, 5 * side, 5 * side, 5 * side, 2 * side, 2 * side, 2 * side if canceled_ok else 0],
        "equity": 1000.0 + 3.0 * 20.0 + 2.0 * 4.0 - fees,
        "trigger_count": 1,
    }
    diff = _first_diff(got, exp)
    # Note: if cancel_bar==6 and cancel_target=='first' cancels before bar-6 fill, record exact behavior
    assert diff is None, (clock.__name__, side, cancel_target, cancel_bar, diff, got, exp)

    mut_pins = None
    if clock is ChronologicalOHLCV1 and side == 1 and cancel_target == "late" and cancel_bar == 5:
        m_fill = deepcopy(got)
        m_fill["fills"].pop()
        assert _first_diff(m_fill, exp) == "fills"
        m_eq = deepcopy(got)
        m_eq["equity"] -= 1.0
        assert _first_diff(m_eq, exp) == "equity"
        mut_pins = {"drop_fill": "fills", "equity_minus_1": "equity"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG286",
        "kind": "new",
        "tag": "ENGINE",
        "clock": clock.__name__,
        "side": side,
        "cancel_target": cancel_target,
        "cancel_bar": cancel_bar,
        "fill_count": len(got["fills"]),
        "final_pos": got["pos_path"][-1],
        "equity": round(got["equity"], 6),
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("waiting", [False, True])
def test_ag286_h2_baseline_reopen_checkpoint_regression(request, side: int, waiting: bool):
    df, entry, stop = interrupted(side, OrderType.STOP_LIMIT)
    idx, args = _session_args(df, CloseIngressOHLCV1, (0, 5, 0, 0, 3, 5), 0.0)
    prior = replace(stop, order_id="first")
    active = replace(stop, action=OrderAction.REPLACE, target_order_id="first")
    stale = replace(
        stop, timestamp=idx[3], order_id="late", action=OrderAction.REPLACE,
        target_order_id="first", tif=TimeInForce.GTD, expires_at=idx[2],
    )
    if waiting:
        stale = replace(stale, parent_order_id="later", activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL)
    schema = "test.reopen.v1"
    session = Session(**args)
    try:
        for i in range(6):
            if i == 1:
                session.schedule(i, (entry, prior, active))
            if i == 3:
                session.schedule(i, (stale,))
            session.process_bar(i)
            if i in (2, 3, 4):
                packet = session.checkpoint_bar_inputs(caller_schema=schema, caller_state=bytes([i]))
                session.close()
                session, state = Session.restore_bar_inputs_checkpoint(
                    packet, expected_sha256=sha256(packet).digest(), caller_schema=schema, **args
                )
                assert state == bytes([i])
        session.finalize_bar_inputs()
        assert [(r.order_id, r.price) for r in session.fills] == [
            ("entry", 100), ("stop", 100 + side * 20), ("stop", 100 + side * 4),
        ]
        assert session.equity_path[-1] == 1068
    finally:
        session.close()
    _record({"test_id": request.node.nodeid, "round": "AG286", "kind": "regression", "tag": "ENGINE", "side": side, "waiting": waiting})


def test_ag286_h3_corrupted_checkpoint_digest_guard(request):
    df, entry, stop = interrupted(1, OrderType.STOP_LIMIT)
    idx, args = _session_args(df, CloseIngressOHLCV1, (0, 5, 0, 0, 3, 5), 0.0)
    session = Session(**args)
    try:
        session.schedule(1, (entry, stop))
        session.process_bar(1)
        packet = session.checkpoint_bar_inputs(caller_schema="test.ag286.v1", caller_state=b"x")
    finally:
        session.close()
    d = sha256(packet).digest()
    bad_digest = bytes([d[0] ^ 0xFF]) + d[1:]
    with pytest.raises(ValueError, match="callback checkpoint SHA256 differs"):
        Session.restore_bar_inputs_checkpoint(
            packet, expected_sha256=bad_digest, caller_schema="test.ag286.v1", **args
        )
    _record({"test_id": request.node.nodeid, "round": "AG286", "kind": "new", "tag": "GUARD", "guard": "corrupted_checkpoint_sha256"})
