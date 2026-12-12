"""Phase 77.2 `%_equity` transition contract and prepared-WFO parity.

The reference remains the long-lived Numba ``_engine_pct_equity`` route.
These tests intentionally compare public endpoint behavior rather than just a
Rust kernel: both routes expose accepted contract units, with processed
requested weights retained separately as compatibility metadata.
"""

from __future__ import annotations

import importlib.util

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.schema import ExecutionConfig
from quantbt.backends.native_prepared_evaluation import (
    NativeEvaluationMetricContractV1,
    NativePreparedEvaluationRuntimeV1,
    NativePreparedWorkloadV1,
)
from quantbt.preparation.native_execution import CachePolicy, NativeExecutionPreparationCache


pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("_quantbt_native") is None,
    reason="quantbt-native extension is not installed in this environment",
)


def _market(*, periods: int = 400) -> pd.DataFrame:
    index = pd.date_range("2020-01-01", periods=periods, freq="1D", tz="UTC")
    phase = np.arange(periods, dtype=np.float64)
    close = 100.0 + np.cumsum(0.13 + np.sin(phase / 8.0))
    return pd.DataFrame(
        {
            "open": close - 0.15,
            "high": close + 2.25,
            "low": close - 2.25,
            "close": close,
            "volume": 1_000.0 + phase,
        },
        index=index,
    )


def _signal(index: pd.DatetimeIndex) -> pd.Series:
    phase = np.arange(len(index), dtype=np.int64)
    values = np.select(
        [phase % 17 < 4, phase % 17 < 8, phase % 17 < 12],
        [1.0, -1.0, 0.5],
        default=0.0,
    )
    return pd.Series(values, index=index, dtype=float)


def _pct_kwargs(*, funding_rate=0.0, alloc_per_trade=0.5, leverage=3.0) -> dict[str, object]:
    return {
        "initial_capital": 20_000.0,
        "leverage": leverage,
        "maintenance_ratio": 0.005,
        "contract_size": 1.0,
        "use_funding": True,
        "funding_rate": funding_rate,
        # Legacy round-trip compatibility field: canonical one-way is .0002.
        "fee": 0.0004,
        "slippage": 0.0001,
        "alloc_per_trade": alloc_per_trade,
        "use_pyramiding": True,
        "qty_step": 0.001,
    }


