"""RETEST-02: Native WFO depth retest.

Verifies BOTH native WFO workloads independently:
  - shared_portfolio_target_wfo_v1 (NativeTargetWfoRuntimeV2)
  - native_wfo_prepared_signal_v2 (NativeWfoRuntimeV2, proving BOTH W1 and W2)

Key coverage per RETEST_AG94_103_VI.md #2:
  - Fixed 2 candidates and 2 small folds (no large optimizers!).
  - Every (candidate, fold) compared against standalone run with identical capital.
  - Forced reject (missing policy, workers>1, cancel, unfunded bar, invalid ID,
    incompatible plan, drift) and reset recovery.
  - Test-suffix mutation preserves fold-1 selection prefix bit-for-bit.
  - Explicitly contrasts scoring_backend="endpoint" vs native WFO.
  - Real-output mutation self-check via the exact same comparator.
"""
from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ExecutionConfig,
    NativeEventBackend,
    NativeEventConfig,
    NativeIRFold,
    NativeStrategyIR,
    NativeStrategyKind,
    NativeStrategyParameters,
    QuantBTEndpoint,
    RustNativeIRRunner,
)
from quantbt.backends.native_wfo import NativeTargetWfoRuntimeV2, NativeWfoRuntimeV2
from quantbt.preparation.native_execution import NativeExecutionPreparationCache


def _record_receipt(entry: dict) -> None:
    out_dir = os.environ.get("AG_RETEST_OUT_DIR")
    if not out_dir:
        return
    path = Path(out_dir) / "workload_receipts.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    existing.append(entry)
    path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")


def _shared_fixture(bars: int = 10, *, close_override: np.ndarray | None = None):
    index = pd.date_range("2025-01-01", periods=bars, freq="1h", tz="UTC")
    base = np.array([100.0, 101.0, 103.0, 99.0, 97.0, 102.0, 105.0, 101.0, 104.0, 106.0])[:bars]
    closes = np.column_stack([base, base + 17.0]).astype(np.float64)
    if close_override is not None:
        closes = close_override.copy()
    funding = np.zeros_like(closes)
    funding[5, :] = 0.0001
    funding_mask = np.zeros(bars, dtype=np.bool_)
    funding_mask[5] = True
    cache = NativeExecutionPreparationCache()
    market = cache.prepare_market(
        timestamps_ns=np.ascontiguousarray(index.as_unit("ns").asi8, dtype=np.int64),
        opens=closes,
        highs=closes + 2.0,
        lows=closes - 2.0,
        closes=closes,
        volumes=np.full_like(closes, 100.0),
        funding=funding,
        funding_mask=funding_mask,
        symbols=("S00", "S01"),
    )
    template = cache.prepare_template(
        market,
        contract_sizes=np.array([2.0, 1.0], dtype=np.float64),
        leverages=np.array([3.0, 3.0], dtype=np.float64),
        fee_rates=np.array([0.0005, 0.0005], dtype=np.float64),
        initial_capital=10_000.0,
        maintenance_ratio=0.005,
        slippage_rate=0.0,
        use_funding=True,
        event_contract_code=2,
    )
    return cache, template, closes


def _signal_frame(bars: int = 18, *, suffix_scale: float = 1.0) -> pd.DataFrame:
    index = pd.date_range("2025-02-01", periods=bars, freq="1h", tz="UTC")
    base = 100.0 + np.cumsum(np.where(np.arange(bars) % 5 < 3, 0.6, -0.35))
    if suffix_scale != 1.0:
        base = base.copy()
        base[12:] = base[12:] * suffix_scale
    return pd.DataFrame(
        {
            "open": np.r_[base[0], base[:-1]],
            "high": base + 1.0,
            "low": base - 1.0,
            "close": base,
            "volume": np.full(bars, 1_000.0),
        },
        index=index,
    )


