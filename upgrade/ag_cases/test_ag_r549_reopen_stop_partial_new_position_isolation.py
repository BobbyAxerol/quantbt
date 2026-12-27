"""AG549. reopen stop partial new position isolation."""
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
    OrderSide,
    OrderType,
    TimeInForce,
)
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter as Session
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.preprocessor import PreparedMarketArrays

from tests.q12116.test_reopen_expiry import interrupted

SEED = 20261549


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
            "round": "AG549",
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


def _build_args(clock, side: int, *, bar6_px: float | None = None, new_qty: int = 0):
    df, entry, stop = interrupted(side, OrderType.STOP_LIMIT)
    if bar6_px is not None:
        bar6 = pd.DataFrame(
            [[bar6_px, bar6_px, bar6_px, bar6_px, 100.0]],
            index=[df.index[-1] + pd.Timedelta(hours=4)],
            columns=df.columns,
        )
        df = pd.concat([df, bar6])
    idx = df.index.as_unit("ns")
    px = df[["open"]].to_numpy()
    symbols = ("X",)
    market = PreparedMarketArrays(
        idx, symbols, px, px, px, np.zeros_like(px), np.zeros(len(idx), dtype=bool), "gtd-reopen-549"
    )
    # Bar 4 cap=3 (partial stop), bar 5 cap=5+new_qty (finish 2 residual + optional new_entry!)
    caps = [0, 5, 0, 0, 3, 5 + new_qty]
    if bar6_px is not None:
        caps.append(5)
    capacity = CandleFillCapacityV1(tuple((float(v),) for v in caps))
    args = dict(
        idx=idx, symbols=symbols, market_arrays=market, opens_arr=px, volumes_arr=px * 10,
        constraints=QuantityConstraints(symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1), leverages=np.ones(1), fee_rates=np.zeros(1),
        initial_capital=1000.0, maintenance_ratio=0.0, slippage=0.0, use_funding=False,
        chronology=clock(tuple((idx - pd.Timedelta(hours=4)).asi8.tolist()), "OHLC", fill_capacity=capacity),
        retain_terminal_orders=True,
        bar_input_policy=BarInputPolicyV1(16, 32),
    )
    return df, idx, entry, stop, args


