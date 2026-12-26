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