def _assert_shared_wfo_matches_standalone(score, cache, template, folds, targets, candidate_ids, *, policy: str) -> None:
    for fold in folds:
        local_template = cache.window_template(template, start=fold.test_start, end=fold.test_end)
        for ci, cid in enumerate(candidate_ids):
            direct = dict(
                cache.shared_portfolio_target_request(
                    local_template,
                    targets=targets[ci, fold.test_start : fold.test_end],
                    target_kind="units",
                    admission_policy=policy,
                    output_profile=0,
                ).core.execute()
            )
            mask = (score.candidate_id == cid) & (score.fold_id == fold.fold_id)
            assert int(mask.sum()) == 1, f"missing row for candidate={cid} fold={fold.fold_id}"
            slot = int(np.flatnonzero(mask)[0])
            assert float(score.final_equity[slot]) == pytest.approx(float(direct["final_equity"]), abs=1e-10), (
                f"final_equity mismatch c={cid} f={fold.fold_id}: {score.final_equity[slot]} vs {direct['final_equity']}"
            )
            assert float(score.total_fee[slot]) == pytest.approx(float(direct["total_fee"]), abs=1e-10), (
                f"total_fee mismatch c={cid} f={fold.fold_id}"
            )
            assert float(score.total_funding[slot]) == pytest.approx(float(direct["total_funding"]), abs=1e-10), (
                f"total_funding mismatch c={cid} f={fold.fold_id}"
            )
            assert float(score.turnover[slot]) == pytest.approx(float(direct["total_turnover"]), abs=1e-10), (
                f"turnover mismatch c={cid} f={fold.fold_id}"
            )
            assert str(score.terminal_fingerprint[slot]) == str(direct["native_execution_terminal_fingerprint"]), (
                f"terminal_fingerprint mismatch c={cid} f={fold.fold_id}"
            )


def _assert_signal_wfo_matches_standalone(score, ir_runner, folds, signals, parameters, candidate_ids) -> None:
    for fold in folds:
        oracle = ir_runner.run_fold_batch_score(signals, fold, parameter_matrix=parameters, workers=1)
        mask = score.fold_id == fold.fold_id
        assert int(mask.sum()) == len(candidate_ids), f"row count mismatch fold={fold.fold_id}"
        np.testing.assert_allclose(
            score.final_equity[mask],
            oracle.final_equity,
            rtol=0.0,
            atol=1e-11,
            err_msg=f"final_equity mismatch fold={fold.fold_id}",
        )
        np.testing.assert_allclose(
            score.total_fee[mask],
            oracle.total_fee,
            rtol=0.0,
            atol=1e-11,
            err_msg=f"total_fee mismatch fold={fold.fold_id}",
        )
        np.testing.assert_allclose(
            score.turnover[mask],
            oracle.turnover,
            rtol=0.0,
            atol=1e-11,
            err_msg=f"turnover mismatch fold={fold.fold_id}",
        )
        np.testing.assert_array_equal(score.fill_count[mask], oracle.fill_count)
        np.testing.assert_array_equal(score.rejected_count[mask], oracle.rejected_count)


