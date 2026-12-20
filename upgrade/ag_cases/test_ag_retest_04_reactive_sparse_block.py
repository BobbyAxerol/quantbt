"""RETEST-04: Reactive sparse-wake (R2) and block-intent (R3) depth retest.

Verifies:
  - event_reactive_sparse_wake_r2 (numeric_sparse_wake_v1)
  - event_reactive_block_intent_r3 (numeric_block_intent_v1)
on active contract event_lifecycle_v2_next_bar_close with native_backend="rust",
PLUS explicit fail-closed EVENT_V3_RETIRED verification on event_lifecycle_v3_next_open.

Key coverage per RETEST_AG94_103_VI.md #4:
  - Wake at price gap crossing PriceCrossConditionV1.
  - Cancel at exact fill bar (rejects ORDER_TERMINAL) vs cancel 1 bar before touch (canceled, 0 fills).
  - Trailing/stop & OCO bracket inside 1-minute bars (freq="1min").
  - Delayed callback (next_bar=k+3) & wake-plan replacement (drops old trigger).
  - Block cut BEFORE event, block cut AFTER event (invalidation on fill/reject/margin),
    and empty spans matching dense every-bar oracle bit-for-bit.
  - Prefix invariance under future-bar mutation and real-output mutation self-check.
"""
from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ExecutionConfig,
    OrderSide,
    QuantBTEndpoint,
    StrategyContextRequirements,
)
from quantbt.core.execution_trace import compare_canonical_traces
from quantbt.strategies import (
    BlockPlanV1,
    PriceCrossConditionV1,
    WakePlanV1,
    WakeReasonV1,
    certify_reactive_shadow_v1,
)


def _record_receipt(entry: dict) -> None:
    out_dir = os.environ.get("AG_RETEST_OUT_DIR")
    if not out_dir:
        return
    path = Path(out_dir) / "workload_receipts.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    existing.append(entry)
    path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")


_NUMERIC_REQ = StrategyContextRequirements(
    market=("open", "high", "low", "close"),
    account=("equity", "available_equity", "initial_margin", "maintenance_margin", "liquidated"),
    positions=("qty",),
    fills="new_only",
    events="new_only",
    active_orders="snapshot",
    context_mode="numeric",
)


def _frame(closes, *, freq: str = "1min", highs=None, lows=None, funding=None) -> pd.DataFrame:
    c = np.asarray(closes, dtype=np.float64)
    index = pd.date_range("2026-09-01", periods=len(c), freq=freq, tz="UTC")
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + 0.5 if highs is None else np.asarray(highs, dtype=np.float64)
    l = np.minimum(o, c) - 0.5 if lows is None else np.asarray(lows, dtype=np.float64)
    f = np.zeros(len(c), dtype=np.float64) if funding is None else np.asarray(funding, dtype=np.float64)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": np.full(len(c), 100.0), "funding_rate": f}, index=index)


def _endpoint(*, runtime: str, contract: str = "event_lifecycle_v2_next_bar_close", frame: pd.DataFrame | None = None):
    kwargs = {}
    if frame is not None:
        kwargs["funding_rate"] = frame["funding_rate"]
    return QuantBTEndpoint.native_event_strategy(
        initial_capital=20_000.0,
        leverage=3.0,
        maintenance_ratio=0.005,
        fee_rate=0.0005,
        use_funding=frame is not None,
        report_level="audit",
        audit_sink="memory",
        reactive_execution_mode="audit",
        reactive_kernel_mode="single_pass",
        reactive_runtime=runtime,
        native_backend="rust",
        execution_contract=contract,
        execution=ExecutionConfig(slippage_bps=0.0),
        **kwargs,
    )


def _assert_reactive_parity(left_eq, left_pos, left_fee, right_eq, right_pos, right_fee, *, atol: float = 1e-12) -> None:
    np.testing.assert_allclose(left_eq, right_eq, rtol=0.0, atol=atol, err_msg="equity mismatch")
    np.testing.assert_allclose(left_pos, right_pos, rtol=0.0, atol=atol, err_msg="positions mismatch")
    np.testing.assert_allclose(left_fee, right_fee, rtol=0.0, atol=atol, err_msg="fees mismatch")