def _assert_account_paths(reference, native) -> None:
    np.testing.assert_allclose(reference.equity.to_numpy(), native.equity.to_numpy(), rtol=0.0, atol=1e-10)
    np.testing.assert_allclose(reference.returns.to_numpy(), native.returns.to_numpy(), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(reference.positions.to_numpy(), native.positions.to_numpy(), rtol=0.0, atol=0.0)
    assert reference.liquidated is native.liquidated
    assert reference.liquidation_bar == native.liquidation_bar


def _assert_endpoint_parity(reference, native) -> None:
    _assert_account_paths(reference, native)
    reference_report = reference.full_report()
    native_report = native.full_report()
    assumptions_key = "ohlcv_execution_assumptions_v1"
    assert assumptions_key not in reference_report
    assumptions = native_report.pop(assumptions_key)
    assert reference_report == native_report
    assert assumptions == {
        "schema": "quantbt.ohlcv.execution-assumptions.v1",
        "contract_id": "close_target_v2",
        "sequence_basis": "CLOSE_TARGET_SIMULTANEOUS_ADVERSE_EXTREMES_RISK",
        "path": None,
        "observed_intrabar_order": False,
        "joint_sequence_certified": False,
        "pnl_bounds_established": False,
        "certification_scope": "DECLARED_MODEL_ONLY",
        "supports_limit_entry": False,
        "individual_fill_ambiguity_is_joint_sequence_proof": False,
        "summary": (
            "Close targets execute at close with shared-capital netting; TP/SL/limit orders are unsupported. "
            "Risk uses simultaneous adverse symbol extrema, not observed joint intrabar chronology. "
            "Use explicit event orders for conditional execution. Targets use sequential symbol-order "
            "admission; partial rebalance acceptance is possible."
        ),
        "target_admission": "sequential_symbol_order",
    }


def test_pct_equity_rust_transition_matches_legacy_with_funding_and_lots() -> None:
    data = _market(periods=96)
    signal = _signal(data.index)
    funding = pd.Series(
        np.where((np.arange(len(data)) % 8) == 0, 0.00015, -0.00005), index=data.index
    )
    kwargs = _pct_kwargs(funding_rate=funding)

    reference = QuantBTEndpoint.pct_equity(**kwargs).backtest(data=data, signal=signal, symbols=["BTC"])
    native = QuantBTEndpoint.pct_equity(**kwargs, target_runtime="rust").backtest(
        data=data,
        signal=signal,
        symbols=["BTC"],
    )

    _assert_endpoint_parity(reference, native)
    transition = native.metadata["pct_equity_transition"]
    assert transition["contract"] == "pct_equity_transition_v1"
    assert transition["drift_rebalance"] is False
    assert transition["public_position_surface"] == "accepted_contract_units"
    assert native.metadata["positions_semantics"] == "accepted_contract_units"
    assert transition["requested_position_surface"] == "metadata.legacy_requested_positions_report"
    accepted = transition["accepted_positions"]
    pd.testing.assert_frame_equal(accepted, native.positions)
    pd.testing.assert_frame_equal(native.metadata["legacy_requested_positions_report"],
                                  reference.metadata["legacy_requested_positions_report"])
    assert list(native.positions.columns) == ["Position_DEFAULT"]
    assert transition["requested_symbol_ignored_for_legacy_compatibility"] == "BTC"
    assert native.metadata["canonical_one_way_fee_rate"] == pytest.approx(0.0002)


def test_pct_equity_rust_transition_preserves_non_pyramiding_sign_processing() -> None:
    data = _market(periods=48)
    signal = pd.Series(
        np.resize(np.asarray([2.5, 2.5, 0.25, -3.0, -3.0, 0.0], dtype=float), len(data)),
        index=data.index,
    )
    kwargs = _pct_kwargs()
    kwargs["use_pyramiding"] = False
    reference = QuantBTEndpoint.pct_equity(**kwargs).backtest(data=data, signal=signal)
    native = QuantBTEndpoint.pct_equity(**kwargs, target_runtime="rust").backtest(data=data, signal=signal)

    _assert_endpoint_parity(reference, native)
    expected = np.sign(signal.to_numpy(dtype=np.float64))
    np.testing.assert_array_equal(
        native.metadata["legacy_requested_positions_report"].iloc[:, 0].to_numpy(dtype=np.float64), expected
    )
    pd.testing.assert_frame_equal(native.positions, native.metadata["pct_equity_transition"]["accepted_positions"])


def test_pct_equity_rust_transition_matches_legacy_liquidation_path() -> None:
    index = pd.date_range("2024-04-01", periods=6, freq="1h", tz="UTC")
    data = pd.DataFrame(
        {
            "open": [100.0] * 6,
            "high": [100.0, 101.0, 101.0, 101.0, 101.0, 101.0],
            "low": [100.0, 99.0, 1.0, 1.0, 1.0, 1.0],
            "close": [100.0] * 6,
            "volume": [1_000.0] * 6,
        },
        index=index,
    )
    signal = pd.Series([1.0, 2.0, 2.0, 2.0, 0.0, 0.0], index=index)
    kwargs = _pct_kwargs(alloc_per_trade=1.0)
    reference = QuantBTEndpoint.pct_equity(**kwargs).backtest(data=data, signal=signal)
    native = QuantBTEndpoint.pct_equity(**kwargs, target_runtime="rust").backtest(data=data, signal=signal)

    _assert_endpoint_parity(reference, native)
    assert reference.liquidated is native.liquidated is True
    assert reference.liquidation_bar == native.liquidation_bar == 2


def test_pct_equity_rejection_does_not_retry_without_a_new_signal_transition() -> None:
    data = _market(periods=16)
    signal = pd.Series([0.0, 1.0, 1.0, 1.0, 1.0, 0.0] + [0.0] * 10, index=data.index)
    kwargs = _pct_kwargs(alloc_per_trade=500.0, leverage=1.0)

    native = QuantBTEndpoint.pct_equity(**kwargs, target_runtime="rust").backtest(data=data, signal=signal)
    accepted = native.metadata["pct_equity_transition"]["accepted_positions"].iloc[:, 0]

    # Requested weights remain visible separately from flat accepted units.
    # Bars 2-4 must not create repeated rejected admissions.
    assert native.metadata["legacy_requested_positions_report"].iloc[1:5, 0].eq(1.0).all()
    assert native.positions.iloc[:, 0].eq(0.0).all()
    assert accepted.iloc[1:5].eq(0.0).all()
    assert native.full_report()["num_trades"] == 1
    diagnostics = native.diagnostics
    assert int(diagnostics["rejected_orders"].sum()) == 1
    assert int(diagnostics["rejected_orders"].iloc[2:5].sum()) == 0


@pytest.mark.parametrize(
    ("weights", "allocation", "leverage", "lows", "expected_units", "expected_equity",
     "expected_count", "liquidation_bar", "rejected_count"),
    [
        pytest.param(
            [1., 0., 1., 0.], 0.5, 1., [100.] * 4,
            [0., 0., 100., 0.], [20_000.] * 4, 3, -1, 0,
            id="first_bar_ignored",
        ),
        pytest.param(
            [0., 1., 1., 1., 0.], 500., 1., [100.] * 5,
            [0.] * 5, [20_000.] * 5, 1, -1, 1,
            id="rejected_entry_not_activity",
        ),
        pytest.param(
            [0., 2., 2., 2., 2., 2.], 1., 3., [100., 100., 1., 1., 1., 1.],
            [0., 400., 0., 0., 0., 0.], [20_000., 20_000., 0., 0., 0., 0.], 3, 2, 0,
            id="liquidation_is_accepted_position_change",
        ),
    ],
)
def test_pct_equity_accepted_positions_and_prepared_activity_oracle(
    weights, allocation, leverage, lows, expected_units, expected_equity,
    expected_count, liquidation_bar, rejected_count,
) -> None:
    # At price100, allocation50% gives100 contracts; leverage changes margin,
    # not requested notional. A200% target at leverage3 gives400 contracts.
    index = pd.date_range("2024-04-01", periods=len(weights), freq="1D", tz="UTC")
    data = pd.DataFrame(
        {"open": 100., "high": 100., "low": lows, "close": 100., "volume": 1_000.},
        index=index,
    )
    signal = pd.Series(weights, index=index, dtype=float)
    kwargs = _pct_kwargs(alloc_per_trade=allocation, leverage=leverage)
    kwargs.update(fee=0., slippage=0., use_funding=False)
    reference = QuantBTEndpoint.pct_equity(**kwargs).backtest(data=data, signal=signal)
    native = QuantBTEndpoint.pct_equity(**kwargs, target_runtime="rust").backtest(data=data, signal=signal)
    _assert_endpoint_parity(reference, native)
    for result in (reference, native):
        np.testing.assert_array_equal(result.positions.iloc[:, 0], expected_units)
        np.testing.assert_array_equal(result.equity, expected_equity)
        np.testing.assert_array_equal(result.metadata["legacy_requested_positions_report"].iloc[:, 0], weights)
        assert result.full_report()["num_trades"] == expected_count
        assert result.liquidation_bar == liquidation_bar
        assert result.liquidated is (liquidation_bar >= 0)
    assert int(native.diagnostics["rejected_orders"].sum()) == rejected_count
    np.testing.assert_array_equal(native.fees, 0.)
    np.testing.assert_array_equal(native.funding, 0.)

    # Exercise the same score-only count consumed by prepared WFO. Explicit
    # expected paths/counts above are the oracle, not another Rust row.
    cache = NativeExecutionPreparationCache(CachePolicy(max_bytes=2_000_000, max_entries=8))
    close = np.full((len(index), 1), 100., dtype=np.float64)
    market = cache.prepare_market(
        timestamps_ns=np.ascontiguousarray(index.as_unit("ns").asi8),
        opens=close, highs=close, lows=np.ascontiguousarray(data.low.to_numpy().reshape(-1, 1)),
        closes=close, volumes=np.full_like(close, 1_000.), funding=np.zeros_like(close),
        funding_mask=np.zeros(len(index), dtype=np.bool_), symbols=["DEFAULT"],
    )
    template = cache.prepare_template(
        market, contract_sizes=np.ones(1), leverages=np.full(1, leverage), fee_rates=np.zeros(1),
        initial_capital=20_000., maintenance_ratio=0.005, slippage_rate=0., use_funding=False,
    )
    request = cache.direct_target_request(
        template, targets=np.ascontiguousarray(signal.to_numpy().reshape(-1, 1)),
        target_kind="pct_equity_transition", qty_step=np.full(1, 0.001),
        equity_fraction=np.array([allocation / 100. if allocation > 1. else allocation]),
        output_profile=0, metric_zero_base_policy="legacy_zero_base_v1",
    )
    runtime = NativePreparedEvaluationRuntimeV1(cache, workers=1)
    try:
        binding = runtime.bind_request(
            request, workload=NativePreparedWorkloadV1.PCT_EQUITY_TRANSITION,
            candidate_id=1, fold_id=0, scenario_id=0,
            metric_contract=NativeEvaluationMetricContractV1(zero_base_return_policy="legacy_zero_base_v1"),
        )
        cold = runtime.evaluate((binding,))
        columns = runtime.evaluate_score_columns((binding,))
        assert cold.errors == columns.errors == ()
        assert len(cold.rows) == 1
        row = cold.rows[0]
        assert row.status == "success"
        assert int(columns.status[0]) == 0
        assert row.report_trade_count == int(columns.report_trade_count[0]) == expected_count
        assert row.final_equity == expected_equity[-1]
        assert row.total_return == float(columns.total_return[0]) == expected_equity[-1] / 20_000. - 1.
    finally:
        runtime.close()


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"fee_rate": 0.0005}, "fee_rate to equal legacy fee / 2"),
        ({"execution": ExecutionConfig(slippage_bps=3.0)}, "slippage_bps to equal legacy slippage"),
    ],
)
def test_pct_equity_rust_refuses_conflicting_legacy_and_v2_cost_inputs(kwargs, message) -> None:
    data = _market(periods=16)
    with pytest.raises(ValueError, match=message):
        QuantBTEndpoint.pct_equity(**_pct_kwargs(), target_runtime="rust", **kwargs).backtest(
            data=data,
            signal=_signal(data.index),
        )


