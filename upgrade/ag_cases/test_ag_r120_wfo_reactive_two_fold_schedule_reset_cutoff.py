"""AG120 independent audit: WFO 2-fold x 2-candidate schedule change, cancel/reset
after error, RNG preservation, fold-start flat position, and post-cutoff suffix mutation.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Seed: 20261120.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (2 folds x 2 candidates across two distinct fold schedules):
  Moving the fold split boundary changes fold-2 results while fold-1 prefix remains identical
  for unchanged bars; Python & NumPy RNG states untouched.
- H2 (Cancel status=7 -> clear_cancellation -> reset -> bit-exact rerun):
  Zero leaked mutable state between cancelled and fresh runs.
- H3 (Post-cutoff data mutation strictly after fold 1 leaves fold 1 bit-identical while fold 2 shifts;
  real-output mutation check via exact same comparator).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import random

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
    RustNativeIRRunner,
)
from quantbt.backends.native_wfo import NativeWfoRuntimeV2

SEED = 20261120


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _mk_frame(periods=20, *, mutate_after=None):
    idx = pd.date_range("2026-01-01", periods=periods, freq="1h", tz="UTC")
    base = 100.0 + np.arange(periods, dtype=np.float64) * 0.5
    df = pd.DataFrame({"open": base, "high": base + 1.0, "low": base - 1.0, "close": base, "volume": np.full(periods, 1000.0)}, index=idx)
    if mutate_after is not None:
        df.iloc[mutate_after:, :4] *= 1.75
    return df


def _run_wfo(df, folds, *, check_fold2_standalone: bool = False):
    be = NativeEventBackend(NativeEventConfig(
        account=AccountConfig(initial_capital=10_000.0, leverage=5.0, maintenance_ratio=0.005),
        execution=ExecutionConfig(slippage_bps=0.0),
        fee_rate=0.0005, use_funding=False,
        execution_contract="event_lifecycle_v2_next_bar_close",
    ))
    fr = be.prepare_rust_batched_runner(
        df.index, closes={"BTC": df["close"]}, highs={"BTC": df["high"]},
        lows={"BTC": df["low"]}, opens={"BTC": df["open"]}, symbols=["BTC"], contract_size=1.0,
    )
    ir = RustNativeIRRunner(fr, NativeStrategyIR(NativeStrategyKind.SIGNAL_TARGET, "BTC", parameters=NativeStrategyParameters(quantity=1.0)))
    base = np.where(np.arange(len(df)) % 6 < 3, 1.0, -1.0)
    sig = np.ascontiguousarray(np.vstack((base, -base)), dtype=np.float64)
    params = np.ascontiguousarray([[1.0, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0]], dtype=np.float64)
    cids = np.array([101, 202], dtype=np.uint64)
    rt = NativeWfoRuntimeV2(ir, folds, workers=1)
    try:
        s1 = rt.score_shared(sig, candidate_ids=cids, parameter_matrix=params)
        rt.cancel()
        sc = rt.score_shared(sig, candidate_ids=cids, parameter_matrix=params)
        assert set(sc.status.tolist()) == {7}
        rt.clear_cancellation()
        rt.reset()
        s2 = rt.score_shared(sig, candidate_ids=cids, parameter_matrix=params)
    finally:
        rt.close()

    s_fold2_only = None
    if check_fold2_standalone:
        rt2 = NativeWfoRuntimeV2(ir, (folds[1],), workers=1)
        try:
            s_fold2_only = rt2.score_shared(sig, candidate_ids=cids, parameter_matrix=params)
        finally:
            rt2.close()
    return s1, s2, s_fold2_only


def test_ag120_h1_h2_h3_two_fold_schedule_reset_rng_and_cutoff():
    """H1/H2/H3: Two schedules, cancel/reset bit-exactness, fold-start flat, RNG invariance, post-cutoff mutation."""
    df = _mk_frame(20)
    df_mut = _mk_frame(20, mutate_after=12)
    f_a = (NativeIRFold(1, 0, 0, 5, 5, 11), NativeIRFold(2, 0, 0, 11, 11, 20))
    f_b = (NativeIRFold(1, 0, 0, 5, 5, 11), NativeIRFold(2, 0, 0, 13, 13, 20))

    py_rng, np_rng = random.getstate(), np.random.get_state()
    s1_a, s2_a, s_f2_only = _run_wfo(df, f_a, check_fold2_standalone=True)
    s1_b, _, _ = _run_wfo(df, f_b)
    s1_m, _, _ = _run_wfo(df_mut, f_a)
    assert random.getstate() == py_rng
    np.testing.assert_array_equal(np.random.get_state()[1], np_rng[1])

    # Explicitly confirm status == success (0) and positive fill_count for every candidate/fold before cutoff checks
    for label, score in (("s1_a", s1_a), ("s2_a", s2_a), ("s1_b", s1_b), ("s1_m", s1_m), ("s_f2_only", s_f2_only)):
        assert set(score.status.tolist()) == {0}, f"{label} non-zero status: {score.status.tolist()}"
        assert all(int(x) > 0 for x in score.fill_count.tolist()), f"{label} had zero fills: {score.fill_count.tolist()}"

    # H2: cancel -> clear_cancellation -> reset yields bit-exact identical fingerprints!
    assert s1_a.terminal_fingerprint == s2_a.terminal_fingerprint
    np.testing.assert_allclose(s1_a.final_equity, s2_a.final_equity, rtol=0.0, atol=0.0)

    # Fold-start flat position isolation: fold 2 in 2-fold run matches standalone 1-fold run bit-for-bit
    m1 = s1_a.fold_id == 1
    m2 = s1_a.fold_id == 2
    np.testing.assert_allclose(s1_a.final_equity[m2], s_f2_only.final_equity, rtol=0.0, atol=0.0)
    np.testing.assert_array_equal(s1_a.fill_count[m2], s_f2_only.fill_count)

    # H1: changing fold-2 boundary leaves fold-1 identical while changing fold-2!
    np.testing.assert_allclose(s1_a.final_equity[m1], s1_b.final_equity[m1], rtol=0.0, atol=0.0)
    assert not np.allclose(s1_a.final_equity[m2], s1_b.final_equity[m2])

    # H3: post-cutoff mutation after bar 12 leaves fold-1 (bars [5:11]) bit-identical while fold-2 changes!
    np.testing.assert_allclose(s1_a.final_equity[m1], s1_m.final_equity[m1], rtol=0.0, atol=0.0)
    assert not np.allclose(s1_a.final_equity[m2], s1_m.final_equity[m2])

    # Real-output mutation check
    bad = s1_m.final_equity.copy()
    bad[m1] += 1.0
    with pytest.raises(AssertionError):
        np.testing.assert_allclose(s1_a.final_equity[m1], bad[m1], rtol=0.0, atol=0.0)

    _record({
        "round": "AG120",
        "case": "wfo_2x2_schedule_reset_rng_cutoff",
        "n_scores": len(s1_a.final_equity),
        "fill_count_a": [int(x) for x in s1_a.fill_count.tolist()],
        "fill_count_b": [int(x) for x in s1_b.fill_count.tolist()],
        "fill_count_m": [int(x) for x in s1_m.fill_count.tolist()],
        "final_equity_a": [float(x) for x in s1_a.final_equity.tolist()],
        "final_equity_b": [float(x) for x in s1_b.final_equity.tolist()],
        "final_equity_m": [float(x) for x in s1_m.final_equity.tolist()],
    })