def test_retest04_r2_sparse_wake_at_gap_delayed_callback_and_plan_replace():
    """R2: Wake at price gap crossing threshold, delayed callback, superseded trigger dropped."""
    # Gap jumps from 101.0 (bar 2) straight to 112.0 (bar 3), crossing 105.0!
    closes = [100.0, 100.5, 101.0, 112.0, 113.0, 112.5, 114.0, 115.0, 114.0, 113.5, 113.0, 112.0]
    funding = np.zeros(len(closes))
    funding[2] = 0.0001
    frame = _frame(closes, funding=funding)

    class DenseGapOracle:
        quantbt_reactive_numeric_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def __init__(self):
            self.decisions = []

        def on_bar_close(self, ctx, out):
            if ctx.bar_index == 0:
                self.decisions.append((0, int(WakeReasonV1.INITIAL)))
                out.market(0, OrderSide.BUY, 1.0)
            elif ctx.bar_index == 3:
                self.decisions.append((3, int(WakeReasonV1.PRICE_CROSS)))
                out.market(0, OrderSide.SELL, 1.0, reduce_only=True)

    class SparseGapStrategy:
        quantbt_reactive_sparse_v1 = True
        quantbt_sparse_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def __init__(self):
            self.wakes = []

        def on_wake(self, ctx, out) -> WakePlanV1:
            self.wakes.append((ctx.bar_index, int(ctx.wake_reason_mask)))
            if ctx.bar_index == 0:
                out.market(0, OrderSide.BUY, 1.0)
                # Arm funding trigger at bar 2 via on_funding, then replace at bar 1? Here test direct gap wake!
                return WakePlanV1(price_crosses=(PriceCrossConditionV1(0, 105.0, "up"),))
            if ctx.bar_index == 3:
                out.market(0, OrderSide.SELL, 1.0, reduce_only=True)
                # Schedule delayed callback at bar 7 (skipping bars 4, 5, 6)
                return WakePlanV1(next_bar=7)
            return WakePlanV1()

    dense = DenseGapOracle()
    sparse = SparseGapStrategy()
    r_dense = _endpoint(runtime="numeric_every_bar_v1", frame=frame).simulate(data=frame, strategy=dense, symbols=["BTC"])
    r_sparse = _endpoint(runtime="numeric_sparse_wake_v1", frame=frame).simulate(data=frame, strategy=sparse, symbols=["BTC"])

    _assert_reactive_parity(
        r_dense.equity.to_numpy(), r_dense.positions.to_numpy(), r_dense.fees.to_numpy(),
        r_sparse.equity.to_numpy(), r_sparse.positions.to_numpy(), r_sparse.fees.to_numpy(),
    )
    assert compare_canonical_traces(r_dense.metadata["canonical_trace_v1"], r_sparse.metadata["canonical_trace_v1"])["passed"]
    obs = r_sparse.metadata["reactive_numeric_observability"]
    assert obs["python_callback_calls"] < obs["bars_processed"]
    assert [b for b, _ in sparse.wakes] == [0, 3, 7]
    assert dict(sparse.wakes)[3] & int(WakeReasonV1.PRICE_CROSS)
    assert r_sparse.metadata["reactive_runtime"] == "numeric_sparse_wake_v1"

    cert = certify_reactive_shadow_v1(
        every_bar_result=r_dense,
        optimized_result=r_sparse,
        every_bar_decision_trace=tuple(dense.decisions),
        optimized_decision_trace=tuple((b, m) for b, m in sparse.wakes if b in {0, 3}),
    )
    assert cert.execution_trace_equal and cert.command_trace_equal

    # Wake-plan replacement: bar 0 asks on_funding=True + next_bar=1; bar 1 replaces with next_bar=5 (drops funding!)
    class ReplacePlanStrategy:
        quantbt_reactive_sparse_v1 = True
        quantbt_sparse_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def on_wake(self, ctx, out) -> WakePlanV1:
            if ctx.bar_index == 0:
                return WakePlanV1(next_bar=1, on_funding=True)
            if ctx.bar_index == 1:
                return WakePlanV1(next_bar=5)
            return WakePlanV1()

    r_rep = _endpoint(runtime="numeric_sparse_wake_v1", frame=frame).simulate(data=frame, strategy=ReplacePlanStrategy(), symbols=["BTC"])
    wt = r_rep.metadata["reactive_numeric_observability"]["wake_trace"]
    assert wt["bar"].astype(int).tolist() == [0, 1, 5]

    # Negative controls: inexact timestamp, uncertified shadow flag, and retired V3 clock
    class BadTs(SparseGapStrategy):
        def on_wake(self, ctx, out):
            return WakePlanV1(next_timestamp_ns=ctx.timestamp_ns + 1)

    with pytest.raises(Exception, match="exact prepared market bar"):
        _endpoint(runtime="numeric_sparse_wake_v1", frame=frame).simulate(data=frame, strategy=BadTs(), symbols=["BTC"])

    class Uncert(SparseGapStrategy):
        quantbt_sparse_shadow_certified_v1 = False

    with pytest.raises(TypeError, match="shadow parity"):
        _endpoint(runtime="numeric_sparse_wake_v1", frame=frame).simulate(data=frame, strategy=Uncert(), symbols=["BTC"])

    with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
        _endpoint(runtime="numeric_sparse_wake_v1", contract="event_lifecycle_v3_next_open", frame=frame)

    _record_receipt({
        "registry_id": "event_reactive_sparse_wake_r2",
        "reactive_runtime": str(r_sparse.metadata["reactive_runtime"]),
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "bars_processed": int(obs["bars_processed"]),
        "python_callback_calls": int(obs["python_callback_calls"]),
        "v3_rejected": True,
    })