def _run_session(clock, side: int, cut_bars: tuple[int, ...], new_qty: int, *, bar6_px: float | None = None, waiting: bool = False):
    df, idx, entry, stop, args = _build_args(clock, side, bar6_px=bar6_px, new_qty=new_qty)
    prior = replace(stop, order_id="first")
    active = replace(stop, action=OrderAction.REPLACE, target_order_id="first")
    stale = replace(
        stop, timestamp=idx[3], order_id="late", action=OrderAction.REPLACE,
        target_order_id="first", tif=TimeInForce.GTD, expires_at=idx[2],
    )
    if waiting:
        stale = replace(stale, parent_order_id="later", activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL)
    new_entry = None
    if new_qty > 0:
        new_entry = OrderCommand(
            timestamp=idx[5], order_id="reopen_new", symbol="X",
            side=entry.side, order_type=OrderType.MARKET, qty=float(new_qty),
        )
    schema = "test.reopen.ag549.v1"
    session = Session(**args)
    try:
        for i in range(len(idx)):
            if i == 1:
                session.schedule(i, (entry, prior, active))
            if i == 3:
                session.schedule(i, (stale,))
            if i == 5 and new_entry is not None:
                session.schedule(i, (new_entry,))
            session.process_bar(i)
            if i in cut_bars:
                packet = session.checkpoint_bar_inputs(caller_schema=schema, caller_state=bytes([i]))
                session.close()
                session, state = Session.restore_bar_inputs_checkpoint(
                    packet, expected_sha256=sha256(packet).digest(), caller_schema=schema, **args
                )
                assert state == bytes([i])
        session.finalize_bar_inputs()
        fills_out = [{"order_id": str(r.order_id), "px": float(r.price), "qty": int(r.qty)} for r in session.fills]
        rejects = [
            (str(e.order_id), str(e.target_order_id), int(e.metadata["reject_code"]))
            for e in session.events if e.event_name == "reject"
        ]
        return {
            "fills": fills_out,
            "rejects": [list(x) for x in rejects],
            "final_pos": int(session.pos_path[-1, 0]),
            "equity_final": float(session.equity_path[-1]),
        }
    finally:
        session.close()


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cut_mode", ["between_rej_fill", "between_partial_reopen"])
@pytest.mark.parametrize("new_qty", [0, 2])
def test_ag549_h1a_reopen_new_position_not_stolen_by_old_stop(
    request, clock, side: int, cut_mode: str, new_qty: int
):
    cuts = (3,) if cut_mode == "between_rej_fill" else (3, 4)
    got = _run_session(clock, side, cuts, new_qty)
    # Bar 5 price is 100 + side * 4; old stop closes remaining 2 lots ONLY, never touching reopen_new!
    exp_fills = [
        {"order_id": "entry", "px": 100.0, "qty": 5},
        {"order_id": "stop", "px": float(100 + side * 20), "qty": 3},
        {"order_id": "stop", "px": float(100 + side * 4), "qty": 2},
    ]
    if new_qty > 0:
        exp_fills.append({"order_id": "reopen_new", "px": float(100 + side * 4), "qty": new_qty})
    # Check both orders are present on bar 5 (order between stop residual & reopen_new sorted cleanly for check)
    got_norm = {**got, "fills": sorted(got["fills"], key=lambda r: (0 if r["order_id"] == "entry" else (1 if r["order_id"] == "stop" else 2), -r["qty"]))}
    exp = {
        "fills": exp_fills,
        "rejects": [["late", "first", 16]],
        "final_pos": new_qty * side,
        "equity_final": 1068.0,
    }
    assert _first_diff(got_norm, exp) is None, f"mismatch {_first_diff(got_norm, exp)}: got={got_norm} exp={exp}"

    mut = deepcopy(got_norm)
    mut["final_pos"] += 1
    assert _first_diff(mut, exp) == "root.final_pos"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"clock": clock.__name__, "side": side, "cut_mode": cut_mode, "new_qty": new_qty},
        "clock": {"cuts": list(cuts), "reopen_bar": 5},
        "got": got_norm,
        "exp": exp,
        "fills": got["fills"],
        "exits": [r for r in got["fills"] if r["order_id"] == "stop"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(r["qty"] for r in got["fills"]),
        "branch_evidence": {"old_stop_capped_at_2": True, "mut_check": "root.final_pos"},
    })


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag549_h1b_future_bar6_divergence_invariance(request, clock, side: int):
    d_lo, *_ = _build_args(clock, side, bar6_px=104.0, new_qty=0)
    d_hi, *_ = _build_args(clock, side, bar6_px=120.0, new_qty=0)
    assert float(d_lo.iloc[6, 3]) != float(d_hi.iloc[6, 3])
    got_lo = _run_session(clock, side, (3, 4), 0, bar6_px=104.0)
    got_hi = _run_session(clock, side, (3, 4), 0, bar6_px=120.0)
    assert _first_diff(got_lo, got_hi) is None
    mut = deepcopy(got_lo)
    mut["equity_final"] += 1.0
    assert _first_diff(mut, got_hi) == "root.equity_final"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"clock": clock.__name__, "side": side},
        "clock": {"future_bar": 6, "px": [104.0, 120.0]},
        "got": got_lo,
        "exp": got_hi,
        "fills": got_lo["fills"],
        "exits": [],
        "raw_row_count": len(got_lo["fills"]),
        "raw_total_lots": sum(r["qty"] for r in got_lo["fills"]),
        "branch_evidence": {"future_input_diff": True},
    })


@pytest.mark.parametrize("waiting", [False, True])
def test_ag549_h2_regression_checkpoint_around_trigger(request, waiting: bool):
    got = _run_session(ChronologicalOHLCV1, 1, (2, 3, 4), 0, waiting=waiting)
    assert got["final_pos"] == 0 and got["equity_final"] == 1068.0
    assert got["rejects"] == [["late", "first", 16]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"waiting": waiting},
        "clock": {"regression": "test_checkpoint_around_trigger_rejection_and_partial"},
        "got": got,
        "exp": {"final_pos": 0, "equity_final": 1068.0},
        "fills": got["fills"],
        "exits": [],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(r["qty"] for r in got["fills"]),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("bad_sha_mode", ["zero_digest", "wrong_schema"])
def test_ag549_h3_corrupt_checkpoint_guard(request, bad_sha_mode: str):
    _, idx, entry, stop, args = _build_args(ChronologicalOHLCV1, 1)
    schema = "test.reopen.ag549.v1"
    session = Session(**args)
    try:
        session.schedule(1, (entry, replace(stop, order_id="first")))
        session.process_bar(0)
        session.process_bar(1)
        session.process_bar(2)
        packet = session.checkpoint_bar_inputs(caller_schema=schema, caller_state=b"ok")
        exp_sha = b"\x00" * 32 if bad_sha_mode == "zero_digest" else sha256(packet).digest()
        exp_schema = schema if bad_sha_mode == "zero_digest" else "wrong.schema"
        with pytest.raises((ValueError, RuntimeError)) as exc:
            Session.restore_bar_inputs_checkpoint(
                packet, expected_sha256=exp_sha, caller_schema=exp_schema, **args
            )
        # Valid restore succeeds
        r, st = Session.restore_bar_inputs_checkpoint(
            packet, expected_sha256=sha256(packet).digest(), caller_schema=schema, **args
        )
        assert st == b"ok"
        r.close()
    finally:
        session.close()
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"bad_sha_mode": bad_sha_mode},
        "clock": {"guard": bad_sha_mode},
        "got": {"error": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"nearest_valid_restored": True},
    })
