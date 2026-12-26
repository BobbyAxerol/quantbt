"""Contract boundaries from AG-P0-F1 and AG-P0-F3."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import AccountConfig, ArbitrageLeg, ExecutionConfig
from quantbt.backends.native_vectorized import (
    NativeVectorizedBackend,
    NativeVectorizedConfig,
)
from .test_p0_linear_package import BACKENDS, IDX, LEGS, PRICES, package, run


@pytest.mark.parametrize("runtime", ["rust", "auto", "numba"])
def test_explicit_runtime_cannot_drop_atomic_admission(runtime):
    cfg = NativeVectorizedConfig(
        account=AccountConfig(
            initial_capital=301.0, leverage=1.0, maintenance_ratio=0.05
        ),
        execution=ExecutionConfig(slippage_bps=0.0),
        fee_rate=0.0,
        use_funding=False,
        target_runtime=runtime,
    )
    backend = NativeVectorizedBackend(cfg)
    args = dict(
        datetime_index=IDX,
        spec=package((ArbitrageLeg("A", 1), ArbitrageLeg("B", -2))),
        closes={s: pd.Series(100.0, index=IDX) for s in "AB"},
        signal=pd.Series([0.0, 1.0, 2.0, 2.0, 0.0], index=IDX),
        hedge_ratios={"B": pd.Series([-2.0, -2.0, -0.5, -0.5, -0.5], index=IDX)},
    )
    if runtime == "rust":
        with pytest.raises(NotImplementedError, match="linear_package_v1.*atomic"):
            backend.run_package_arbitrage(**args)
        return
    result = backend.run_package_arbitrage(**args)
    assert result.positions.Position_A.tolist() == [0, 1, 2, 2, 0]
    assert result.positions.Position_B.tolist() == [0, -2, -1, -1, 0]
    assert result.equity.tolist() == [301.0] * 5


@pytest.mark.parametrize("backend", BACKENDS)
def test_off_tick_exit_rejects_package_and_new_decision_can_close(backend):
    spec = package((replace(LEGS[0], tick_size=0.5), LEGS[1]))
    r = run(
        spec,
        backend,
        signal=[0, 1, 0, 1, 0],
        prices={"A": [100, 100, 100.25, 100, 100], "B": PRICES["B"]},
    )
    assert r.positions.Position_A.tolist() == [0, 1, 1, 1, 0]
    assert r.positions.Position_B.tolist() == [0, -2, -2, -2, 0]
    rep = r.metadata["package_rejection_report"]
    assert rep["reason"].tolist() == ["atomic_leg_constraint"]
    assert rep["timestamp"].tolist() == [IDX[2]]
    assert r.equity.iloc[-1] == pytest.approx(999.4)


def test_close_package_does_not_retire_the_unrelated_ohlc_route():
    import warnings

    from quantbt.backends.native_event import NativeEventConfig
    from quantbt.core.ohlcv_sequence_notice import RetiredSequenceWarning

    with warnings.catch_warnings():
        warnings.simplefilter("error", RetiredSequenceWarning)
        result = run(package(), "native_event")
        assert result.positions.Position_A.tolist() == [0, 1, 1, 0, 0]
    with pytest.warns(RetiredSequenceWarning, match="Unordered OHLCV"):
        NativeEventConfig(account=AccountConfig(initial_capital=1000, leverage=1, maintenance_ratio=0.05))


def _direct_book():
    return dict(
        datetime_index=IDX, spec=package(),
        closes={s: pd.Series(float(v), index=IDX) for s, v in PRICES.items()},
        signal=pd.Series([0, 1, 1, 0, 0], index=IDX),
    )


def _direct_engine(backend, **overrides):
    from quantbt import NativeEventBackend, NativeEventConfig

    config = dict(
        account=AccountConfig(initial_capital=1000., leverage=1., maintenance_ratio=0.05),
        execution=ExecutionConfig(slippage_bps=0.), fee_rate=0.001, use_funding=True,
    )
    config.update(overrides)
    if backend == "native_event":
        return NativeEventBackend(NativeEventConfig(**config))
    return NativeVectorizedBackend(NativeVectorizedConfig(**config))


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("field,value", [
    ("contract_size", {"A": True}), ("contract_size", "2"),
    ("leverage", {"A": True}), ("leverage", "1"),
    ("fee_rate", {"A": True}), ("fee_rate", "0.001"),
    ("funding_rate", True), ("funding_rate", {"A": pd.Series(True, index=IDX)}),
    ("use_funding", "False"),
])
def test_package_direct_controls_before_coercion(backend, field, value):
    args = _direct_book()
    config = {}
    if field in ("fee_rate", "use_funding"):
        config[field] = value
    else:
        args[field] = value
    with pytest.raises(ValueError, match=field):
        _direct_engine(backend, **config).run_package_arbitrage(**args)


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("prepared", [False, True])
def test_package_direct_numeric_controls_and_cache(backend, prepared):
    args = _direct_book()
    engine = _direct_engine(backend, fee_rate={s: 0.001 for s in PRICES})
    if prepared:
        if backend == "native_event":
            args["market_arrays"] = engine.prepare_market_arrays(
                IDX, args["closes"], funding_rate={s: 0.01 if s == "A" else 0. for s in PRICES},
            )
        else:
            args["hedge_ratios"] = {"A": pd.Series(1., index=IDX)}
    result = engine.run_package_arbitrage(
        **args, contract_size={"A": 2}, leverage={"A": 1.}, funding_rate={"A": 0.01},
    )
    assert result.equity.tolist() == pytest.approx([1000., 999.6, 997.6, 997.2, 997.2])


@pytest.mark.parametrize("bad", [True, "1", False])
def test_public_package_planner_validates_raw_multiplier(bad):
    from quantbt import build_arbitrage_order_plan

    with pytest.raises(ValueError, match="contract_size"):
        build_arbitrage_order_plan(**_direct_book(), contract_sizes={"A": bad})


@pytest.mark.parametrize("route", [*BACKENDS, "planner"])
def test_package_direct_rechecks_restored_leg_flag(route):
    from quantbt import build_arbitrage_order_plan

    args = _direct_book()
    bad = replace(args["spec"].legs[0])
    args["spec"] = replace(args["spec"], legs=(bad, *LEGS[1:]))
    object.__setattr__(bad, "funding_enabled", "False")
    with pytest.raises(ValueError, match="funding_enabled"):
        if route == "planner":
            build_arbitrage_order_plan(**args)
        else:
            _direct_engine(route).run_package_arbitrage(**args, funding_rate=0.01)