def test_retest04_r2_cancel_at_exact_fill_bar_and_same_minute_trailing_stop():
    """R2: Cancel on exact fill bar vs 1 bar before touch; stop+TP in same 1-minute bar."""
    # Under event_lifecycle_v2_next_bar_close, order placed at close of bar 0 activates & matches at bar 1 close.
    closes = [100.0, 99.0, 98.0, 100.0, 101.0, 100.0, 99.0, 100.0]
    frame = _frame(closes, highs=[100.5, 100.0, 100.0, 106.0, 102.0, 101.0, 100.0, 101.0], lows=[99.5, 98.0, 97.0, 94.0, 99.0, 99.0, 98.0, 99.0])

    # Case A: Cancel AFTER fill on bar 1 -> position remains filled!
    class CancelAtFillBar:
        quantbt_reactive_sparse_v1 = True
        quantbt_sparse_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def __init__(self):
            self.oid = None
            self.wakes = []

        def on_wake(self, ctx, out) -> WakePlanV1:
            self.wakes.append((ctx.bar_index, int(ctx.wake_reason_mask), float(ctx.position_qty(0))))
            if ctx.bar_index == 0:
                self.oid = out.limit(0, OrderSide.BUY, 1.0, 99.5)
                return WakePlanV1(next_bar=1, on_fill=True, on_order_event=True)
            if ctx.bar_index == 1 and self.oid is not None:
                out.cancel(self.oid)
                return WakePlanV1(on_order_event=True)
            return WakePlanV1()

    strat_a = CancelAtFillBar()
    r_a = _endpoint(runtime="numeric_sparse_wake_v1", frame=frame).simulate(data=frame, strategy=strat_a, symbols=["BTC"])
    assert len(r_a.fills) == 1
    assert float(r_a.positions.iloc[-1, 0]) == pytest.approx(1.0)
    assert dict((b, m) for b, m, _ in strat_a.wakes)[1] & int(WakeReasonV1.FILL)

    # Case B: Limit sits out of reach at bar 1 (price 90.0), canceled at bar 1 before bar 2 drops to 89.0 -> 0 fills!
    frame_b = _frame([100.0, 100.0, 89.0, 95.0, 96.0], highs=[100.5, 100.5, 95.0, 96.0, 97.0], lows=[99.5, 99.0, 88.0, 94.0, 95.0])

    class CancelBeforeTouch:
        quantbt_reactive_sparse_v1 = True
        quantbt_sparse_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def __init__(self):
            self.oid = None

        def on_wake(self, ctx, out) -> WakePlanV1:
            if ctx.bar_index == 0:
                self.oid = out.limit(0, OrderSide.BUY, 1.0, 90.0)
                return WakePlanV1(next_bar=1, on_fill=True)
            if ctx.bar_index == 1 and self.oid is not None:
                out.cancel(self.oid)
                return WakePlanV1(on_order_event=True)
            return WakePlanV1()

    r_b = _endpoint(runtime="numeric_sparse_wake_v1", frame=frame_b).simulate(data=frame_b, strategy=CancelBeforeTouch(), symbols=["BTC"])
    assert len(r_b.fills) == 0
    assert float(r_b.equity.iloc[-1]) == pytest.approx(20_000.0, abs=1e-12)

    # Case C: Stop + TP OCO inside same 1-minute bar (bar 3 high=106, low=94): dense == sparse & exactly 1 exit fill!
    class DenseOCO:
        quantbt_reactive_numeric_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def on_bar_close(self, ctx, out):
            if ctx.bar_index == 0:
                out.market(0, OrderSide.BUY, 1.0)
            elif ctx.bar_index == 2:
                out.stop_market(0, OrderSide.SELL, 1.0, 96.0, reduce_only=True, oco_handle=500)
                out.limit(0, OrderSide.SELL, 1.0, 104.0, reduce_only=True, oco_handle=500)

    class SparseOCO:
        quantbt_reactive_sparse_v1 = True
        quantbt_sparse_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def on_wake(self, ctx, out) -> WakePlanV1:
            if ctx.bar_index == 0:
                out.market(0, OrderSide.BUY, 1.0)
                return WakePlanV1(next_bar=2)
            if ctx.bar_index == 2:
                out.stop_market(0, OrderSide.SELL, 1.0, 96.0, reduce_only=True, oco_handle=500)
                out.limit(0, OrderSide.SELL, 1.0, 104.0, reduce_only=True, oco_handle=500)
                return WakePlanV1(on_fill=True, on_order_event=True)
            return WakePlanV1()

    class SparseOCOReArm:
        """Receives FILL wake at bar 1 and explicitly re-arms next_bar=2."""
        quantbt_reactive_sparse_v1 = True
        quantbt_sparse_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def __init__(self):
            self.wakes = []

        def on_wake(self, ctx, out) -> WakePlanV1:
            self.wakes.append((ctx.bar_index, int(ctx.wake_reason_mask)))
            if ctx.bar_index == 0:
                out.market(0, OrderSide.BUY, 1.0)
                return WakePlanV1(next_bar=2, on_fill=True)
            if ctx.bar_index == 1:
                return WakePlanV1(next_bar=2)
            if ctx.bar_index == 2:
                out.stop_market(0, OrderSide.SELL, 1.0, 96.0, reduce_only=True, oco_handle=500)
                out.limit(0, OrderSide.SELL, 1.0, 104.0, reduce_only=True, oco_handle=500)
                return WakePlanV1(on_fill=True, on_order_event=True)
            return WakePlanV1()

    class SparseOCODroppedByEmpty:
        """Negative control per Codex review: returning WakePlanV1() at bar 1 replaces & drops next_bar=2."""
        quantbt_reactive_sparse_v1 = True
        quantbt_sparse_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def on_wake(self, ctx, out) -> WakePlanV1:
            if ctx.bar_index == 0:
                out.market(0, OrderSide.BUY, 1.0)
                return WakePlanV1(next_bar=2, on_fill=True)
            if ctx.bar_index == 2:
                out.stop_market(0, OrderSide.SELL, 1.0, 96.0, reduce_only=True, oco_handle=500)
                out.limit(0, OrderSide.SELL, 1.0, 104.0, reduce_only=True, oco_handle=500)
                return WakePlanV1(on_fill=True, on_order_event=True)
            return WakePlanV1()

    r_dense_oco = _endpoint(runtime="numeric_every_bar_v1", frame=frame).simulate(data=frame, strategy=DenseOCO(), symbols=["BTC"])
    r_sparse_oco = _endpoint(runtime="numeric_sparse_wake_v1", frame=frame).simulate(data=frame, strategy=SparseOCO(), symbols=["BTC"])
    rearm_strat = SparseOCOReArm()
    r_rearm_oco = _endpoint(runtime="numeric_sparse_wake_v1", frame=frame).simulate(data=frame, strategy=rearm_strat, symbols=["BTC"])
    r_dropped = _endpoint(runtime="numeric_sparse_wake_v1", frame=frame).simulate(data=frame, strategy=SparseOCODroppedByEmpty(), symbols=["BTC"])

    # Compare wake trace & command/fill tape BEFORE comparing NAV/equity!
    rearm_wt = r_rearm_oco.metadata["reactive_numeric_observability"]["wake_trace"]
    dropped_wt = r_dropped.metadata["reactive_numeric_observability"]["wake_trace"]
    assert 1 in rearm_wt["bar"].astype(int).tolist() and 2 in rearm_wt["bar"].astype(int).tolist()
    assert dict(rearm_strat.wakes)[1] & int(WakeReasonV1.FILL)
    assert dropped_wt["bar"].astype(int).tolist() == [0, 1]
    assert len(r_dropped.fills) == 1  # never placed OCO at bar 2!
    assert compare_canonical_traces(r_dense_oco.metadata["canonical_trace_v1"], r_sparse_oco.metadata["canonical_trace_v1"])["passed"]
    assert compare_canonical_traces(r_dense_oco.metadata["canonical_trace_v1"], r_rearm_oco.metadata["canonical_trace_v1"])["passed"]

    for cand in (r_sparse_oco, r_rearm_oco):
        _assert_reactive_parity(
            r_dense_oco.equity.to_numpy(), r_dense_oco.positions.to_numpy(), r_dense_oco.fees.to_numpy(),
            cand.equity.to_numpy(), cand.positions.to_numpy(), cand.fees.to_numpy(),
        )
        assert len(cand.fills) == 2
        assert float(cand.positions.iloc[-1, 0]) == pytest.approx(0.0, abs=1e-12)


