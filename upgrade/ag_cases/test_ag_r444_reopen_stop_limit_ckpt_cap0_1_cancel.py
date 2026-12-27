"""AG444. Restore a triggered stop after a rejected replacement.
V4 cancels live inventory before the final match. V5 processes the cancel after the match."""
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
    OrderType,
    TimeInForce,
)
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter as Session
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.preprocessor import PreparedMarketArrays
from tests.q12116.test_reopen_expiry import interrupted

SEED = 20261444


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


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["v4", "v5"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cap4", [0, 1])
@pytest.mark.parametrize("cancel_mode", ["none", "cancel_first", "cancel_stop"])
def test_ag444_h1_cap0_1_limit_touch_reject_cancel_no_resurrect(
    request, clock, side: int, cap4: int, cancel_mode: str
):
    cancel_after = cancel_mode != "none"
    cancel_alias = "stop" if cancel_mode == "cancel_stop" else "first"
    df, entry, stop = interrupted(side, OrderType.STOP_LIMIT)
    limit_px = 100 - side * 6
    df = df.copy()
    df.iloc[4, :4] = [limit_px, limit_px, limit_px, limit_px]
    idx = df.index.as_unit("ns")
    px = df[["open"]].to_numpy()
    symbols = ("X",)
    market = PreparedMarketArrays(
        idx, symbols, px, px, px, np.zeros_like(px), np.zeros(len(idx), dtype=bool), "ag444-reopen"
    )
    capacity = CandleFillCapacityV1(tuple((float(v),) for v in (0, 5, 0, 0, cap4, 5)))
    args = dict(
        idx=idx, symbols=symbols, market_arrays=market, opens_arr=px, volumes_arr=px * 10,
        constraints=QuantityConstraints(symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1), leverages=np.ones(1), fee_rates=np.zeros(1),
        initial_capital=1000.0, maintenance_ratio=0.0, slippage=0.0, use_funding=False,
        chronology=clock(tuple((idx - pd.Timedelta(hours=4)).asi8.tolist()), "OHLC", fill_capacity=capacity),
        retain_terminal_orders=True, bar_input_policy=BarInputPolicyV1(16, 32),
    )
    prior = replace(stop, order_id="first")
    active = replace(stop, action=OrderAction.REPLACE, target_order_id="first")
    stale = replace(
        stop, timestamp=idx[3], order_id="late", action=OrderAction.REPLACE,
        target_order_id="first", tif=TimeInForce.GTD, expires_at=idx[2],
    )
    cancel_cmd = replace(
        stop, timestamp=idx[5], order_id="cx", action=OrderAction.CANCEL, target_order_id=cancel_alias
    )
    schema = "test.ag444.reopen.v1"
    session = Session(**args)
    try:
        for i in range(6):
            if i == 1:
                session.schedule(i, (entry, prior, active))
            if i == 3:
                session.schedule(i, (stale,))
            if i == 5 and cancel_after:
                session.schedule(i, (cancel_cmd,))
            session.process_bar(i)
            if i in (1, 3, 4):
                packet = session.checkpoint_bar_inputs(caller_schema=schema, caller_state=bytes([i]))
                session.close()
                session, state = Session.restore_bar_inputs_checkpoint(
                    packet, expected_sha256=sha256(packet).digest(), caller_schema=schema, **args
                )
                assert state == bytes([i])
        session.finalize_bar_inputs()

        exp_fills = [["entry", 5, 100.0]]
        if cap4:
            exp_fills.append(["stop", cap4, float(limit_px)])
        rem = 5 - cap4
        # Clock separation (V4 vs V5):
        # - Under ChronologicalOHLCV1 (v4): cancel scheduled at bar 5 (`idx[5]`) applies BEFORE
        #   bar-5 matching -> cancels `rem` cleanly (`cancel_events=1`, no resurrection, `pos[5]=rem*side`).
        # - Under CloseIngressOHLCV1 (v5): bar-5 `idx[5]` ingress executes AFTER bar-5 fill ->
        #   `rem` fills at `100 + side*4`, then cancel meets already-terminal order (`REJECT_UNKNOWN_ORDER=3`).
        canceled_live = cancel_after and (clock is ChronologicalOHLCV1)
        late_cancel_v5 = cancel_after and (clock is CloseIngressOHLCV1)
        if not canceled_live:
            exp_fills.append(["stop", rem, float(100 + side * 4)])
        exp_pos5 = rem * side if canceled_live else 0
        exp_rejects = [["late", "first", 16]]
        if late_cancel_v5:
            exp_rejects.append(["cx", cancel_alias, 3])

        got = {
            "fills": [[r.order_id, int(r.qty), float(r.price)] for r in session.fills],
            "rejects": [
                [e.order_id, e.target_order_id, int(e.metadata["reject_code"])]
                for e in session.events if e.event_name == "reject"
            ],
            "positions": [int(x) for x in session.pos_path[:, 0].tolist()],
            "cancel_events": sum(1 for e in session.events if e.event_name == "cancel" and e.order_id == "cx") if cancel_after else 0,
        }
        exp = {
            "fills": exp_fills,
            "rejects": exp_rejects,
            "positions": [0, 5 * side, 5 * side, 5 * side, rem * side, exp_pos5],
            "cancel_events": 1 if canceled_live else 0,
        }
        assert _first_diff(got, exp) is None

        _record({
            "round": "AG444", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
            "seed": SEED,
            "params": {"clock": clock.__name__, "side": side, "cap4": cap4, "cancel_after": cancel_after, "cancel_alias": cancel_alias},
            "got": got, "exp": exp,
        })
    finally:
        session.close()


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["v4", "v5"])
def test_ag444_h2_reg_original_reopen_checkpoint(request, clock):
    df, entry, stop = interrupted(1, OrderType.STOP_LIMIT)
    idx = df.index.as_unit("ns")
    px = df[["open"]].to_numpy()
    symbols = ("X",)
    market = PreparedMarketArrays(
        idx, symbols, px, px, px, np.zeros_like(px), np.zeros(len(idx), dtype=bool), "gtd-reopen"
    )
    capacity = CandleFillCapacityV1(tuple((float(v),) for v in (0, 5, 0, 0, 3, 5)))
    args = dict(
        idx=idx, symbols=symbols, market_arrays=market, opens_arr=px, volumes_arr=px * 10,
        constraints=QuantityConstraints(symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1), leverages=np.ones(1), fee_rates=np.zeros(1),
        initial_capital=1000.0, maintenance_ratio=0.0, slippage=0.0, use_funding=False,
        chronology=clock(tuple((idx - pd.Timedelta(hours=4)).asi8.tolist()), "OHLC", fill_capacity=capacity),
        retain_terminal_orders=True, bar_input_policy=BarInputPolicyV1(16, 32),
    )
    prior = replace(stop, order_id="first")
    active = replace(stop, action=OrderAction.REPLACE, target_order_id="first")
    stale = replace(stop, timestamp=idx[3], order_id="late", action=OrderAction.REPLACE,
                    target_order_id="first", tif=TimeInForce.GTD, expires_at=idx[2])
    session = Session(**args)
    try:
        for i in range(6):
            if i == 1:
                session.schedule(i, (entry, prior, active))
            if i == 3:
                session.schedule(i, (stale,))
            session.process_bar(i)
            if i in (2, 3, 4):
                pkt = session.checkpoint_bar_inputs(caller_schema="test.reopen.v1", caller_state=bytes([i]))
                session.close()
                session, _ = Session.restore_bar_inputs_checkpoint(
                    pkt, expected_sha256=sha256(pkt).digest(), caller_schema="test.reopen.v1", **args
                )
        session.finalize_bar_inputs()
        assert [(r.order_id, r.price) for r in session.fills] == [("entry", 100), ("stop", 120), ("stop", 104)]
        assert session.equity_path[-1] == 1068
        _record({
            "round": "AG444", "test_id": request.node.nodeid, "kind": "regression",
            "tag": "ENGINE", "seed": SEED, "params": {"clock": clock.__name__},
        })
    finally:
        session.close()


@pytest.mark.parametrize("mutation", ["resurrect_after_cancel", "drop_reject_event"])
def test_ag444_h3_negative_oracle_mutations(request, mutation: str):
    exp = {
        "fills": [["entry", 5, 100.0]],
        "rejects": [["late", "first", 16]],
        "positions": [0, 5, 5, 5, 5, 5],
    }
    bad = deepcopy(exp)
    if mutation == "resurrect_after_cancel":
        bad["fills"].append(["stop", 5, 104.0])
        assert _first_diff(bad, exp) == "fills"
    else:
        bad["rejects"] = []
        assert _first_diff(bad, exp) == "rejects"
    _record({
        "round": "AG444", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
