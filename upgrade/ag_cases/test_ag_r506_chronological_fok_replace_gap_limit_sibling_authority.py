"""AG506. FOK replacement at a gap and cancellation of a reduce-only sibling."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.event import (
    REJECT_FOK_INSUFFICIENT_QUANTITY,
    REJECT_INSUFFICIENT_MARGIN,
    REJECT_MIN_NOTIONAL_AT_FILL,
    REJECT_UNKNOWN_ORDER,
)
from quantbt.core.orders import OrderAction
from quantbt.core.preprocessor import PreparedMarketArrays
from quantbt.core.schema import OrderSide, OrderType, TimeInForce
from quantbt.preparation.models import PreparedMarket
from tests.q12116.test_chronological_input_funding_replacement import (
    IDX,
    OPENINGS,
    SYMBOL,
    endpoint,
    frame,
    place,
)

SEED = 20261506


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["V4", "V5"])
@pytest.mark.parametrize("gap_px", [129, 130])
@pytest.mark.parametrize("cap2", [1, 2])
def test_ag506_h1a_fok_replace_gap_limit_and_sibling_authority(
    request, runtime: str, clock, gap_px: int, cap2: int
):
    cap3 = 3 - cap2
    data = frame([100.0, 100.0, float(gap_px), 100.0, 100.0])
    data.loc[IDX[3], ["open", "high", "low", "close"]] = [131.0, 135.0, 131.0, 131.0]
    capacity = CandleFillCapacityV1(((0.0,), (2.0,), (float(cap2),), (float(cap3),), (2.0,)))
    entry = place(1, "entry", qty=2.0)
    tp = place(1, "tp", OrderSide.SELL, 2.0, order_type=OrderType.LIMIT, price=131.0, reduce_only=True)
    prior = place(2, "prior", OrderSide.SELL, 1.0, tif=TimeInForce.IOC, reduce_only=True)
    repl = place(
        2, "repl", OrderSide.SELL, 1.0,
        order_type=OrderType.LIMIT, price=130.0, tif=TimeInForce.FOK,
        reduce_only=True, action=OrderAction.REPLACE, target_order_id="tp",
    )
    sib4 = place(4, "sib4", OrderSide.SELL, 1.0, tif=TimeInForce.IOC, reduce_only=True)
    res = endpoint(runtime, clock, capacity=capacity, use_funding=False).simulate(
        data=data, symbols=[SYMBOL], order_commands=(entry, tp, prior, repl, sib4),
    )
    got_fills = [[f.order_id, float(f.qty), float(f.price)] for f in res.fills]
    events = res.metadata["chronology_lifecycle_v1"]
    rej_rows = events.loc[events["event_name"] == "reject"]
    got_rejects = {
        str(r["order_id"]): int(r["reject_code"])
        for _, r in rej_rows.iterrows()
    }
    repl_fills = (gap_px >= 130) and (cap2 >= 2)
    if repl_fills:
        exp_fills = [["entry", 2.0, 100.0], ["prior", 1.0, float(gap_px)], ["repl", 1.0, 130.0]]
        assert "repl" not in got_rejects
    else:
        exp_fills = [["entry", 2.0, 100.0], ["prior", 1.0, float(gap_px)], ["tp", 1.0, 131.0]]
        assert got_rejects["repl"] == REJECT_FOK_INSUFFICIENT_QUANTITY
        assert not ((events["event_name"] == "replace") & (events["order_id"] == "tp")).any()
    assert got_fills == exp_fills
    sib_rows = events.loc[events["order_id"] == "sib4"]
    sib_cancel = sib_rows.loc[sib_rows["event_name"] == "cancel"]
    assert not sib_cancel.empty
    sib_code = int(sib_cancel.iloc[-1]["reject_code"])
    assert sib_code == 5
    sib_cmd = res.metadata["command_report"].set_index("order_id").loc["sib4"]
    assert str(sib_cmd["lifecycle_order_status"]) == "CANCELED"
    assert float(res.positions.iloc[-1, 0]) == 0.0
    # Independent fee + PnL oracle (fee_rate=0.001, capital=10_000)
    gross_pnl = sum((px - 100.0) * qty for oid, qty, px in exp_fills if oid != "entry")
    total_fee = sum(0.001 * px * qty for _, qty, px in exp_fills)
    exp_equity = 10_000.0 + gross_pnl - total_fee
    got_equity = float(res.equity.iloc[-1])
    assert got_equity == pytest.approx(exp_equity)
    _record(
        {
            "round": "AG506",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"runtime": runtime, "clock": clock.__name__, "gap_px": gap_px, "cap2": cap2, "cap3": cap3},
            "clock": {"entry_bar": 1, "replace_bar": 2, "tp_bar": 3, "sib_bar": 4},
            "currency": "quote_float",
            "got": {
                "fills": got_fills,
                "rejects": got_rejects,
                "sib4_status": str(sib_cmd["lifecycle_order_status"]),
                "sib4_cancel_code": sib_code,
                "equity": got_equity,
            },
            "exp": {"fills": exp_fills, "repl_fills": repl_fills, "sib4_cancel_code": 5, "equity": exp_equity},
        }
    )


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["V4", "V5"])
@pytest.mark.parametrize("gap_px", [129, 130])
def test_ag506_h1b_checkpoint_restore_and_post_cutoff_divergence(request, clock, gap_px: int):
    def build_data(bar3_high: float):
        d = frame([100.0, 100.0, float(gap_px), 100.0, 100.0])
        if bar3_high >= 131.0:
            d.loc[IDX[3], ["open", "high", "low", "close"]] = [131.0, bar3_high, 131.0, 131.0]
        return d

    def source(d, stop: int):
        prices = [d[[name]].to_numpy()[:stop] for name in ("open", "high", "low", "close", "volume")]
        market = PreparedMarket(
            IDX.asi8[:stop], (SYMBOL,), *prices,
            np.zeros((stop, 1)), np.zeros(stop, dtype=bool), f"ag506-{gap_px}-{d.loc[IDX[3], 'high']}",
        )
        return market, clock(OPENINGS[:stop], "OHLC")

    d_fill = build_data(135.0)
    d_miss = build_data(100.0)
    assert not d_fill.equals(d_miss)

    market, profile = source(d_fill, 3)
    arrays = PreparedMarketArrays(
        IDX[:3], market.symbols, market.closes, market.highs, market.lows,
        market.funding_rates, market.funding_event_mask, market.fingerprint,
    )
    args = dict(
        idx=IDX[:3], symbols=market.symbols, market_arrays=arrays, opens_arr=market.opens,
        volumes_arr=market.volumes,
        constraints=QuantityConstraints(market.symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1), leverages=np.ones(1), fee_rates=np.array([0.001]),
        initial_capital=1000.0, maintenance_ratio=0.0, slippage=0.0, use_funding=False,
        chronology=profile, retain_terminal_orders=True, bar_input_policy=BarInputPolicyV1(16, 32),
    )
    entry = place(1, "entry")
    tp = place(1, "tp", OrderSide.SELL, order_type=OrderType.LIMIT, price=131.0, reduce_only=True)
    repl = place(
        2, "new", OrderSide.SELL, qty=2.0, action=OrderAction.REPLACE, target_order_id="tp",
        order_type=OrderType.LIMIT, price=130.0, tif=TimeInForce.FOK, reduce_only=True,
    )
    root = RustReactiveSessionAdapter(**args)
    try:
        root.process_bar(0)
        root.schedule(1, (entry, tp))
        root.process_bar(1)
        root.schedule(2, (repl,))
        root.process_bar(2)
        schema = "test.ag506.checkpoint.v1"
        pkt = root.checkpoint_bar_inputs(caller_schema=schema, caller_state=b"ag506")
        cold, state = RustReactiveSessionAdapter.restore_bar_inputs_checkpoint(
            pkt, expected_sha256=sha256(pkt).digest(), caller_schema=schema, **args,
        )
        ctrl, _ = RustReactiveSessionAdapter.restore_bar_inputs_checkpoint(
            pkt, expected_sha256=sha256(pkt).digest(), caller_schema=schema, **args,
        )
        try:
            assert state == b"ag506"
            full_fill, prof_fill = source(d_fill, len(IDX))
            full_miss, prof_miss = source(d_miss, len(IDX))
            for owner in (root, cold):
                owner.append_bar_inputs(full_fill, prof_fill, expected_generation=0)
                owner.process_bar(len(IDX) - 1)
                owner.finalize_bar_inputs()
            ctrl.append_bar_inputs(full_miss, prof_miss, expected_generation=0)
            ctrl.process_bar(len(IDX) - 1)
            ctrl.finalize_bar_inputs()
            warm_fills = [[r.order_id, float(r.price)] for r in root.fills]
            cold_fills = [[r.order_id, float(r.price)] for r in cold.fills]
            ctrl_fills = [[r.order_id, float(r.price)] for r in ctrl.fills]
            assert warm_fills == cold_fills == [["entry", 100.0], ["tp", 131.0]]
            assert ctrl_fills == [["entry", 100.0]]
            assert warm_fills != ctrl_fills
            reject, = [r for r in cold.events if r.event_name == "reject"]
            assert (reject.order_id, reject.target_order_id, reject.metadata["reject_code"]) == (
                "new", "tp", REJECT_FOK_INSUFFICIENT_QUANTITY,
            )
            mutated = deepcopy(warm_fills)
            mutated[1][1] += 1.0
            diff = _first_diff(mutated, warm_fills)
            assert diff
        finally:
            cold.close()
            ctrl.close()
    finally:
        root.close()
    _record(
        {
            "round": "AG506",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"clock": clock.__name__, "gap_px": gap_px, "cut_bar": 2},
            "clock": {"checkpoint_bar": 2, "divergent_bar": 3},
            "currency": "quote_float",
            "got": {
                "warm_fills": warm_fills,
                "cold_fills": cold_fills,
                "ctrl_no_hit_fills": ctrl_fills,
                "post_cut_inputs_differ": True,
                "mutation_diff": diff,
            },
            "exp": {"warm_fills": [["entry", 100.0], ["tp", 131.0]], "ctrl_no_hit_fills": [["entry", 100.0]]},
        }
    )


@pytest.mark.parametrize("remaining", [0.0, 1.0])
def test_ag506_h2_regression_fok_replace_priority(request, remaining: float):
    data = frame([100.0, 100.0, 100.0, 100.0, 90.0])
    data.loc[IDX[3], "high"] = 130.0
    working = place(1, "tp", OrderSide.SELL, 2.0, order_type=OrderType.LIMIT, price=130.0, reduce_only=True)
    earlier = place(2, "priority", OrderSide.SELL, tif=TimeInForce.IOC, reduce_only=True)
    req = place(
        2, "replace", OrderSide.SELL, tif=TimeInForce.FOK, reduce_only=True,
        action=OrderAction.REPLACE, target_order_id="tp",
    )
    later = place(2, "later", tif=TimeInForce.IOC)
    capacity = CandleFillCapacityV1(((0.0,), (2.0,), (1.0 + remaining,), (2.0,), (2.0,)))
    res = endpoint("rust", ChronologicalOHLCV1, capacity=capacity, use_funding=False).simulate(
        data=data, symbols=[SYMBOL], order_commands=(place(1, "entry", qty=2.0), working, earlier, req, later),
    )
    got_fills = [[f.order_id, float(f.qty)] for f in res.fills]
    exp_fills = [["entry", 2.0], ["priority", 1.0], ["replace" if remaining else "tp", 1.0]]
    assert got_fills == exp_fills
    outcome = res.metadata["command_report"].set_index("order_id").loc["replace"]
    got_code = int(outcome["reject_code"])
    assert got_code == (0 if remaining else REJECT_FOK_INSUFFICIENT_QUANTITY)
    _record(
        {
            "round": "AG506",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"remaining": remaining},
            "clock": {"replace_bar": 2},
            "currency": "quote_float",
            "got": {"fills": got_fills, "replace_reject_code": got_code},
            "exp": {"fills": exp_fills, "replace_reject_code": 0 if remaining else REJECT_FOK_INSUFFICIENT_QUANTITY},
        }
    )


@pytest.mark.parametrize(
    "cause,exp_code",
    [
        ("notional", REJECT_MIN_NOTIONAL_AT_FILL),
        ("target_filled", REJECT_UNKNOWN_ORDER),
    ],
)
def test_ag506_h3_guard_explicit_reject_codes(request, cause: str, exp_code: int):
    data = frame([100.0, 120.0, 100.0, 100.0, 90.0])
    data.loc[IDX[3], "high"] = 130.0
    if cause == "target_filled":
        data.loc[IDX[2], ["open", "high", "close"]] = 130.0
    working = place(1, "tp", OrderSide.SELL, order_type=OrderType.LIMIT, price=130.0, reduce_only=True)
    replacement = place(
        2, "replace", OrderSide.SELL, qty=1.0, order_type=OrderType.MARKET, price=None,
        action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK,
    )
    market = endpoint("rust", ChronologicalOHLCV1, use_funding=False, min_notional=110.0 if cause == "notional" else 0.0)
    res = market.simulate(data=data, symbols=[SYMBOL], order_commands=(place(1, "entry"), working, replacement))
    journal = res.metadata["chronology_lifecycle_v1"]
    reject, = journal.query("event_name == 'reject' and order_id == 'replace'")["reject_code"]
    assert int(reject) == exp_code
    assert not (journal.event_name == "replace").any()
    _record(
        {
            "round": "AG506",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"cause": cause},
            "clock": {"replace_bar": 2},
            "currency": "quote_float",
            "got": {"reject_code": int(reject)},
            "exp": {"reject_code": exp_code},
        }
    )