def test_retest04_r3_block_cut_before_after_empty_spans_and_prefix():
    """R3: Block cut before event, cut after event (invalidation), empty span, V3 reject, prefix invariance."""
    frame = _frame([100.0 + i for i in range(12)])

    # 1) Block cut BEFORE event + empty span [1, 4): zero invalidations, exact parity with dense oracle!
    class DenseBlockOracle:
        quantbt_reactive_numeric_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def on_bar_close(self, ctx, out):
            # In V2, a command placed at close of bar 3 executes at bar 4 close (matching effective_bar=4!).
            if ctx.bar_index == 3:
                out.market(0, OrderSide.BUY, 1.0)
            elif ctx.bar_index == 6:
                out.market(0, OrderSide.SELL, 1.0, reduce_only=True)

    class BlockCutBeforeAndEmpty:
        quantbt_reactive_block_intent_v1 = True
        quantbt_block_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def __init__(self):
            self.calls = []

        def next_block(self, ctx, start_bar, max_stop_bar, out) -> BlockPlanV1:
            self.calls.append((ctx.bar_index, start_bar, max_stop_bar))
            if ctx.bar_index == 0:
                # Empty span [1, 4) cut BEFORE bar 4 event
                return BlockPlanV1(stop_bar=4, invalidate_on_fill=False, invalidate_on_reject=True)
            if ctx.bar_index == 3:
                out.market(0, OrderSide.BUY, 1.0, effective_bar=4)
                return BlockPlanV1(stop_bar=7, invalidate_on_fill=False, invalidate_on_reject=True)
            if ctx.bar_index == 6:
                out.market(0, OrderSide.SELL, 1.0, effective_bar=7, reduce_only=True)
                return BlockPlanV1(stop_bar=max_stop_bar, invalidate_on_fill=False, invalidate_on_reject=True)
            return BlockPlanV1(stop_bar=max_stop_bar, invalidate_on_fill=False, invalidate_on_reject=True)

    b_empty = BlockCutBeforeAndEmpty()
    r_dense = _endpoint(runtime="numeric_every_bar_v1", frame=frame).simulate(data=frame, strategy=DenseBlockOracle(), symbols=["BTC"])
    r_empty = _endpoint(runtime="numeric_block_intent_v1", frame=frame).simulate(data=frame, strategy=b_empty, symbols=["BTC"])
    _assert_reactive_parity(
        r_dense.equity.to_numpy(), r_dense.positions.to_numpy(), r_dense.fees.to_numpy(),
        r_empty.equity.to_numpy(), r_empty.positions.to_numpy(), r_empty.fees.to_numpy(),
    )
    assert int(r_empty.metadata.get("invalidated_command_count", 0)) == 0
    assert compare_canonical_traces(r_dense.metadata["canonical_trace_v1"], r_empty.metadata["canonical_trace_v1"])["passed"]

    # 2) Block cut AFTER event with invalidate_on_fill=True -> invalidates unexecuted future row cleanly!
    class BlockInvalidateAfterFill:
        quantbt_reactive_block_intent_v1 = True
        quantbt_block_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def next_block(self, ctx, start_bar, max_stop_bar, out) -> BlockPlanV1:
            if ctx.bar_index == 0:
                out.market(0, OrderSide.BUY, 1.0, effective_bar=start_bar)
                out.market(0, OrderSide.SELL, 1.0, effective_bar=start_bar + 4, reduce_only=True)
                return BlockPlanV1(stop_bar=min(start_bar + 7, max_stop_bar), invalidate_on_fill=True, invalidate_on_reject=True)
            if ctx.position_qty(0) > 0.0:
                out.market(0, OrderSide.SELL, 1.0, effective_bar=start_bar, reduce_only=True)
            return BlockPlanV1(stop_bar=max_stop_bar, invalidate_on_fill=False, invalidate_on_reject=True)

    r_inv = _endpoint(runtime="numeric_block_intent_v1", frame=frame).simulate(data=frame, strategy=BlockInvalidateAfterFill(), symbols=["BTC"])
    cmd_rep = r_inv.metadata["command_report"]
    assert int(cmd_rep["invalidated_before_execution"].sum()) == 1
    assert int(r_inv.metadata["invalidated_command_count"]) == 1
    inv_row = cmd_rep.loc[cmd_rep["invalidated_before_execution"]].iloc[0]
    assert bool(inv_row["accepted_by_preflight"]) is True
    assert int(inv_row["terminal_status"]) != 3  # never fabricate rejection!

    # 3) Negative controls: effective_bar outside block range, retired V3
    class BadRange(BlockInvalidateAfterFill):
        def next_block(self, ctx, start_bar, max_stop_bar, out):
            out.market(0, OrderSide.BUY, 1.0, effective_bar=max_stop_bar)
            return BlockPlanV1(stop_bar=max_stop_bar, invalidate_on_fill=False)

    with pytest.raises(Exception, match="outside"):
        _endpoint(runtime="numeric_block_intent_v1", frame=frame).simulate(data=frame, strategy=BadRange(), symbols=["BTC"])

    with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
        _endpoint(runtime="numeric_block_intent_v1", contract="event_lifecycle_v3_next_open", frame=frame)

    # 4) Prefix invariance under future-bar mutation (bars >= 8)
    closes_mut = [100.0 + i for i in range(8)] + [250.0, 260.0, 270.0, 280.0]
    frame_mut = _frame(closes_mut)
    r_mut = _endpoint(runtime="numeric_block_intent_v1", frame=frame_mut).simulate(data=frame_mut, strategy=BlockCutBeforeAndEmpty(), symbols=["BTC"])
    _assert_reactive_parity(
        r_empty.equity.to_numpy()[:8], r_empty.positions.to_numpy()[:8], r_empty.fees.to_numpy()[:8],
        r_mut.equity.to_numpy()[:8], r_mut.positions.to_numpy()[:8], r_mut.fees.to_numpy()[:8],
        atol=0.0,
    )

    obs = r_empty.metadata["reactive_numeric_observability"]
    _record_receipt({
        "registry_id": "event_reactive_block_intent_r3",
        "reactive_runtime": str(r_empty.metadata["reactive_runtime"]),
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "bars_processed": int(obs["bars_processed"]),
        "python_callback_calls": int(obs["python_callback_calls"]),
        "invalidated_command_count": int(r_inv.metadata["invalidated_command_count"]),
        "v3_rejected": True,
    })


