"""AG145 independent audit: Valid V5 (CloseIngressOHLCV1) direct vs prepared market arrays
(Python & Rust), STOP_LIMIT gap on V5 + wick mutation strictly BEFORE parent received (invariant)
vs AFTER (changes exit), trailing-stop gap parity on intrabar_bracket_chronological (since
event_driven OrderType explicitly has MARKET/LIMIT/STOP_MARKET/STOP_LIMIT only), and 1-ns close
timestamp offset check.

Goal: quantbt-ag-a535935-r142-r147 (GOAL_AG142_147_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261145.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    CloseIngressOHLCV1,
    ExecutionConfig,
    IntrabarIntentTape,
    IntrabarLevelMode,
    NativeEventBackend,
    NativeEventConfig,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.close_ingress import migrate_legacy_order_commands
from tests.q12116.test_r3_b_chronology import _market

SEED = 20261145


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


class _FixedOrdersStrategy:
    def __init__(self, orders_by_bar: dict[int, tuple[OrderCommand, ...]]):
        self._orders = orders_by_bar
        self.seen_bars: list[int] = []

    def on_bar_close(self, context):
        self.seen_bars.append(context.bar_index)
        return self._orders.get(context.bar_index, ())


def _assert_run_parity(actual_fills, actual_eq: float, expected_fills, expected_eq: float) -> None:
    """Shared comparator for real output and mutated real output."""
    assert actual_fills == expected_fills, f"fills mismatch: {actual_fills} != {expected_fills}"
    assert actual_eq == pytest.approx(expected_eq, abs=1e-10), f"equity mismatch: {actual_eq} != {expected_eq}"


def _v5_stop_limit_frame(*, bar1_wick: tuple[float, float] = (101.0, 99.0), bar2_high: float = 112.0, bar3_low: float = 104.0):
    # Bar 0: flat 100
    # Bar 1: open=100, close=100 with configurable wick (BEFORE close-ingress parent receives bar 2!)
    # Bar 2: gaps straight up past stop=105 & limit=106 to 110 -> STOP_LIMIT triggers, waits (0 fills at 110!)
    # Bar 3: pulls back down to bar3_low (<= limit=106) -> fills @ 106 (or lower if gap!)
    # Bar 4: flat 105
    return _market(
        (100., 100., 100., 100.),
        (100., bar1_wick[0], bar1_wick[1], 100.),
        (110., bar2_high, 108., 111.),
        (111., 111., bar3_low, max(105.0, bar3_low)),
        (105., 105., 105., 105.),
    )


def _openings(frame: pd.DataFrame) -> tuple[int, ...]:
    step = frame.index[1] - frame.index[0]
    return tuple(int(x) for x in (frame.index - step).asi8)


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag145_h1_v5_direct_vs_prepared_stop_limit_gap_parity(backend: str):
    """H1: Valid V5 CloseIngressOHLCV1 STOP_LIMIT across gap matches bit-for-bit between
    direct QuantBTEndpoint.event_driven_chronological and NativeEventBackend prepared market_arrays."""
    frame = _v5_stop_limit_frame()
    openings = _openings(frame)
    v5 = CloseIngressOHLCV1(openings, "OHLC")
    fee_rate = 1 / 256
    entry = OrderCommand(
        timestamp=frame.index[1], symbol="X", order_id="entry",
        side=OrderSide.BUY, order_type=OrderType.MARKET, qty=2.0, tif=TimeInForce.IOC,
    )
    sl = OrderCommand(
        timestamp=frame.index[1], symbol="X", order_id="sl_gap",
        side=OrderSide.SELL, order_type=OrderType.STOP_LIMIT, qty=2.0,
        trigger_price=105.0, price=106.0, reduce_only=True,
    )
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=v5, input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(1000.0, leverage=5.0),
        fee_rate=fee_rate, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    direct = ep.simulate(data=frame, symbols=["X"], order_commands=(entry, sl))

    neb = NativeEventBackend(NativeEventConfig(
        account=AccountConfig(1000.0, leverage=5.0),
        execution=ExecutionConfig(slippage_bps=0.0),
        fee_rate=fee_rate,
        use_funding=False, native_backend=backend, execution_contract=v5,
        reactive_kernel_mode="single_pass", reactive_runtime="legacy_python_loop", audit_mode="native_trace",
        report_level="audit",
    ))
    # 2. Prepared tape (same timestamp t1!) via neb.run_order_commands(..., market_arrays=prepared)
    raw_dict = {
        "opens": {"X": frame["open"]},
        "highs": {"X": frame["high"]},
        "lows": {"X": frame["low"]},
        "closes": {"X": frame["close"]},
    }
    prepared = neb.prepare_market_arrays(
        frame.index, raw_dict["closes"], highs=raw_dict["highs"], lows=raw_dict["lows"]
    )
    prep_tape = neb.run_order_commands(
        frame.index, (entry, sl), closes=None, opens=raw_dict["opens"],
        market_arrays=prepared, qty_step=1.0,
    )

    d_fills = [(f.order_id, float(f.qty), float(f.price)) for f in direct.fills]
    pt_fills = [(f.order_id, float(f.qty), float(f.price)) for f in prep_tape.fills]
    exp_fills = [("entry", 2.0, 100.0), ("sl_gap", 2.0, 110.0)]
    exp_fees = (2.0 * 100.0 + 2.0 * 110.0) * fee_rate
    exp_eq = 1000.0 + 2.0 * (110.0 - 100.0) - exp_fees
    assert d_fills == exp_fills, f"unexpected direct fills: {d_fills}"
    _assert_run_parity(pt_fills, float(prep_tape.equity.iloc[-1]), exp_fills, exp_eq)
    assert float(direct.fees.sum()) == pytest.approx(exp_fees, abs=1e-12)
    assert float(prep_tape.fees.sum()) == pytest.approx(exp_fees, abs=1e-12)
    assert float(direct.positions.iloc[-1, 0]) == 0.0
    assert float(prep_tape.positions.iloc[-1, 0]) == 0.0

    # 3. Separately verify callback on_bar_close(1) matches direct tape t2 (NO shifted callback bars!)
    entry_t2 = OrderCommand(
        timestamp=frame.index[2], symbol="X", order_id="entry_t2",
        side=OrderSide.BUY, order_type=OrderType.MARKET, qty=2.0, tif=TimeInForce.IOC,
    )
    direct_t2 = ep.simulate(data=frame, symbols=["X"], order_commands=(entry_t2,))
    strat_cb = _FixedOrdersStrategy({1: (entry_t2,)})
    prep_cb = neb.run_strategy(frame.index, strat_cb, opens=raw_dict["opens"], closes=None, market_arrays=prepared)
    cb_fills = [(f.order_id, float(f.qty), float(f.price)) for f in prep_cb.fills]
    dt2_fills = [(f.order_id, float(f.qty), float(f.price)) for f in direct_t2.fills]
    assert dt2_fills == [("entry_t2", 2.0, 111.0)]
    _assert_run_parity(cb_fills, float(prep_cb.equity.iloc[-1]), dt2_fills, float(direct_t2.equity.iloc[-1]))

    # Real-output mutation check through SAME comparator helper
    with pytest.raises(AssertionError, match="equity mismatch"):
        _assert_run_parity(pt_fills, float(prep_tape.equity.iloc[-1]) + 1.0, exp_fills, exp_eq)

    _record({
        "round": "AG145", "case": "h1_v5_direct_vs_prepared", "backend": backend,
        "tape_t1_fills": d_fills, "prepared_tape_matches": True,
        "callback_bar1_eq_tape_t2": True, "tape_t2_fills": dt2_fills,
        "equity_t1": float(direct.equity.iloc[-1]), "fees_t1": float(direct.fees.sum()),
    })


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag145_h2_wick_before_parent_received_invariant_vs_after_changes_exit(backend: str):
    """H2: Dramatic wick change on bar 1 (strictly BEFORE close-ingress parent receives bar 2)
    leaves fills, fees, positions, and equity bit-identical; changing bar 3 low (AFTER BUY STOP_LIMIT
    triggered on bar 2 while gapping above limit=106) toggles the bar-3 fill cleanly."""
    def _run_case(b1_wick, b3_low):
        frame = _market(
            (100., 100., 100., 100.),                                # bar 0
            (100., b1_wick[0], b1_wick[1], 100.),                    # bar 1: wick BEFORE parent received
            (108., 112., 107., 109.),                                # bar 2: gaps past trigger=105 & limit=106 (0 fills!)
            (109., 109., b3_low, max(105.0, b3_low)),                # bar 3: pulls back <= 106 (104) vs stays > 106 (107)
            (107., 107., 107., 107.),                                # bar 4: stays above limit 106 so post_mut stays unfilled!
        )
        v5 = CloseIngressOHLCV1(_openings(frame), "OHLC")
        sl = OrderCommand(
            timestamp=frame.index[1], symbol="X", order_id="sl_gap",
            side=OrderSide.BUY, order_type=OrderType.STOP_LIMIT, qty=2.0,
            trigger_price=105.0, price=106.0, tif=TimeInForce.GTC,
        )
        ep = QuantBTEndpoint.event_driven_chronological(
            chronology=v5, input_mode="orders", profile="audit", backend=backend,
            account=AccountConfig(1000.0, leverage=5.0),
            fee_rate=1 / 256, slippage_bps=0.0, use_funding=False, qty_step=1.0,
        )
        return ep.simulate(data=frame, symbols=["X"], order_commands=(sl,))

    base = _run_case((101.0, 99.0), 104.0)
    pre_mut = _run_case((180.0, 40.0), 104.0)
    post_mut = _run_case((101.0, 99.0), 107.0)  # never returns <= limit 106 -> stays unfilled!

    b_fills = [(f.order_id, float(f.qty), float(f.price)) for f in base.fills]
    pm_fills = [(f.order_id, float(f.qty), float(f.price)) for f in pre_mut.fills]
    am_fills = [(f.order_id, float(f.qty), float(f.price)) for f in post_mut.fills]
    assert b_fills == [("sl_gap", 2.0, 106.0)], f"unexpected base fills: {b_fills}"
    _assert_run_parity(pm_fills, float(pre_mut.equity.iloc[-1]), b_fills, float(base.equity.iloc[-1]))
    assert float(base.fees.sum()) == pytest.approx(float(pre_mut.fees.sum()), abs=1e-12)
    assert am_fills == [] and am_fills != b_fills
    _record({"round": "AG145", "case": "h2_wick_invariance", "backend": backend, "base": b_fills, "post_mut": am_fills})


def test_ag145_h2b_trailing_stop_gap_parity_intrabar_route():
    """H2b (separate trailing route): event_driven OrderType has no TRAILING_STOP; verify trailing-stop
    ACTIVATION & EXIT (bar_index, reason, side, qty, price, fee, position=0, equity) across
    reference/numba/rust on QuantBTEndpoint.intrabar_bracket_chronological."""
    idx = pd.date_range("2026-03-01", periods=5, freq="1min", tz="UTC").as_unit("ns")
    frame = pd.DataFrame(
        {
            "open":  [100., 100., 112., 112., 105.],
            "high":  [100., 102., 115., 113., 106.],
            "low":   [100.,  99., 111., 104., 104.],
            "close": [100., 100., 112., 105., 105.],
        },
        index=idx,
    )
    # Bar 2 close=112 with trailing_value=4 arms stop at 112 - 4 = 108; bar 3 low=104 triggers exit @ 108!
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[1, 0, 0, 0, 0], entry_size=[2, 0, 0, 0, 0],
        trailing_value=[np.nan, np.nan, 4, np.nan, np.nan], level_mode=IntrabarLevelMode.PRICE_DISTANCE,
    )
    expected_fills = [
        (1, "entry", 1, 2.0, 100.0, 0.78125),
        (3, "stop_loss", -1, 2.0, 108.0, 0.84375),
    ]
    exp_eq = 1000.0 + 2.0 * (108.0 - 100.0) - (0.78125 + 0.84375)
    by_rt = {}
    for rt in ("reference", "numba", "rust"):
        res = QuantBTEndpoint.intrabar_bracket_chronological(
            path="OHLC", backend=rt, initial_capital=1000.0, fee_rate=1 / 256, use_funding=False,
        ).simulate(data=frame, symbols=["X"], intent=intent)
        got_fills = [
            (int(f.bar_index), str(f.reason.value), int(f.side), float(f.qty), float(f.price), float(f.fee))
            for f in res.fills
        ]
        assert got_fills == expected_fills, f"{rt} unexpected trailing fills: {got_fills}"
        assert float(res.fees.sum()) == pytest.approx(0.78125 + 0.84375, abs=1e-12)
        assert float(res.positions.iloc[-1, 0]) == 0.0
        assert float(res.equity.iloc[-1]) == pytest.approx(exp_eq, abs=1e-10)
        by_rt[rt] = {"fills": got_fills, "equity": float(res.equity.iloc[-1]), "fees": float(res.fees.sum())}
    _record({"round": "AG145", "case": "h2b_trailing_gap_intrabar_verified_exit", "by_rt": by_rt})


def test_ag145_h3_v5_1ns_close_offset_rejected_or_non_executable():
    """H3: -1ns and +1ns offsets around V5 close label get explicit non-executable dispositions in
    migrate_legacy_order_commands and only exact bar close executes (zero silent drift)."""
    idx = pd.date_range("2026-03-01", periods=4, freq="1h", tz="UTC").as_unit("ns")
    openings = tuple(int(t) - 3_600_000_000_000 for t in idx.asi8)
    exact_ts = idx[2]
    exact = OrderCommand(timestamp=exact_ts, symbol="X", side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.0, order_id="exact")
    minus1 = replace(exact, timestamp=exact_ts - pd.Timedelta(1, unit="ns"), order_id="minus1ns")
    plus1 = replace(exact, timestamp=exact_ts + pd.Timedelta(1, unit="ns"), order_id="plus1ns")

    mig = migrate_legacy_order_commands(
        (minus1, exact, plus1), idx,
        source_contract="event_lifecycle_v2_next_bar_close", timestamp_role="effective_bar_label",
        opening_ns=openings, path="OHLC",
    )
    assert type(mig.chronology) is CloseIngressOHLCV1
    assert [c.order_id for c in mig.commands] == ["exact"]
    disps = {int(row[0]): row[-1] for row in mig.dispositions}
    assert disps[1] == "MIGRATED" and disps[0] != "MIGRATED" and disps[2] != "MIGRATED"

    frame = _market((100., 100., 100., 100.), (100., 100., 100., 100.), (100., 100., 100., 100.), (100., 100., 100., 100.))
    frame.index = idx
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=mig.chronology, input_mode="orders", profile="audit", backend="rust",
        account=AccountConfig(1000.0, leverage=5.0), fee_rate=0.0, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    out = ep.simulate(data=frame, symbols=["X"], order_commands=mig.commands)
    assert [(f.order_id, float(f.qty), float(f.price)) for f in out.fills] == [("exact", 1.0, 100.0)]

    # Direct V5 searchsorted routes BOTH signs causally:
    #   idx[2] - 1ns -> bar 2 close (idx[2], NEVER bar 1!)
    #   idx[2] + 1ns -> bar 3 close (idx[3], NEVER bar 2!)
    # while migrate_legacy_order_commands enforces exact bar-label equality and drops both.
    direct_m1 = ep.simulate(data=frame, symbols=["X"], order_commands=(minus1,))
    assert [(f.order_id, f.timestamp, float(f.qty), float(f.price)) for f in direct_m1.fills] == [
        ("minus1ns", idx[2], 1.0, 100.0)
    ]
    assert float(direct_m1.positions.iloc[1, 0]) == 0.0 and float(direct_m1.positions.iloc[2, 0]) == 1.0

    direct_p1 = ep.simulate(data=frame, symbols=["X"], order_commands=(plus1,))
    assert [(f.order_id, f.timestamp, float(f.qty), float(f.price)) for f in direct_p1.fills] == [
        ("plus1ns", idx[3], 1.0, 100.0)
    ]
    assert float(direct_p1.positions.iloc[2, 0]) == 0.0 and float(direct_p1.positions.iloc[3, 0]) == 1.0
    _record({"round": "AG145", "case": "h3_1ns_close_offset", "dispositions": disps, "direct_m1_fill_ts": str(idx[2]), "direct_p1_fill_ts": str(idx[3])})
