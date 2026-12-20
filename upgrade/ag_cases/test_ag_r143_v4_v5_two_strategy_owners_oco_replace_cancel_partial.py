"""AG143 independent audit: TWO distinct strategy_id owners ('strat_alpha', 'strat_beta')
sharing the SAME oco_group_id='exit_oco' across V4 (ChronologicalOHLCV1) and V5 (CloseIngressOHLCV1),
Python & Rust: REPLACE on alpha, wrong-owner CANCEL from beta, partial fill via CandleFillCapacityV1,
right-owner CANCEL/fill, per-owner sibling isolation, fees, and equity.

Separately tests strategy_margin_plan shared oco_group_id guard vs isolated control.

Goal: quantbt-ag-a535935-r142-r147 (GOAL_AG142_147_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261143.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderAction,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    StrategyCapitalV1,
    StrategyMarginPlanV1,
    TimeInForce,
)
from quantbt.api.strategy_margin import validate_request
from quantbt.core.candle_capacity import CandleFillCapacityV1
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _fills, _market, _run

SEED = 20261143


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_owner_summary(actual: tuple[float, float, float], expected: tuple[float, float, float]) -> None:
    """Shared comparator for (final_equity, total_fees, final_position)."""
    for idx, label in enumerate(("equity", "fees", "position")):
        assert actual[idx] == pytest.approx(expected[idx], abs=1e-10), (
            f"{label} mismatch: actual={actual[idx]} expected={expected[idx]}"
        )


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag143_h1_two_strategy_owners_same_oco_replace_wrong_cancel_partial(version: int, backend: str):
    """H1: Two distinct strategy_ids share oco_group_id='exit_oco':
      - bar 1: strat_alpha BUY 3, strat_beta BUY 2; both attach TP/SL with oco_group_id='exit_oco'
      - bar 2: strat_alpha REPLACEs a_tp -> a_tp_v2 @ 106 (same oco_group_id='exit_oco');
               strat_beta sends WRONG-OWNER CANCEL on a_tp_v2 (MUST NOT cancel alpha's order!)
      - bar 3 (capacity=2): a_tp_v2 fills PARTIAL 2 lots @ 106; remaining 1 lot active; beta untouched
      - bar 4 (capacity=3): strat_alpha cancels a_tp_v2? Wait: test BOTH right-owner cancel of remaining 1 lot
               AND beta's b_tp filling 2 lots @ 110 canceling ONLY b_sl!"""
    frame = _market(
        FLAT,                         # bar 0
        FLAT,                         # bar 1: entries + OCO TP/SL
        (100., 102., 99., 100.),      # bar 2: alpha replaces a_tp->a_tp_v2 @ 106; beta tries wrong-owner cancel
        (105., 107., 104., 105.),     # bar 3: cap=2 -> a_tp_v2 fills partial 2 @ 106 (b_tp @ 110 untouched)
        (109., 112., 108., 110.),     # bar 4: alpha right-owner cancels a_tp_v2; b_tp fills 2 @ 110 & cancels b_sl
    )
    fee_rate = 1 / 256
    orders = (
        # Bar 1 entries
        _command(frame, 1, "a_entry", strategy_id="strat_alpha", side=OrderSide.BUY, qty=3.0),
        _command(frame, 1, "b_entry", strategy_id="strat_beta", side=OrderSide.BUY, qty=2.0),
        # Bar 1 OCO brackets sharing exact same name 'exit_oco'
        _command(frame, 1, "a_tp", strategy_id="strat_alpha", side=OrderSide.SELL, qty=3.0,
                 kind=OrderType.LIMIT, price=108.0, reduce_only=True, oco_group_id="exit_oco"),
        _command(frame, 1, "a_sl", strategy_id="strat_alpha", side=OrderSide.SELL, qty=3.0,
                 kind=OrderType.STOP_MARKET, trigger_price=90.0, reduce_only=True, oco_group_id="exit_oco"),
        _command(frame, 1, "b_tp", strategy_id="strat_beta", side=OrderSide.SELL, qty=2.0,
                 kind=OrderType.LIMIT, price=110.0, reduce_only=True, oco_group_id="exit_oco"),
        _command(frame, 1, "b_sl", strategy_id="strat_beta", side=OrderSide.SELL, qty=2.0,
                 kind=OrderType.STOP_MARKET, trigger_price=88.0, reduce_only=True, oco_group_id="exit_oco"),
        # Bar 2: alpha replaces a_tp -> a_tp_v2 @ 106, same oco_group_id
        _command(frame, 2, "a_tp_v2", strategy_id="strat_alpha", side=OrderSide.SELL, qty=3.0,
                 kind=OrderType.LIMIT, price=106.0, reduce_only=True,
                 action=OrderAction.REPLACE, target_order_id="a_tp", oco_group_id="exit_oco"),
        # Bar 2: beta sends wrong-owner CANCEL targeting a_tp_v2!
        OrderCommand(timestamp=frame.index[2], symbol="X", order_id="b_bad_cxl",
                     strategy_id="strat_beta", action=OrderAction.CANCEL, target_order_id="a_tp_v2"),
        # Bar 4: alpha cancels its own remaining a_tp_v2 (1 lot left after partial 2 on bar 3)
        OrderCommand(timestamp=frame.index[4], symbol="X", order_id="a_ok_cxl",
                     strategy_id="strat_alpha", action=OrderAction.CANCEL, target_order_id="a_tp_v2"),
    )
    out = _run(frame, orders, version, backend, capacity=(0, 5, 5, 2, 5), fee=fee_rate)
    got = [(f.order_id, f.metadata.get("strategy_id"), float(f.qty), float(f.price)) for f in out.fills]

    # Record exact runtime behavior for transparent inspection
    states = _commands(out)
    journal = out.metadata["chronology_lifecycle_v1"]
    _record({
        "round": "AG143", "v": version, "backend": backend,
        "fills": got,
        "b_bad_cxl_outcome": str(states.loc["b_bad_cxl", "command_outcome"]) if "b_bad_cxl" in states.index else "ABSENT",
        "a_tp_v2_status": str(states.loc["a_tp_v2", "lifecycle_order_status"]) if "a_tp_v2" in states.index else "ABSENT",
        "b_sl_status": str(states.loc["b_sl", "lifecycle_order_status"]) if "b_sl" in states.index else "ABSENT",
        "equity": float(out.equity.iloc[-1]),
    })

    # Assert strict ownership & partial fill invariants:
    # 1. Both entries fill cleanly
    assert got[0] == ("a_entry", "strat_alpha", 3.0, 100.0)
    assert got[1] == ("b_entry", "strat_beta", 2.0, 100.0)
    # 2. Wrong-owner cancel MUST NOT cancel alpha's order; b_bad_cxl MUST be rejected or ineffective
    assert states.loc["b_bad_cxl", "command_outcome"] == "REJECTED", (
        f"wrong-owner cancel was not rejected: {states.loc['b_bad_cxl'].to_dict()}"
    )
    # 3. Partial fill of 2 lots on a_tp_v2 @ 106 (bar 3 cap=2) leaves beta untouched
    assert ("a_tp_v2", "strat_alpha", 2.0, 106.0) in got, f"missing partial alpha fill: {got}"
    # 4. Beta's b_tp fills 2 @ 110 on bar 4 and cancels ONLY b_sl
    assert ("b_tp", "strat_beta", 2.0, 110.0) in got, f"beta tp did not fill: {got}"
    assert states.loc["b_sl", "lifecycle_order_status"] == "CANCELED"
    # 5. Version-specific bar-4 timing:
    #    - V4 cancels remaining 1 lot at bar-4 open (fill=2, cancel=1, net pos=+1 marked @ 110)
    #    - V5 fills remaining 1 lot @ bar-4 open=109 BEFORE bar-4-close cancel (fill=3, cancel=0, a_ok_cxl REJECTED code=3, net pos=0)
    if version == 4:
        assert float(states.loc["a_tp_v2", "fill_qty"]) == 2.0
        assert float(states.loc["a_tp_v2", "cancelled_qty"]) == 1.0
        exp_fills = [(3.0, 100.0), (2.0, 100.0), (2.0, 106.0), (2.0, 110.0)]
        exp_fees = sum(q * p for q, p in exp_fills) * fee_rate
        exp_eq = 1000.0 + 32.0 + 10.0 - exp_fees
        exp_pos = 1.0
    else:
        assert ("a_tp_v2", "strat_alpha", 1.0, 109.0) in got
        assert states.loc["a_ok_cxl", "command_outcome"] == "REJECTED"
        assert float(states.loc["a_tp_v2", "fill_qty"]) == 3.0
        assert float(states.loc["a_tp_v2", "cancelled_qty"]) == 0.0
        exp_fills = [(3.0, 100.0), (2.0, 100.0), (2.0, 106.0), (1.0, 109.0), (2.0, 110.0)]
        exp_fees = sum(q * p for q, p in exp_fills) * fee_rate
        # Realized: 2*(106-100) + 1*(109-100) + 2*(110-100) = 12 + 9 + 20 = 41
        exp_eq = 1000.0 + 41.0 - exp_fees
        exp_pos = 0.0
    _assert_owner_summary(
        (float(out.equity.iloc[-1]), float(out.fees.sum()), float(out.positions.iloc[-1, 0])),
        (exp_eq, exp_fees, exp_pos),
    )

    # Real-output mutation check through SAME comparator helper
    with pytest.raises(AssertionError, match="equity mismatch"):
        _assert_owner_summary(
            (float(out.equity.iloc[-1]) + 1.0, float(out.fees.sum()), float(out.positions.iloc[-1, 0])),
            (exp_eq, exp_fees, exp_pos),
        )


def test_ag143_h2_strategy_margin_plan_rejects_shared_oco_name_and_passes_distinct():
    """H2: StrategyMarginPlanV1 explicitly rejects identical oco_group_id across two strategies
    and accepts distinct oco_group_ids ('a_oco' vs 'b_oco')."""
    frame = _market(FLAT, FLAT, FLAT)
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(
            tuple((frame.index - (frame.index[1] - frame.index[0])).asi8.tolist()), "OHLC"
        ),
        input_mode="orders", backend="rust", profile="audit", account=AccountConfig(1000.0, leverage=5.0),
    )
    plan = StrategyMarginPlanV1(
        mode="isolated",
        allocations=(
            StrategyCapitalV1(strategy_id="strat_alpha", initial_capital=500.0),
            StrategyCapitalV1(strategy_id="strat_beta", initial_capital=500.0),
        ),
    )
    shared_a = _command(frame, 1, "a1", strategy_id="strat_alpha", oco_group_id="shared")
    shared_b = _command(frame, 1, "b1", strategy_id="strat_beta", oco_group_id="shared")
    with pytest.raises(ValueError, match="globally unique across strategies"):
        validate_request(ep.config, plan, (shared_a, shared_b))

    ok_a = _command(frame, 1, "a1", strategy_id="strat_alpha", oco_group_id="a_oco")
    ok_b = _command(frame, 1, "b1", strategy_id="strat_beta", oco_group_id="b_oco")
    validate_request(ep.config, plan, (ok_a, ok_b))
    _record({"round": "AG143", "case": "h2_strategy_margin_shared_oco_guard", "shared_rejected": True, "distinct_ok": True})