def test_retest02_shared_portfolio_target_wfo_v1_standalone_reject_reset_and_suffix():
    """shared_portfolio_target_wfo_v1: 2 candidates x 2 folds, forced reject/reset, suffix invariance."""
    cache, template, closes = _shared_fixture(bars=10)
    folds = (
        NativeIRFold(10, 0, 0, 4, 4, 7),
        NativeIRFold(20, 0, 0, 7, 7, 10),
    )
    targets = np.zeros((2, 10, 2), dtype=np.float64)
    targets[0, 4:7] = [1.0, -0.5]
    targets[0, 7:10] = [0.5, 0.5]
    targets[1, 4:7] = [-0.75, 1.0]
    targets[1, 7:10] = [1000.0, 0.0]  # deliberately unfunded on fold 2 to test isolated reject!
    cids = np.asarray([101, 202], dtype=np.uint64)

    # Forced rejects before execution
    with pytest.raises(NotImplementedError, match="admission_policy"):
        NativeTargetWfoRuntimeV2(template, folds)
    with pytest.raises(ValueError, match="workers must be 1"):
        NativeTargetWfoRuntimeV2(template, folds, admission_policy="reduce_first_then_increase", workers=2)

    runtime = NativeTargetWfoRuntimeV2(template, folds, admission_policy="reduce_first_then_increase", workers=1)
    try:
        score = runtime.score_shared(targets, candidate_ids=cids)
        assert score.metadata["shared_account"] is True
        assert score.metadata["execution_authority"] == "rust_shared_portfolio_target_v1"
        assert score.metadata["market_copy_bytes"] == 0
        _assert_shared_wfo_matches_standalone(score, cache, template, folds, targets, cids, policy="reduce_first_then_increase")

        # Verify unfunded bar rejected on candidate 202 fold 20 without contaminating candidate 101 or fold 10
        row_202_f2 = (score.candidate_id == 202) & (score.fold_id == 20)
        assert int(score.rejected_count[row_202_f2][0]) >= 1
        row_101_f2 = (score.candidate_id == 101) & (score.fold_id == 20)
        assert int(score.rejected_count[row_101_f2][0]) == 0

        prepared = runtime.prepare_shared(targets, candidate_ids=cids)
        repeated = runtime.score_prepared_batch(prepared)
        assert score.terminal_fingerprint == repeated.terminal_fingerprint
        audit = runtime.audit_prepared_batch(prepared, selected_candidate_ids=np.asarray([101], dtype=np.uint64), expected_intent_fingerprint=score.intent_fingerprint)
        audit.assert_audit_parity(score)
        per_fold = runtime.score_per_fold(np.repeat(targets[np.newaxis, ...], 2, axis=0), candidate_ids=cids)
        assert score.terminal_fingerprint == per_fold.terminal_fingerprint

        # Cancel -> status 7, then clear_cancellation + reset -> exact recovery
        runtime.cancel()
        canceled = runtime.score_shared(targets, candidate_ids=cids)
        assert set(canceled.status.tolist()) == {7}
        runtime.clear_cancellation()
        runtime.reset()
        recovered = runtime.score_shared(targets, candidate_ids=cids)
        assert set(recovered.status.tolist()) == {0}
        assert recovered.terminal_fingerprint == score.terminal_fingerprint
    finally:
        runtime.close()

    # Future test-suffix mutation (bars 7..10 only) must preserve fold 10 scores & selection prefix!
    mut_closes = closes.copy()
    mut_closes[7:] *= 1.8
    cache_m, template_m, _ = _shared_fixture(bars=10, close_override=mut_closes)
    rt_m = NativeTargetWfoRuntimeV2(template_m, folds, admission_policy="reduce_first_then_increase", workers=1)
    try:
        score_m = rt_m.score_shared(targets, candidate_ids=cids)
        f1 = score.fold_id == 10
        f1_m = score_m.fold_id == 10
        np.testing.assert_allclose(score.final_equity[f1], score_m.final_equity[f1_m], rtol=0.0, atol=0.0)
        assert tuple(score.terminal_fingerprint[i] for i in np.flatnonzero(f1)) == tuple(score_m.terminal_fingerprint[i] for i in np.flatnonzero(f1_m))
        f1_winner = int(score.candidate_id[f1][int(np.argmax(score.final_equity[f1]))])
        f1_winner_m = int(score_m.candidate_id[f1_m][int(np.argmax(score_m.final_equity[f1_m]))])
        assert f1_winner == f1_winner_m
    finally:
        rt_m.close()

    _record_receipt({
        "registry_id": "shared_portfolio_target_wfo_v1",
        "execution_authority": score.metadata["execution_authority"],
        "shared_account": bool(score.metadata["shared_account"]),
        "market_copy_bytes": int(score.metadata["market_copy_bytes"]),
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "candidates": [101, 202],
        "folds": [10, 20],
        "cancel_status": sorted(set(canceled.status.tolist())),
        "recovered_status": sorted(set(recovered.status.tolist())),
    })


class _W1Strategy:
    def __init__(self, bars: int) -> None:
        self.base = np.where(np.arange(bars) % 6 < 3, 1.0, -1.0)

    def generate(self, *, params, fold_id: int):
        return self.base * float(params["side"])


class _W2Strategy(_W1Strategy):
    def generate_batch(self, *, params_matrix, fold_id: int):
        return np.vstack([self.base * float(p["side"]) for p in params_matrix])


class _DriftW2Strategy(_W2Strategy):
    def __init__(self, bars: int) -> None:
        super().__init__(bars)
        self.calls = 0

    def generate_batch(self, *, params_matrix, fold_id: int):
        self.calls += 1
        vals = super().generate_batch(params_matrix=params_matrix, fold_id=fold_id)
        return vals if self.calls <= 2 else -vals


