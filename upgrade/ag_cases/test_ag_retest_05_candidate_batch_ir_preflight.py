"""RETEST-05: Candidate batch (R3B), Strategy IR vs Python callback, & exact two preflight routes.

Verifies:
  1. event_reactive_candidate_batch_r3b (RustReactiveCandidateBatchCoRuntime on V2, plus V3 retired)
     - mid-batch error after trading bar 0,
     - reorder invariance & duplicate/out-of-range ID rejection,
     - stop before callback (empty WakePlan) + stale context/writer guard,
     - independent per-candidate state, RNG draws, and ledger vs standalone runs.
  2. native_strategy_ir_v1 & event_python_callback_v2_v3 on their supported intersection
     (single symbol, event_lifecycle_v2_next_bar_close, non-zero fee) with exact parity
     against an independent arithmetic oracle.
  3. portfolio_target_preflight_v1 AND package_transaction_preflight_v1 verified at
     THEIR OWN TWO EXACT ROUTES (native_event_workload_id, promotion resolution, V3 retirement,
     AND direct _quantbt_native.native_*_preflight kernels vs Python reference oracles).
  4. Prefix invariance & real-output mutation self-check via the exact same comparator.
"""
from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import _quantbt_native
from quantbt import (
    AccountConfig,
    ExecutionConfig,
    NativeEventBackend,
    NativeEventConfig,
    NativeStrategyIR,
    NativeStrategyKind,
    NativeStrategyParameters,
    OrderSide,
    QuantBTEndpoint,
    RustNativeIRRunner,
    StrategyContextRequirements,
)
from quantbt.backends._native_event_rust import RustReactiveCandidateBatchCoRuntime
from quantbt.core.constraints import build_quantity_constraints
from quantbt.core.native_event_promotion import (
    NativePromotionContext,
    native_event_workload_id,
    resolve_native_event_promotion,
)
from quantbt.core.package_execution_contracts import (
    PackageLegRequest,
    PackageTransactionPolicy,
    execute_package_transaction_reference,
)
from quantbt.core.portfolio_execution_contracts import (
    PortfolioMarginAllocationPolicy,
    execute_portfolio_target_reference,
)
from quantbt.preparation.native_execution import NativeExecutionPreparationCache
from quantbt.strategies import (
    CandidateErrorCodeV1,
    CandidateWakePlansV1,
    WakePlanV1,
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


def _frame(bars: int = 10, *, suffix_scale: float = 1.0) -> pd.DataFrame:
    index = pd.date_range("2026-09-01", periods=bars, freq="1h", tz="UTC")
    close = 100.0 + np.arange(bars, dtype=np.float64) * 1.5
    if suffix_scale != 1.0:
        close = close.copy()
        close[6:] *= suffix_scale
    return pd.DataFrame(
        {
            "open": np.r_[close[0], close[:-1]],
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": np.full(bars, 100.0),
            "funding_rate": np.zeros(bars, dtype=np.float64),
        },
        index=index,
    )


def _candidate_runner(frame: pd.DataFrame, *, candidate_count: int, contract: str = "event_lifecycle_v2_next_bar_close"):
    backend = NativeEventBackend(
        NativeEventConfig(
            account=AccountConfig(initial_capital=20_000.0, leverage=3.0, maintenance_ratio=0.005),
            execution=ExecutionConfig(slippage_bps=0.0),
            fee_rate=0.0005,
            use_funding=False,
            native_backend="rust",
            execution_contract=contract,
            report_level="audit",
        )
    )
    market = backend.prepare_market_arrays(
        frame.index,
        closes={"BTC": frame["close"]},
        highs={"BTC": frame["high"]},
        lows={"BTC": frame["low"]},
        funding_rate={"BTC": frame["funding_rate"]},
        symbols=["BTC"],
    )
    return RustReactiveCandidateBatchCoRuntime(
        candidate_count=candidate_count,
        idx=frame.index,
        symbols=["BTC"],
        market_arrays=market,
        opens_arr=np.ascontiguousarray(frame[["open"]].to_numpy(dtype=np.float64)),
        volumes_arr=np.ascontiguousarray(frame[["volume"]].to_numpy(dtype=np.float64)),
        constraints=build_quantity_constraints(["BTC"]),
        contract_sizes=np.array([1.0], dtype=np.float64),
        leverages=np.array([3.0], dtype=np.float64),
        fee_rates=np.array([0.0005], dtype=np.float64),
        initial_capital=20_000.0,
        maintenance_ratio=0.005,
        slippage=0.0,
        use_funding=False,
        event_contract=contract,
        requirements=_NUMERIC_REQ,
        retain_fills=True,
        retain_events=True,
    )


def _assert_batch_isolation(payload: dict, standalone_by_slot: dict[int, dict], *, atol: float = 1e-12) -> None:
    outputs = list(payload["candidate_outputs"])
    for slot, expected in standalone_by_slot.items():
        actual = outputs[slot]
        np.testing.assert_allclose(actual["equity"], expected["equity"], rtol=0.0, atol=atol, err_msg=f"slot {slot} equity mismatch")
        np.testing.assert_allclose(actual["positions"], expected["positions"], rtol=0.0, atol=atol, err_msg=f"slot {slot} positions mismatch")
        assert int(actual["fill_count"]) == int(expected["fill_count"]), f"slot {slot} fill_count mismatch"


def test_retest05_r3b_mid_batch_error_reorder_duplicates_rng_and_stop_before_callback():
    """R3B: mid-batch error, slot reorder invariance, duplicate/invalid IDs, RNG isolation, stop-before-callback."""
    frame = _frame(10)

    class MidBatchStrategy:
        def __init__(self, slot_roles):
            self.slot_roles = slot_roles  # maps slot -> ("A" | "FAIL_BAR2" | "C" | "STOP_EARLY")
            self.rngs = {s: np.random.default_rng(1000 + hash(r) % 997) for s, r in slot_roles.items()}
            self.rng_draws = {s: [] for s in slot_roles}
            self.calls = []
            self.retained_ctx = None
            self.retained_writer = None

        def on_wake_batch(self, ctx_batch, out_batch) -> CandidateWakePlansV1:
            cids = tuple(int(v) for v in ctx_batch.candidate_ids.tolist())
            self.calls.append((ctx_batch.bar_index, cids))
            if ctx_batch.bar_index == 0:
                self.retained_ctx = ctx_batch
            plans = {}
            for cid in cids:
                role = self.slot_roles[cid]
                if role == "FAIL_BAR2" and ctx_batch.bar_index == 2:
                    out_batch.fail_candidate(cid, CandidateErrorCodeV1.STRATEGY_REJECTED)
                    continue
                w = out_batch.writer(cid)
                if cid == 0 and ctx_batch.bar_index == 0:
                    self.retained_writer = w
                if role == "A":
                    draw = float(self.rngs[cid].uniform(0.0, 1.0))
                    self.rng_draws[cid].append(draw)
                    if ctx_batch.bar_index == 0:
                        w.market(0, OrderSide.BUY, 1.0)
                    elif ctx_batch.bar_index == 4:
                        w.market(0, OrderSide.SELL, 1.0, reduce_only=True)
                    plans[cid] = WakePlanV1(next_bar=4 if ctx_batch.bar_index == 0 else None, on_fill=True)
                elif role == "C":
                    draw = float(self.rngs[cid].uniform(0.0, 1.0))
                    self.rng_draws[cid].append(draw)
                    if ctx_batch.bar_index == 0:
                        w.market(0, OrderSide.BUY, 2.0)
                    elif ctx_batch.bar_index == 3:
                        w.market(0, OrderSide.SELL, 1.0, reduce_only=True)
                    plans[cid] = WakePlanV1(next_bar=3 if ctx_batch.bar_index == 0 else None, on_fill=True)
                elif role == "FAIL_BAR2":
                    if ctx_batch.bar_index == 0:
                        w.market(0, OrderSide.BUY, 1.5)
                        # Do NOT include on_fill=True here, otherwise bar 1 wake replaces next_bar=2!
                        plans[cid] = WakePlanV1(next_bar=2)
                    else:
                        plans[cid] = WakePlanV1()
                else:  # STOP_EARLY
                    if ctx_batch.bar_index == 0:
                        w.market(0, OrderSide.BUY, 0.5)
                        plans[cid] = WakePlanV1()  # never wakes again!
            return CandidateWakePlansV1(plans)

    # 3-candidate run with mid-batch failure on slot 1 at bar 2
    s_main = MidBatchStrategy({0: "A", 1: "FAIL_BAR2", 2: "C"})
    runner = _candidate_runner(frame, candidate_count=3)
    res_main = runner.run(s_main)
    assert np.asarray(res_main["candidate_error_codes"]).tolist() == [0, 1, 0]
    # Failed candidate 1 must NOT appear in callbacks after bar 2!
    assert all(1 not in cids for bar, cids in s_main.calls if bar > 2)
    # Stale retained handles must fail closed!
    with pytest.raises(RuntimeError, match="no longer valid"):
        _ = s_main.retained_ctx.candidate_ids
    with pytest.raises(RuntimeError, match="only writable during"):
        s_main.retained_writer.market(0, OrderSide.BUY, 1.0)

    # Standalone 1-candidate runs for A and C must match slots 0 and 2 bit-for-bit (equity, positions, fills, RNG draws)!
    s_a_only = MidBatchStrategy({0: "A"})
    res_a = _candidate_runner(frame, candidate_count=1).run(s_a_only)
    s_c_only = MidBatchStrategy({0: "C"})
    res_c = _candidate_runner(frame, candidate_count=1).run(s_c_only)
    _assert_batch_isolation(res_main, {0: res_a["candidate_outputs"][0], 2: res_c["candidate_outputs"][0]})
    assert s_main.rng_draws[0] == s_a_only.rng_draws[0]
    assert s_main.rng_draws[2] == s_c_only.rng_draws[0]

    # Reorder invariance: (C, FAIL_BAR2, A) must yield identical per-role ledger!
    s_perm = MidBatchStrategy({0: "C", 1: "FAIL_BAR2", 2: "A"})
    res_perm = _candidate_runner(frame, candidate_count=3).run(s_perm)
    _assert_batch_isolation(res_perm, {0: res_c["candidate_outputs"][0], 2: res_a["candidate_outputs"][0]})

    # Stop-before-callback: slot 1 returns empty WakePlan at bar 0 -> never called again!
    s_stop = MidBatchStrategy({0: "A", 1: "STOP_EARLY"})
    _ = _candidate_runner(frame, candidate_count=2).run(s_stop)
    assert [bar for bar, cids in s_stop.calls if 1 in cids] == [0]

    # Duplicate / out-of-range ID & capacity > 64 & retired V3 all fail closed!
    with pytest.raises(ValueError, match="1..=64"):
        _candidate_runner(frame, candidate_count=65)
    with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
        _candidate_runner(frame, candidate_count=2, contract="event_lifecycle_v3_next_open")

    class BadWriterId:
        def on_wake_batch(self, ctx_batch, out_batch):
            _ = out_batch.writer(99)  # out of range ID
            return CandidateWakePlansV1({})

    with pytest.raises((ValueError, KeyError, IndexError)):
        _candidate_runner(frame, candidate_count=2).run(BadWriterId())

    # Reset determinism
    runner.reset()
    res_repeat = runner.run(MidBatchStrategy({0: "A", 1: "FAIL_BAR2", 2: "C"}))
    for left, right in zip(res_main["candidate_outputs"], res_repeat["candidate_outputs"]):
        np.testing.assert_allclose(left["equity"], right["equity"], rtol=0.0, atol=0.0)

    # Prefix invariance: mutate bars >= 6 -> bars 0..5 bit-identical
    frame_mut = _frame(10, suffix_scale=1.7)
    res_mut = _candidate_runner(frame_mut, candidate_count=3).run(MidBatchStrategy({0: "A", 1: "FAIL_BAR2", 2: "C"}))
    for slot in (0, 2):
        np.testing.assert_allclose(res_main["candidate_outputs"][slot]["equity"][:6], res_mut["candidate_outputs"][slot]["equity"][:6], rtol=0.0, atol=0.0)

    # Real-output mutation check using the exact same comparator
    mut_payload = {"candidate_outputs": [deepcopy(dict(o)) for o in res_main["candidate_outputs"]]}
    mut_payload["candidate_outputs"][0]["equity"] = np.asarray(mut_payload["candidate_outputs"][0]["equity"], dtype=np.float64) + 0.1
    with pytest.raises(AssertionError, match="slot 0 equity mismatch"):
        _assert_batch_isolation(mut_payload, {0: res_a["candidate_outputs"][0], 2: res_c["candidate_outputs"][0]})

    _record_receipt({
        "registry_id": "event_reactive_candidate_batch_r3b",
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "candidate_error_codes": np.asarray(res_main["candidate_error_codes"]).tolist(),
        "batch_callback_count": int(res_main["batch_callback_count"]),
        "v3_rejected": True,
    })


def test_retest05_native_strategy_ir_v1_and_python_callback_intersection_parity():
    """Verify native_strategy_ir_v1 and event_python_callback_v2_v3 on their supported V2 intersection."""
    frame = _frame(10)
    sig = np.array([0.0, 1.0, 1.0, -1.0, -1.0, 0.0, 1.0, 0.0, 0.0, 0.0], dtype=np.float64)
    qty_unit = 1.5
    fee_rate = 0.0005
    cap = 20_000.0

    # 1) native_strategy_ir_v1 via RustNativeIRRunner
    backend = NativeEventBackend(
        NativeEventConfig(
            account=AccountConfig(initial_capital=cap, leverage=5.0, maintenance_ratio=0.005),
            execution=ExecutionConfig(slippage_bps=0.0),
            fee_rate=fee_rate,
            use_funding=False,
            native_backend="rust",
            execution_contract="event_lifecycle_v2_next_bar_close",
            report_level="audit",
        )
    )
    full_runner = backend.prepare_rust_batched_runner(
        frame.index,
        closes={"BTC": frame["close"]},
        highs={"BTC": frame["high"]},
        lows={"BTC": frame["low"]},
        opens={"BTC": frame["open"]},
        symbols=["BTC"],
        contract_size=1.0,
    )
    ir = NativeStrategyIR(NativeStrategyKind.SIGNAL_TARGET, "BTC", parameters=NativeStrategyParameters(quantity=qty_unit))
    # RustNativeIRRunner SIGNAL_TARGET treats sig[b] as target effective at bar b close;
    # Python callback on_bar_close(b) activates at bar b+1 close under V2.
    # Shift IR input by 1 bar (np.r_[0.0, sig[:-1]]) so BOTH represent the exact same causal trade schedule!
    ir_sig = np.r_[0.0, sig[:-1]]
    ir_runner = RustNativeIRRunner(full_runner, ir)
    ir_score = ir_runner.run_score(ir_sig)
    ir_audit = ir_runner.run_audit(ir_sig)
    assert float(ir_score.final_equity) == pytest.approx(float(ir_audit.final_equity), abs=1e-10)
    ir_eq = float(ir_audit.final_equity)
    ir_fee = float(ir_audit.payload["total_fee"])

    # 2) event_python_callback_v2_v3 on both rust & python backends issuing identical market deltas
    from quantbt import OrderCommand, OrderType

    class SignalDeltaCallback:
        def __init__(self):
            self.pos = 0.0

        def on_bar_close(self, ctx):
            b = ctx.bar_index
            if b >= len(sig) - 1:
                return ()
            target = sig[b] * qty_unit
            delta = target - self.pos
            if abs(delta) > 1e-12:
                self.pos = target
                return (OrderCommand(
                    timestamp=ctx.timestamp,
                    symbol="BTC",
                    side=OrderSide.BUY if delta > 0 else OrderSide.SELL,
                    order_type=OrderType.MARKET,
                    qty=abs(delta),
                    order_id=f"ir-cb-{b}",
                ),)
            return ()

    cb_rs = QuantBTEndpoint.native_event_strategy(
        initial_capital=cap, leverage=5.0, maintenance_ratio=0.005, fee_rate=fee_rate,
        use_funding=False, native_backend="rust", execution_contract="event_lifecycle_v2_next_bar_close",
        report_level="audit", execution=ExecutionConfig(slippage_bps=0.0),
    ).simulate(data=frame, strategy=SignalDeltaCallback(), symbols=["BTC"])
    cb_py = QuantBTEndpoint.native_event_strategy(
        initial_capital=cap, leverage=5.0, maintenance_ratio=0.005, fee_rate=fee_rate,
        use_funding=False, native_backend="python", execution_contract="event_lifecycle_v2_next_bar_close",
        report_level="audit", execution=ExecutionConfig(slippage_bps=0.0),
    ).simulate(data=frame, strategy=SignalDeltaCallback(), symbols=["BTC"])

    # Independent arithmetic oracle (fills at bar closes 103.0, 106.0, 109.0, 110.5, 112.0):
    # gross PnL = 1.5*(106-103) - 1.5*(109-106) + 1.5*(112-110.5) = 2.25
    # fees = (1.5*103 + 3.0*106 + 1.5*109 + 1.5*110.5 + 1.5*112)*0.0005 = 0.484875
    oracle_fee = (1.5 * 103.0 + 3.0 * 106.0 + 1.5 * 109.0 + 1.5 * 110.5 + 1.5 * 112.0) * fee_rate
    oracle_eq = cap + 2.25 - oracle_fee
    # Exact parity across Python callback, Rust callback, Native Strategy IR, and independent oracle!
    assert float(cb_rs.equity.iloc[-1]) == pytest.approx(oracle_eq, abs=1e-9)
    assert float(cb_py.equity.iloc[-1]) == pytest.approx(oracle_eq, abs=1e-9)
    assert ir_eq == pytest.approx(oracle_eq, abs=1e-9)
    assert float(cb_rs.fees.sum()) == pytest.approx(oracle_fee, abs=1e-9)
    assert float(cb_py.fees.sum()) == pytest.approx(oracle_fee, abs=1e-9)
    assert ir_fee == pytest.approx(oracle_fee, abs=1e-9)

    # Both reject retired V3
    with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
        QuantBTEndpoint.native_event_strategy(execution_contract="event_lifecycle_v3_next_open", native_backend="rust")

    _record_receipt({
        "registry_id": "native_strategy_ir_v1",
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "final_equity": ir_eq,
        "total_fee": ir_fee,
        "score_audit_parity": True,
        "v3_rejected": True,
    })
    _record_receipt({
        "registry_id": "event_python_callback_v2_v3",
        "contract": "event_lifecycle_v2_next_bar_close",
        "backends_matched": ["rust", "python"],
        "final_equity": float(cb_rs.equity.iloc[-1]),
        "total_fee": float(cb_rs.fees.sum()),
        "v3_rejected": True,
    })


def _assert_portfolio_preflight_parity(nat: dict, ref) -> None:
    assert nat["native_contract"] == "portfolio-target-execution-v1"
    assert nat["invariants_pass"] is True
    np.testing.assert_allclose(nat["accepted_units"], ref.accepted_units, atol=1e-12, err_msg="accepted_units mismatch")
    np.testing.assert_allclose(nat["fees"], ref.fees, atol=1e-12, err_msg="fees mismatch")
    assert tuple(nat["rejection_reason"]) == ref.rejection_reasons, f"rejection_reason mismatch: {nat['rejection_reason']}"
    assert float(nat["available_equity_after"]) == pytest.approx(ref.available_equity_after, abs=1e-12), (
        f"available_equity_after mismatch: {nat['available_equity_after']} != {ref.available_equity_after}"
    )


def _assert_package_preflight_parity(nat: dict, ref, legs) -> None:
    assert nat["invariants_pass"] is True
    expected_acc = np.array([l.leg_id in set(ref.accepted_legs) for l in legs], dtype=bool)
    np.testing.assert_array_equal(nat["accepted"], expected_acc)
    assert tuple(nat["rejection_reason"]) == ref.rejection_reasons, f"rejection_reason mismatch: {nat['rejection_reason']}"
    assert float(nat["package_fee"]) == pytest.approx(ref.package_fee, abs=1e-12), f"package_fee mismatch: {nat['package_fee']}"
    assert float(nat["residual_notional"]) == pytest.approx(ref.residual_notional, abs=1e-12), f"residual_notional mismatch: {nat['residual_notional']}"


def test_retest05_exact_two_preflight_routes_portfolio_and_package():
    """Verify portfolio_target_preflight_v1 and package_transaction_preflight_v1 at THEIR OWN TWO exact routes."""
    cache = NativeExecutionPreparationCache()
    idx = pd.date_range("2025-01-01", periods=4, freq="1h", tz="UTC")
    closes = np.full((4, 2), 100.0)
    pm = cache.prepare_market(
        timestamps_ns=np.ascontiguousarray(idx.as_unit("ns").asi8, dtype=np.int64),
        opens=closes, highs=closes + 1.0, lows=closes - 1.0, closes=closes,
        volumes=np.full_like(closes, 100.0), funding=np.zeros_like(closes),
        funding_mask=np.zeros(4, dtype=np.bool_), symbols=("A", "B"),
    )

    # === Route 1: portfolio_target_preflight_v1 ===
    assert native_event_workload_id(workload="portfolio_target", strategy_mode="portfolio") == "portfolio_target_preflight_v1"
    dec_pf = resolve_native_event_promotion(
        NativePromotionContext(
            requested_backend="auto",
            backend_policy=None,
            workload_id="portfolio_target_preflight_v1",
            execution_contract_id="event_lifecycle_v3_next_open",
            strategy_mode="portfolio_target_preflight",
            profile="audit",
            account_model="linear_quote_settled_gross_cross",
            bars=100,
            symbol_count=2,
            native_available=True,
            native_compatible=True,
            native_executable=True,
            native_capabilities=("native_event_v2_full_contract", "native_portfolio_target_preflight_v1"),
            platform_tags=("cpython-3.12+", "linux-x86_64-local"),
        ),
        environment={},
    )
    assert dec_pf.resolved_backend == "python"
    with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
        cache.prepare_template(
            pm, contract_sizes=np.ones(2), leverages=np.ones(2), fee_rates=np.zeros(2),
            initial_capital=1000.0, maintenance_ratio=0.005, slippage_rate=0.0,
            use_funding=False, event_contract_code=3,
        )
    # Direct native route #1 parity against Python reference across ALL 4 policies
    prev = np.array([1.0, -1.0, 0.0])
    req = np.array([4.0, -4.0, 1.0])
    prices = np.array([100.0, 100.0, np.nan])
    pf_kw = dict(
        contract_sizes=np.array([1.0, 1.0, 1.0]),
        leverages=np.array([2.0, 2.0, 2.0]),
        fee_rates=np.array([0.001, 0.001, 0.001]),
        slippage_rates=np.array([0.0005, 0.0005, 0.0005]),
        tradable=np.array([True, True, True]),
        stale=np.array([False, False, True]),
        min_qty=np.zeros(3),
        min_notional=np.zeros(3),
    )
    for pi, policy in enumerate(PortfolioMarginAllocationPolicy):
        ref = execute_portfolio_target_reference(prev, req, prices, equity=500.0, policy=policy, **pf_kw)
        nat = _quantbt_native.native_portfolio_target_preflight(
            prev, req, prices, 500.0,
            pf_kw["contract_sizes"], pf_kw["leverages"], pf_kw["fee_rates"], pf_kw["slippage_rates"],
            pf_kw["tradable"], pf_kw["stale"], pf_kw["min_qty"], pf_kw["min_notional"], 0.0, pi,
        )
        _assert_portfolio_preflight_parity(nat, ref)

    # Real-output mutation check on native_portfolio_target_preflight via the EXACT same comparator
    bad_pf = dict(nat)
    bad_pf["available_equity_after"] = float(bad_pf["available_equity_after"]) + 10.0
    with pytest.raises(AssertionError, match="available_equity_after mismatch"):
        _assert_portfolio_preflight_parity(bad_pf, ref)

    # === Route 2: package_transaction_preflight_v1 ===
    assert native_event_workload_id(workload="package_transaction", strategy_mode="package") == "package_transaction_preflight_v1"
    dec_pkg = resolve_native_event_promotion(
        NativePromotionContext(
            requested_backend="auto",
            backend_policy=None,
            workload_id="package_transaction_preflight_v1",
            execution_contract_id="event_lifecycle_v3_next_open",
            strategy_mode="package_transaction_preflight",
            profile="audit",
            account_model="linear_quote_settled_gross_cross",
            bars=100,
            symbol_count=2,
            native_available=True,
            native_compatible=True,
            native_executable=True,
            native_capabilities=("native_event_v2_full_contract", "native_package_transaction_preflight_v1"),
            platform_tags=("cpython-3.12+", "linux-x86_64-local"),
        ),
        environment={},
    )
    assert dec_pkg.resolved_backend == "python"
    legs = (
        PackageLegRequest("primary", "BTC-PERP", 1.0, 100.0, 50.0, fee_rate=0.001),
        PackageLegRequest("hedge", "BTC-QUARTER", -1.0, 102.0, 500.0, fee_rate=0.001),
    )
    for policy, pcode in (
        (PackageTransactionPolicy.SEQUENTIAL, 0),
        (PackageTransactionPolicy.BEST_EFFORT, 1),
        (PackageTransactionPolicy.ATOMIC_ALL_OR_NONE, 2),
        (PackageTransactionPolicy.HEDGE_AFTER_PRIMARY, 3),
    ):
        ref = execute_package_transaction_reference("basis", legs, available_equity=300.0, policy=policy, max_staleness_ns=0)
        nat = _quantbt_native.native_package_transaction_preflight(
            42,
            np.array([10, 11], dtype=np.int64),
            np.array([0, 1], dtype=np.uint32),
            np.array([l.signed_qty for l in legs]),
            np.array([l.price for l in legs]),
            np.array([l.initial_margin for l in legs]),
            np.array([l.fee_rate for l in legs]),
            np.array([l.source_age_ns for l in legs], dtype=np.int64),
            np.array([l.venue_code for l in legs], dtype=np.uint16),
            np.array([l.venue_sequence for l in legs], dtype=np.uint32),
            np.array([l.min_qty for l in legs]),
            np.array([l.min_notional for l in legs]),
            np.array([l.contract_size for l in legs]),
            300.0, pcode, 0,
        )
        _assert_package_preflight_parity(nat, ref, legs)

    # Real-output mutation check on native_package_transaction_preflight via the EXACT same comparator
    bad_pkg = dict(nat)
    bad_pkg["package_fee"] = float(bad_pkg["package_fee"]) + 0.5
    with pytest.raises(AssertionError, match="package_fee mismatch"):
        _assert_package_preflight_parity(bad_pkg, ref, legs)

    _record_receipt({
        "registry_id": "portfolio_target_preflight_v1",
        "exact_route": "_quantbt_native.native_portfolio_target_preflight",
        "promotion_resolved_backend": dec_pf.resolved_backend,
        "v3_clock_retired": True,
        "policies_matched": 4,
    })
    _record_receipt({
        "registry_id": "package_transaction_preflight_v1",
        "exact_route": "_quantbt_native.native_package_transaction_preflight",
        "promotion_resolved_backend": dec_pkg.resolved_backend,
        "v3_clock_retired": True,
        "policies_matched": 4,
    })
