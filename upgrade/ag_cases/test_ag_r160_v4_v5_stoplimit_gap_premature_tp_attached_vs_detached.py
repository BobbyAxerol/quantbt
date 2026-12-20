"""AG160 independent audit: V4 (ChronologicalOHLCV1) & V5 (CloseIngressOHLCV1), Python & Rust.
After a session gap, a STOP_LIMIT entry order is triggered WITHOUT filling yet, then the TP level
is touched BEFORE price returns to the entry limit price.
  - H1 (single touch, attached protection ON_PARENT_FULL_FILL + reduce_only + oco_group_id):
       BUY (mirror SELL) stop-limit triggers on gap bar, TP is touched BEFORE entry fills ->
       attached TP MUST NOT fill prematurely; price returns to limit on bar 3 -> entry fills on
       bar 3 with NO second TP touch -> position carried across close, OCO sibling STILL alive,
       fees only on entry fill.
  - H2 (second valid TP touch after entry fill):
       Bar 3 returns to entry limit (segment 0) AND touches TP again AFTER entry fill -> attached
       TP fills on the remaining valid segment (segment >= entry segment), position closes flat,
       fees cover both fills, OCO SL sibling canceled in PATH.
  - H3 (detached control: two unattached orders without parent_order_id/activation_policy):
       Proves the detached TP fills prematurely on bar 2 (before stop-limit entry fills on bar 3)
       when reduce_only is False, cleanly separating attached protection from detached orders.
  - H4 (real-output mutation control):
       Mutating real fill list / equity / OCO status fails the SAME comparator helper.

Goal: quantbt-ag-a535935-r160-r165 (GOAL_AG160_165_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261160.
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
    OrderActivationPolicy,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from tests.q12116.test_r3_b_chronology import _command, _commands

SEED = 20261160
FEE_RATE = 1.0 / 256.0


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _signed_qty(fill) -> float:
    side_str = str(getattr(fill.side, "name", fill.side)).upper()
    sign = 1.0 if side_str in ("BUY", "LONG", "1") else -1.0
    return sign * float(fill.qty)


def _assert_outcome(
    actual_fills: list[tuple[str, float, float, str, int, int]],
    actual_fees: float,
    actual_equity: float,
    actual_pos: float,
    actual_oco_states: dict[str, str],
    expected_fills: list[tuple[str, float, float, str, int, int]],
    expected_fees: float,
    expected_equity: float,
    expected_pos: float,
    expected_oco_states: dict[str, str],
) -> None:
    """Shared comparator for real output and mutated real output.
    Each fill tuple: (order_id, signed_qty, price, phase, segment, timestamp_ns)."""
    assert actual_fills == expected_fills, f"fills mismatch: {actual_fills} != {expected_fills}"
    assert actual_fees == pytest.approx(expected_fees, abs=1e-12), (
        f"fees mismatch: {actual_fees} != {expected_fees}"
    )
    assert actual_equity == pytest.approx(expected_equity, abs=1e-9), (
        f"equity mismatch: {actual_equity} != {expected_equity}"
    )
    assert actual_pos == pytest.approx(expected_pos, abs=1e-9), (
        f"position mismatch: {actual_pos} != {expected_pos}"
    )
    assert actual_oco_states == expected_oco_states, (
        f"OCO state mismatch: {actual_oco_states} != {expected_oco_states}"
    )


def _gap_frames(side: str, *, second_tp_touch: bool):
    """4 bars with a 4h gap between bar 1->2 and 2->3.
    BUY (long): entry STOP_LIMIT trigger=105, limit=100; TP=112, SL=90.
      - Bar 0,1: flat @ 100.
      - Bar 2 (4h gap): open=106 (gaps above trigger=105, NO fill at limit=100!),
                        high=114 (touches TP=112 prematurely!), low=102 (misses limit=100!), close=108.
      - Bar 3 (4h gap, OLHC):
          single_touch:     open=104, low=99 (fills limit=100), high=107 (misses TP=112), close=105.
          second_tp_touch:  open=104, low=99 (fills limit=100), high=115 (2nd valid touch TP=112!), close=105.
    SELL (short): exact mirror around 100 (trigger=95, limit=100; TP=88, SL=110), path OHLC.
    """
    idx = pd.DatetimeIndex([
        "2026-06-01T01:00:00Z",
        "2026-06-01T02:00:00Z",
        "2026-06-01T07:00:00Z",  # 4h gap
        "2026-06-01T12:00:00Z",  # 4h gap
    ]).as_unit("ns")
    openings = tuple(int(t) - 3_600_000_000_000 for t in idx.asi8)

    if side == "long":
        rows = [
            (100.0, 100.0, 100.0, 100.0),
            (100.0, 100.0, 100.0, 100.0),
            (106.0, 114.0, 102.0, 108.0),
            (104.0, 115.0 if second_tp_touch else 107.0, 99.0, 105.0),
        ]
        path = "OLHC"
    else:
        rows = [
            (100.0, 100.0, 100.0, 100.0),
            (100.0, 100.0, 100.0, 100.0),
            (94.0, 98.0, 86.0, 92.0),
            (96.0, 101.0, 85.0 if second_tp_touch else 93.0, 95.0),
        ]
        path = "OHLC"

    frame = pd.DataFrame(rows, index=idx, columns=["open", "high", "low", "close"])
    return frame, openings, path


def _run_case(frame, openings, path: str, orders, version: int, backend: str):
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(openings, path),
        input_mode="orders",
        profile="audit",
        backend=backend,
        account=AccountConfig(1000.0, leverage=5.0),
        fee_rate=FEE_RATE,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
    )
    return ep.simulate(data=frame, symbols=["X"], order_commands=orders)


def _command_states(result) -> dict[str, str]:
    df = _commands(result)
    return {
        str(oid): str(row["lifecycle_order_status"])
        for oid, row in df.iterrows()
    }


def _journal(result) -> pd.DataFrame:
    return result.metadata["chronology_lifecycle_v1"]


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("side", ("long", "short"))
@pytest.mark.parametrize("second_tp_touch", (False, True))
def test_ag160_h1_h2_attached_stoplimit_gap_premature_tp_vs_second_touch(
    version: int, backend: str, side: str, second_tp_touch: bool
):
    """H1/H2: Attached TP/SL (ON_PARENT_FULL_FILL + reduce_only + oco_group_id) ignores the
    premature TP touch on bar 2 while stop-limit entry is triggered-only. On bar 3:
      - single touch: entry fills @ 100, pos=+/-1 carried across close, OCO TP & SL remain working.
      - second touch: entry fills @ 100, TP fills @ 112 (long) / 88 (short) on valid segment,
        pos=0, SL canceled in PATH."""
    frame, openings, path = _gap_frames(side, second_tp_touch=second_tp_touch)
    is_long = side == "long"
    entry_side = OrderSide.BUY if is_long else OrderSide.SELL
    exit_side = OrderSide.SELL if is_long else OrderSide.BUY
    trigger = 105.0 if is_long else 95.0
    tp_price = 112.0 if is_long else 88.0
    sl_price = 90.0 if is_long else 110.0

    orders = (
        _command(frame, 1, "entry", side=entry_side, qty=1.0, kind=OrderType.STOP_LIMIT,
                 trigger_price=trigger, price=100.0),
        _command(frame, 1, "tp", side=exit_side, qty=1.0, kind=OrderType.LIMIT,
                 price=tp_price, parent_order_id="entry",
                 activation_policy=OrderActivationPolicy.ON_PARENT_FULL_FILL,
                 reduce_only=True, oco_group_id="prot"),
        _command(frame, 1, "sl", side=exit_side, qty=1.0, kind=OrderType.STOP_MARKET,
                 trigger_price=sl_price, parent_order_id="entry",
                 activation_policy=OrderActivationPolicy.ON_PARENT_FULL_FILL,
                 reduce_only=True, oco_group_id="prot"),
    )
    res = _run_case(frame, openings, path, orders, version, backend)
    actual_fills = [
        (f.order_id, _signed_qty(f), float(f.price), str(f.metadata["phase"]), int(f.metadata["segment"]), int(f.timestamp.value))
        for f in res.fills
    ]
    actual_fees = float(res.fees.sum())
    actual_pos = float(res.positions.iloc[-1].iloc[0])
    actual_eq = float(res.equity.iloc[-1])
    states = _command_states(res)
    actual_oco = {"tp": states["tp"], "sl": states["sl"]}
    entry_sq = 1.0 if is_long else -1.0
    exit_sq = -entry_sq
    t3 = int(frame.index[3].value)

    if not second_tp_touch:
        exp_fills = [("entry", entry_sq, 100.0, "PATH", 0, t3)]
        exp_fees = 100.0 * FEE_RATE
        # Long entry @ 100 marked @ close 105 -> +5; Short entry @ 100 marked @ close 95 -> +5.
        exp_eq = 1000.0 + 5.0 - exp_fees
        exp_pos = 1.0 if is_long else -1.0
        exp_oco = {"tp": "ACTIVE", "sl": "ACTIVE"}
    else:
        exp_fills = [
            ("entry", entry_sq, 100.0, "PATH", 0, t3),
            ("tp", exit_sq, tp_price, "PATH", 1, t3),
        ]
        exp_fees = (100.0 + tp_price) * FEE_RATE
        exp_eq = 1000.0 + 12.0 - exp_fees
        exp_pos = 0.0
        exp_oco = {"tp": "FILLED", "sl": "CANCELED"}

    _assert_outcome(actual_fills, actual_fees, actual_eq, actual_pos, actual_oco,
                    exp_fills, exp_fees, exp_eq, exp_pos, exp_oco)

    journal = _journal(res)
    trig_rows = journal.query("event_name == 'trigger' and order_id == 'entry'")
    assert len(trig_rows) == 1
    assert trig_rows.iloc[0]["timestamp"] == frame.index[2]

    if second_tp_touch:
        canceled = journal.query("event_name == 'cancel' and order_id == 'sl'")
        assert canceled["phase"].tolist() == ["PATH"]
        # Real-output mutation checks (flip signed_qty, shift fee, alter segment)
        mut_sq = list(actual_fills)
        mut_sq[0] = (mut_sq[0][0], -mut_sq[0][1], *mut_sq[0][2:])
        with pytest.raises(AssertionError, match="fills mismatch"):
            _assert_outcome(mut_sq, actual_fees, actual_eq, actual_pos, actual_oco,
                            exp_fills, exp_fees, exp_eq, exp_pos, exp_oco)
        with pytest.raises(AssertionError, match="fees mismatch"):
            _assert_outcome(actual_fills, actual_fees + 0.01, actual_eq, actual_pos, actual_oco,
                            exp_fills, exp_fees, exp_eq, exp_pos, exp_oco)

    _record({
        "round": "AG160",
        "case": f"v{version}_{backend}_{side}_{'2nd' if second_tp_touch else '1st'}",
        "fills": actual_fills,
        "fees": actual_fees,
        "equity": actual_eq,
        "pos": actual_pos,
        "oco": actual_oco,
        "seed": SEED,
    })


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag160_h3_h4_detached_orders_control_and_mutation(version: int, backend: str):
    """H3: Two UNATTACHED orders (no parent_order_id, no activation_policy, reduce_only=False):
    TP fills prematurely on bar 2 BEFORE stop-limit entry fills on bar 3 -> distinct economics!
    H4: Mutating real output fails the SAME _assert_outcome comparator."""
    frame, openings, path = _gap_frames("long", second_tp_touch=False)
    orders = (
        _command(frame, 1, "entry", side=OrderSide.BUY, qty=1.0, kind=OrderType.STOP_LIMIT,
                 trigger_price=105.0, price=100.0),
        _command(frame, 1, "tp_detached", side=OrderSide.SELL, qty=1.0, kind=OrderType.LIMIT,
                 price=112.0, reduce_only=False),
    )
    res = _run_case(frame, openings, path, orders, version, backend)
    actual_fills = [
        (f.order_id, _signed_qty(f), float(f.price), str(f.metadata["phase"]), int(f.metadata["segment"]), int(f.timestamp.value))
        for f in res.fills
    ]
    actual_fees = float(res.fees.sum())
    actual_pos = float(res.positions.iloc[-1].iloc[0])
    actual_eq = float(res.equity.iloc[-1])
    states = _command_states(res)
    actual_oco = {"tp_detached": states["tp_detached"]}

    t2 = int(frame.index[2].value)
    t3 = int(frame.index[3].value)
    exp_fills = [
        ("tp_detached", -1.0, 112.0, "PATH", 1, t2),  # bar 2 OLHC: 106->102->114 touches 112 on seg 1 (L->H)
        ("entry", 1.0, 100.0, "PATH", 0, t3),
    ]
    exp_fees = (112.0 + 100.0) * FEE_RATE
    exp_eq = 1000.0 + (112.0 - 100.0) - exp_fees
    _assert_outcome(actual_fills, actual_fees, actual_eq, actual_pos, actual_oco,
                    exp_fills, exp_fees, exp_eq, 0.0, {"tp_detached": "FILLED"})

    # H4: real-output mutation checks through SAME comparator
    mutated_fills = [actual_fills[1], actual_fills[0]]
    with pytest.raises(AssertionError, match="fills mismatch"):
        _assert_outcome(mutated_fills, actual_fees, actual_eq, actual_pos, actual_oco,
                        exp_fills, exp_fees, exp_eq, 0.0, {"tp_detached": "FILLED"})
    with pytest.raises(AssertionError, match="equity mismatch"):
        _assert_outcome(actual_fills, actual_fees, actual_eq + 0.01, actual_pos, actual_oco,
                        exp_fills, exp_fees, exp_eq, 0.0, {"tp_detached": "FILLED"})
    with pytest.raises(AssertionError, match="OCO state mismatch"):
        _assert_outcome(actual_fills, actual_fees, actual_eq, actual_pos, {"tp_detached": "ACTIVE"},
                        exp_fills, exp_fees, exp_eq, 0.0, {"tp_detached": "FILLED"})

    _record({
        "round": "AG160",
        "case": f"detached_v{version}_{backend}",
        "fills": actual_fills,
        "fees": actual_fees,
        "equity": actual_eq,
        "seed": SEED,
    })