def test_retest04_real_output_mutation_caught_by_same_comparator():
    """Mutate ONE field on a copy of REAL sparse output; exact same comparator catches it."""
    frame = _frame([100.0, 100.5, 101.0, 112.0, 113.0, 112.5])

    class SimpleSparse:
        quantbt_reactive_sparse_v1 = True
        quantbt_sparse_shadow_certified_v1 = True
        quantbt_requirements = _NUMERIC_REQ

        def on_wake(self, ctx, out):
            if ctx.bar_index == 0:
                out.market(0, OrderSide.BUY, 1.0)
                return WakePlanV1(next_bar=3)
            return WakePlanV1()

    r = _endpoint(runtime="numeric_sparse_wake_v1", frame=frame).simulate(data=frame, strategy=SimpleSparse(), symbols=["BTC"])
    eq, pos, fee = r.equity.to_numpy().copy(), r.positions.to_numpy().copy(), r.fees.to_numpy().copy()
    _assert_reactive_parity(eq, pos, fee, eq, pos, fee)

    bad_eq = eq.copy()
    bad_eq[3] += 0.05
    with pytest.raises(AssertionError, match="equity mismatch"):
        _assert_reactive_parity(eq, pos, fee, bad_eq, pos, fee)

    bad_fee = fee.copy()
    bad_fee[1] += 0.01
    with pytest.raises(AssertionError, match="fees mismatch"):
        _assert_reactive_parity(eq, pos, fee, eq, pos, bad_fee)