@pytest.mark.parametrize("version", (4, 5))
def test_ag143_h3_beta_wrong_owner_cancel_does_not_touch_alpha_sibling_sl(version: int):
    """H3: Direct wrong-owner CANCEL targeting alpha's SL sibling preserves both alpha legs cleanly."""
    frame = _market(FLAT, FLAT, (99., 100., 89., 95.))
    orders = (
        _command(frame, 1, "a_in", strategy_id="strat_alpha", side=OrderSide.BUY, qty=2.0),
        _command(frame, 1, "b_in", strategy_id="strat_beta", side=OrderSide.BUY, qty=1.0),
        _command(frame, 1, "a_sl", strategy_id="strat_alpha", side=OrderSide.SELL, qty=2.0,
                 kind=OrderType.STOP_MARKET, trigger_price=92.0, reduce_only=True, oco_group_id="same"),
        _command(frame, 1, "b_sl", strategy_id="strat_beta", side=OrderSide.SELL, qty=1.0,
                 kind=OrderType.STOP_MARKET, trigger_price=90.0, reduce_only=True, oco_group_id="same"),
        OrderCommand(timestamp=frame.index[1], symbol="X", order_id="b_hijack",
                     strategy_id="strat_beta", action=OrderAction.CANCEL, target_order_id="a_sl"),
    )
    out = _run(frame, orders, version, "rust", capacity=(0, 5, 5), fee=0.0)
    states = _commands(out)
    assert states.loc["b_hijack", "command_outcome"] == "REJECTED"
    fills = [(f.order_id, f.metadata.get("strategy_id"), float(f.qty), float(f.price)) for f in out.fills]
    assert ("a_sl", "strat_alpha", 2.0, 92.0) in fills, f"alpha SL was lost: {fills}"
    assert ("b_sl", "strat_beta", 1.0, 90.0) in fills, f"beta SL was lost: {fills}"
    assert float(out.positions.iloc[-1, 0]) == 0.0
    _record({"round": "AG143", "case": "h3_wrong_owner_sl_cancel", "v": version, "fills": fills})


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag143_h1b_v5_right_owner_cancel_before_gap_on_quiet_bar(backend: str):
    """H1b (V5 quiet bar before gap): Adding a quiet flat bar at bar 4 between partial bar 3 and
    gap bar 5 lets V5 right-owner cancel retire the remaining 1.0 lot BEFORE bar 5's gap."""
    frame = _market(
        FLAT,                         # bar 0
        FLAT,                         # bar 1: entries + OCO TP/SL
        (100., 102., 99., 100.),      # bar 2: replace + wrong-owner cancel
        (105., 107., 104., 105.),     # bar 3 (cap=2): a_tp_v2 fills partial 2 @ 106
        (105., 105., 105., 105.),     # bar 4 (quiet flat): alpha cancels remaining 1 lot BEFORE gap!
        (109., 112., 108., 110.),     # bar 5 (gap): b_tp fills 2 @ 110 & cancels b_sl only
    )
    fee_rate = 1 / 256
    orders = (
        _command(frame, 1, "a_entry", strategy_id="strat_alpha", side=OrderSide.BUY, qty=3.0),
        _command(frame, 1, "b_entry", strategy_id="strat_beta", side=OrderSide.BUY, qty=2.0),
        _command(frame, 1, "a_tp", strategy_id="strat_alpha", side=OrderSide.SELL, qty=3.0,
                 kind=OrderType.LIMIT, price=108.0, reduce_only=True, oco_group_id="exit_oco"),
        _command(frame, 1, "a_sl", strategy_id="strat_alpha", side=OrderSide.SELL, qty=3.0,
                 kind=OrderType.STOP_MARKET, trigger_price=90.0, reduce_only=True, oco_group_id="exit_oco"),
        _command(frame, 1, "b_tp", strategy_id="strat_beta", side=OrderSide.SELL, qty=2.0,
                 kind=OrderType.LIMIT, price=110.0, reduce_only=True, oco_group_id="exit_oco"),
        _command(frame, 1, "b_sl", strategy_id="strat_beta", side=OrderSide.SELL, qty=2.0,
                 kind=OrderType.STOP_MARKET, trigger_price=88.0, reduce_only=True, oco_group_id="exit_oco"),
        _command(frame, 2, "a_tp_v2", strategy_id="strat_alpha", side=OrderSide.SELL, qty=3.0,
                 kind=OrderType.LIMIT, price=106.0, reduce_only=True,
                 action=OrderAction.REPLACE, target_order_id="a_tp", oco_group_id="exit_oco"),
        OrderCommand(timestamp=frame.index[2], symbol="X", order_id="b_bad_cxl",
                     strategy_id="strat_beta", action=OrderAction.CANCEL, target_order_id="a_tp_v2"),
        OrderCommand(timestamp=frame.index[4], symbol="X", order_id="a_ok_cxl",
                     strategy_id="strat_alpha", action=OrderAction.CANCEL, target_order_id="a_tp_v2"),
    )
    out = _run(frame, orders, 5, backend, capacity=(0, 5, 5, 2, 5, 5), fee=fee_rate)
    states = _commands(out)
    got = [(f.order_id, f.metadata.get("strategy_id"), float(f.qty), float(f.price)) for f in out.fills]
    assert states.loc["b_bad_cxl", "command_outcome"] == "REJECTED"
    assert float(states.loc["a_tp_v2", "fill_qty"]) == 2.0
    assert float(states.loc["a_tp_v2", "cancelled_qty"]) == 1.0
    assert ("b_tp", "strat_beta", 2.0, 110.0) in got
    assert states.loc["b_sl", "lifecycle_order_status"] == "CANCELED"
    exp_fills = [(3.0, 100.0), (2.0, 100.0), (2.0, 106.0), (2.0, 110.0)]
    exp_fees = sum(q * p for q, p in exp_fills) * fee_rate
    _assert_owner_summary(
        (float(out.equity.iloc[-1]), float(out.fees.sum()), float(out.positions.iloc[-1, 0])),
        (1000.0 + 32.0 + 10.0 - exp_fees, exp_fees, 1.0),
    )
    _record({"round": "AG143", "case": "h1b_v5_quiet_bar_cancel_before_gap", "backend": backend, "fills": got})