def _make_signal_runtime(frame: pd.DataFrame, *, schedule: str = "certified_sequential_v1"):
    backend = NativeEventBackend(
        NativeEventConfig(
            account=AccountConfig(initial_capital=10_000.0, leverage=5.0, maintenance_ratio=0.005),
            execution=ExecutionConfig(slippage_bps=0.0),
            fee_rate=0.0005,
            use_funding=False,
            execution_contract="event_lifecycle_v2_next_bar_close",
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
    program = NativeStrategyIR(NativeStrategyKind.SIGNAL_TARGET, "BTC", parameters=NativeStrategyParameters(quantity=1.0))
    ir_runner = RustNativeIRRunner(full_runner, program)
    folds = (
        NativeIRFold(10, 0, 0, 6, 6, 12),
        NativeIRFold(20, 0, 0, 12, 12, 18),
    )
    runtime = NativeWfoRuntimeV2(ir_runner, folds, workers=1, optimizer_schedule=schedule)
    return ir_runner, folds, runtime


def test_retest02_native_wfo_prepared_signal_v2_w1_w2_reject_reset_and_suffix():
    """native_wfo_prepared_signal_v2: proves W1 & W2 explicitly, standalone parity, cancel/reset, suffix invariance."""
    frame = _signal_frame(18)
    ir_runner, folds, runtime = _make_signal_runtime(frame)
    _, _, other_runtime = _make_signal_runtime(frame, schedule="throughput_batch_v1")
    base = np.where(np.arange(18) % 6 < 3, 1.0, -1.0)
    signals = np.ascontiguousarray(np.vstack((base, -base)), dtype=np.float64)
    params = np.ascontiguousarray([[1.0, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0]], dtype=np.float64)
    cids = np.asarray([101, 202], dtype=np.uint64)
    try:
        # W1 & W2 explicit parity
        w1 = runtime.score_prepared(_W1Strategy(18), [{"side": 1.0}, {"side": -1.0}], adapter="w1")
        w2 = runtime.score_prepared(_W2Strategy(18), [{"side": 1.0}, {"side": -1.0}], adapter="w2")
        np.testing.assert_allclose(w1.final_equity, w2.final_equity, rtol=0.0, atol=1e-12)
        np.testing.assert_array_equal(w1.status, w2.status)
        assert w1.terminal_fingerprint == w2.terminal_fingerprint

        score = runtime.score_shared(signals, candidate_ids=cids, parameter_matrix=params)
        assert score.metadata["market_copy_bytes"] == 0
        assert score.metadata["candidate_execution_copy_bytes"] == 0
        assert score.metadata["worker_pool_creations"] == 1
        _assert_signal_wfo_matches_standalone(score, ir_runner, folds, signals, params, cids)

        # Tiny 2-trial optimize_prepared check (no large optimizer!)
        opt = runtime.optimize_prepared(_W2Strategy(18), param_ranges={"side": [-1.0, 1.0]}, n_trials=2, seed=7, top_k_audit=1)
        assert opt.audit_matrix is not None
        opt.audit_matrix.assert_audit_parity(opt.score_matrix)

        # Forced rejects: incompatible plan, invalid candidate IDs, generator drift, uncertified intent_kind
        batch = runtime.prepare_shared(signals, candidate_ids=cids, parameter_matrix=params)
        with pytest.raises(ValueError, match="different immutable runtime plan"):
            other_runtime.score_prepared_batch(batch)
        with pytest.raises(ValueError, match="non-negative integer"):
            runtime.score_shared(signals, candidate_ids=[-1, 2], parameter_matrix=params)
        with pytest.raises(AssertionError, match="different source intent"):
            runtime.optimize_prepared(_DriftW2Strategy(18), param_ranges={"side": [-1.0, 1.0]}, n_trials=2, seed=7, top_k_audit=1)

        import _quantbt_native
        fold_arr = np.asarray([[f.fold_id, f.warmup_start, f.train_start, f.train_end, f.test_start, f.test_end] for f in folds], dtype=np.uint32)
        with pytest.raises(ValueError, match="not certified"):
            _quantbt_native.NativeWfoRuntimeV2.from_template(ir_runner.full_runner._typed_template, ir_runner._core, fold_arr, intent_kind="target_units_v2")

        # Cancel & reset recovery
        runtime.cancel()
        canceled = runtime.score_shared(signals, candidate_ids=cids, parameter_matrix=params)
        assert set(canceled.status.tolist()) == {7}
        runtime.clear_cancellation()
        runtime.reset()
        recovered = runtime.score_shared(signals, candidate_ids=cids, parameter_matrix=params)
        assert set(recovered.status.tolist()) == {0}
        assert recovered.terminal_fingerprint == score.terminal_fingerprint
    finally:
        runtime.close()
        other_runtime.close()

    # Future test-suffix mutation (bars 12..18 only) -> fold 10 scores & selection prefix untouched!
    frame_m = _signal_frame(18, suffix_scale=1.6)
    ir_m, folds_m, rt_m = _make_signal_runtime(frame_m)
    try:
        score_m = rt_m.score_shared(signals, candidate_ids=cids, parameter_matrix=params)
        f1 = score.fold_id == 10
        f1_m = score_m.fold_id == 10
        np.testing.assert_allclose(score.final_equity[f1], score_m.final_equity[f1_m], rtol=0.0, atol=0.0)
        assert tuple(score.terminal_fingerprint[i] for i in np.flatnonzero(f1)) == tuple(score_m.terminal_fingerprint[i] for i in np.flatnonzero(f1_m))
    finally:
        rt_m.close()

    # Contrast: generic walk_forward(scoring_backend="endpoint") is NOT native_wfo_prepared_signal_v2!
    def _dummy_sig(data, params, train_index=None, test_index=None, fold=None):
        idx = test_index if test_index is not None else data.index
        return pd.Series(float(params["side"]), index=idx)

    daily_idx = pd.date_range("2021-01-01", periods=400, freq="1D", tz="UTC")
    daily_c = 100.0 + np.arange(400, dtype=np.float64) * 0.1
    daily_df = pd.DataFrame({"open": daily_c, "high": daily_c + 1.0, "low": daily_c - 1.0, "close": daily_c, "volume": np.full(400, 1000.0)}, index=daily_idx)
    ep = QuantBTEndpoint.walk_forward(
        _dummy_sig, split_mode="walk_forward_2022", split_frequency="quarterly",
        target_mode="signal_notional",
        initial_capital=10_000.0, leverage=2.0, alloc_per_trade=1_000.0, fee_rate=0.0, use_funding=False,
    )
    wf_res = ep.simulate(data=daily_df, params={"side": 1.0}, symbols=["BTC"])
    assert "native_wfo_prepared_signal_v2" not in str(wf_res.metadata.get("execution_authority", ""))

    _record_receipt({
        "registry_id": "native_wfo_prepared_signal_v2",
        "strategy_modes_proved": ["prepared_signal_w1", "prepared_signal_w2"],
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "market_copy_bytes": int(score.metadata["market_copy_bytes"]),
        "worker_pool_creations": int(score.metadata["worker_pool_creations"]),
        "cancel_status": sorted(set(canceled.status.tolist())),
        "recovered_status": sorted(set(recovered.status.tolist())),
        "endpoint_walk_forward_is_separate": True,
    })


def test_retest02_real_output_mutation_caught_by_same_comparator():
    """Mutate ONE field on a copy of REAL NativeWfoMetricMatrixV2 and assert the same comparator fails."""
    cache, template, _ = _shared_fixture(bars=10)
    folds = (NativeIRFold(10, 0, 0, 4, 4, 7), NativeIRFold(20, 0, 0, 7, 7, 10))
    targets = np.zeros((2, 10, 2), dtype=np.float64)
    targets[0, 4:7] = [1.0, -0.5]
    targets[1, 4:7] = [-0.5, 0.5]
    cids = np.asarray([101, 202], dtype=np.uint64)
    runtime = NativeTargetWfoRuntimeV2(template, folds, admission_policy="reduce_first_then_increase", workers=1)
    try:
        real = runtime.score_shared(targets, candidate_ids=cids)
    finally:
        runtime.close()

    _assert_shared_wfo_matches_standalone(real, cache, template, folds, targets, cids, policy="reduce_first_then_increase")

    bad_eq = replace(real, final_equity=real.final_equity + np.array([0.5, 0.0, 0.0, 0.0]))
    with pytest.raises(AssertionError, match="final_equity"):
        _assert_shared_wfo_matches_standalone(bad_eq, cache, template, folds, targets, cids, policy="reduce_first_then_increase")

    bad_fp = replace(real, terminal_fingerprint=("0" * 64, *real.terminal_fingerprint[1:]))
    with pytest.raises(AssertionError, match="terminal_fingerprint"):
        _assert_shared_wfo_matches_standalone(bad_fp, cache, template, folds, targets, cids, policy="reduce_first_then_increase")