def _wfo_strategy(data, params, train_index, test_index, fold):
    del data, train_index, fold
    direction = float(params["direction"])
    phase = np.arange(len(test_index), dtype=np.int64)
    return pd.Series(np.where((phase // 11) % 2 == 0, direction, -direction), index=test_index)


def _wfo_result(*, native_policy: str, target_runtime: str, mode: str, symbol=None, contract_size=1.0):
    data = _market()
    config: dict[str, object] = {
        "scoring_backend": "endpoint",
        "top_is_fraction": 1.0,
        "flat_eps": 1.0,
        "flat_min_samples": 1,
        "scoring_trading_days": 365,
        "native_prepared_wfo": native_policy,
    }
    if mode == "mode_1_decay":
        config["candidate_selection_metric"] = "robust_decay"
    elif mode == "mode_3_flat_minima":
        config["candidate_selection_metric"] = "is_plateau_robust"
    elif mode == "mode_4_is_only_robust":
        config.update({"candidate_selection_metric": "is_only_robust", "is_subperiods": 2})
    elif mode == "mode_5_full_robust":
        config.update({"candidate_selection_metric": "full_robust", "is_subperiods": 1})
    else:  # pragma: no cover - test helper misuse
        raise AssertionError(mode)
    endpoint = QuantBTEndpoint.walk_forward(
        strategy_class=_wfo_strategy,
        split_mode="2020-07-01",
        split_frequency="quarterly",
        window_mode="rolling",
        train_window="90D",
        target_mode="pct_equity",
        optimization_mode=mode,
        optimization_config=config,
        optuna_trials=2,
        random_seed=71,
        target_runtime=target_runtime,
        **{**_pct_kwargs(), "contract_size": contract_size},
    )
    return endpoint.backtest(data=data, symbols=[symbol] if symbol else None,
                             param_ranges={"direction": [-1.0, 1.0]})


@pytest.mark.parametrize(
    "mode",
    [
        "mode_1_decay",
        "mode_3_flat_minima",
        "mode_4_is_only_robust",
        "mode_5_full_robust",
    ],
)
def test_prepared_pct_equity_wfo_matches_legacy_selection_and_stitched_account(mode: str) -> None:
    reference = _wfo_result(native_policy="off", target_runtime="numba", mode=mode)
    native = _wfo_result(native_policy="require", target_runtime="rust", mode=mode)

    _assert_endpoint_parity(reference, native)
    ref_wf = reference.metadata["walk_forward"]
    native_wf = native.metadata["walk_forward"]
    assert ref_wf["best_trial"]["params"] == native_wf["best_trial"]["params"]
    np.testing.assert_allclose(
        ref_wf["trial_table"]["objective"].to_numpy(dtype=float),
        native_wf["trial_table"]["objective"].to_numpy(dtype=float),
        rtol=0.0,
        atol=1e-10,
        equal_nan=True,
    )
    prepared = native_wf["native_prepared_wfo"]
    assert prepared["resolved_policy"] == "native_prepared"
    assert prepared["fallback_rows"] == 0
    assert native.metadata["walk_forward_native_final_execution"]["resolved"] == "rust_pct_equity_transition_v1"


def test_prepared_pct_equity_wfo_uses_the_declared_instrument_multiplier() -> None:
    options = dict(native_policy="require", target_runtime="rust", mode="mode_1_decay")
    scalar = _wfo_result(contract_size=10.0, **options)
    named = _wfo_result(symbol="E", contract_size={"E": 10.0}, **options)
    _assert_account_paths(scalar, named)
    expected = scalar.metadata["walk_forward"]
    actual = named.metadata["walk_forward"]
    assert actual["native_prepared_wfo"]["resolved_policy"] == "native_prepared"
    assert named.metadata["walk_forward_native_final_execution"]["resolved"] == "rust_pct_equity_transition_v1"
    np.testing.assert_allclose(actual["trial_table"]["objective"], expected["trial_table"]["objective"])
    assert actual["best_trial"]["params"] == expected["best_trial"]["params"]


def test_pct_equity_auto_preserves_legacy_wfo_route() -> None:
    result = _wfo_result(native_policy="auto", target_runtime="rust", mode="mode_1_decay")
    prepared = result.metadata["walk_forward"]["native_prepared_wfo"]
    assert prepared["resolved_policy"] == "fallback"
    assert "opt-in" in str(prepared["reason"])
    assert "walk_forward_native_final_execution" not in result.metadata


def _prepared_scalar_fixture():
    """One small typed request pair for cold/score boundary parity."""

    bars = 12
    index = pd.date_range("2024-01-01", periods=bars, freq="1h", tz="UTC")
    close = np.ascontiguousarray(
        (100.0 + np.arange(bars, dtype=np.float64)).reshape(-1, 1), dtype=np.float64
    )
    cache = NativeExecutionPreparationCache(CachePolicy(max_bytes=2_000_000, max_entries=8))
    market = cache.prepare_market(
        timestamps_ns=np.ascontiguousarray(index.asi8, dtype=np.int64),
        opens=close,
        highs=np.ascontiguousarray(close + 1.0),
        lows=np.ascontiguousarray(close - 1.0),
        closes=close,
        volumes=np.ones_like(close),
        funding=np.zeros_like(close),
        funding_mask=np.zeros(bars, dtype=np.bool_),
        symbols=["BTC"],
    )
    template = cache.prepare_template(
        market,
        contract_sizes=np.ones(1, dtype=np.float64),
        leverages=np.full(1, 3.0, dtype=np.float64),
        fee_rates=np.full(1, 0.0002, dtype=np.float64),
        initial_capital=20_000.0,
        maintenance_ratio=0.005,
        slippage_rate=0.0001,
        use_funding=False,
    )
    first = np.zeros((bars, 1), dtype=np.float64)
    first[1:6] = 1.0
    second = np.zeros((bars, 1), dtype=np.float64)
    second[2:9] = -0.5
    return cache, (
        cache.direct_target_request(template, targets=first, target_kind="units", output_profile=0),
        cache.direct_target_request(template, targets=second, target_kind="units", output_profile=0),
    )


def test_prepared_score_columns_match_cold_rows_without_python_row_materialization() -> None:
    cache, requests = _prepared_scalar_fixture()
    runtime = NativePreparedEvaluationRuntimeV1(cache, workers=2)
    try:
        bindings = tuple(
            runtime.bind_request(
                request,
                workload=NativePreparedWorkloadV1.TARGET_UNITS,
                candidate_id=11 + scenario_id,
                fold_id=scenario_id,
                scenario_id=scenario_id,
            )
            for scenario_id, request in enumerate(requests)
        )
        cold = runtime.evaluate(bindings)
        score = runtime.evaluate_score_columns(bindings)
        by_scenario = score.index_by_scenario()
        assert score.metadata["adapter"] == "scalar_columns_v1"
        assert score.metadata["python_row_objects"] == 0
        assert score.metadata["python_dict_materialized"] is False
        assert score.errors == cold.errors == ()
        for row in cold.rows:
            index = by_scenario[row.scenario_id]
            assert int(score.candidate_id[index]) == row.candidate_id
            assert int(score.fold_id[index]) == row.fold_id
            assert int(score.status[index]) == 0
            assert float(score.total_return[index]) == pytest.approx(row.total_return, abs=1e-12)
            assert float(score.sharpe[index]) == pytest.approx(row.sharpe, abs=1e-12)
            assert float(score.max_drawdown[index]) == pytest.approx(row.max_drawdown, abs=1e-12)
            assert float(score.profit_factor[index]) == pytest.approx(row.profit_factor, abs=1e-12)
            assert int(score.report_trade_count[index]) == row.report_trade_count
    finally:
        runtime.close()


def test_prepared_pct_equity_wfo_worker_count_has_no_effect_on_scores_or_account() -> None:
    def run(workers: int):
        data = _market()
        endpoint = QuantBTEndpoint.walk_forward(
            strategy_class=_wfo_strategy,
            split_mode="2020-07-01",
            split_frequency="quarterly",
            window_mode="rolling",
            train_window="90D",
            target_mode="pct_equity",
            optimization_mode="mode_1_decay",
            optimization_config={
                "candidate_selection_metric": "robust_decay",
                "top_is_fraction": 1.0,
                "scoring_trading_days": 365,
                "native_prepared_wfo": "require",
                "native_prepared_wfo_workers": workers,
            },
            optuna_trials=2,
            random_seed=71,
            target_runtime="rust",
            **_pct_kwargs(),
        )
        return endpoint.backtest(data=data, param_ranges={"direction": [-1.0, 1.0]})

    serial = run(1)
    parallel = run(2)
    _assert_account_paths(serial, parallel)
    assert serial.full_report() == parallel.full_report()
    serial_wf = serial.metadata["walk_forward"]
    parallel_wf = parallel.metadata["walk_forward"]
    assert serial_wf["best_trial"]["params"] == parallel_wf["best_trial"]["params"]
    np.testing.assert_allclose(
        serial_wf["trial_table"]["objective"].to_numpy(dtype=float),
        parallel_wf["trial_table"]["objective"].to_numpy(dtype=float),
        rtol=0.0,
        atol=1e-12,
    )
    assert serial_wf["native_prepared_wfo"]["score_adapter"] == "scalar_columns_v1"
    assert parallel_wf["native_prepared_wfo"]["score_python_row_objects"] == 0
