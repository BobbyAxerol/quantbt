"""P05 public scalar and WFO account feasibility guards."""

import pytest

from quantbt import AccountConfig, QuantBTEndpoint
from quantbt.core.schema import MarginMode, OmsMode
from tests.test_mac_p02_standalone_sizing import market, signal


UNSUPPORTED = [
    ({"margin_mode": MarginMode.ISOLATED}, "margin_mode='cross'"),
    ({"oms_mode": OmsMode.HEDGING}, "oms_mode='netting'"),
    ({"margin_buffer": .9}, "margin_buffer"),
]


@pytest.mark.parametrize("runtime", ["numba", "rust"])
@pytest.mark.parametrize(("account_change", "error"), UNSUPPORTED)
def test_scalar_pct_rejects_unsupported_account_before_booking(runtime, account_change, error):
    data = market([100., 100., 110., 120.])
    endpoint = QuantBTEndpoint.pct_equity(
        account=AccountConfig(initial_capital=1000., **account_change), target_runtime=runtime,
        fee_rate=0., slippage_bps=0., alloc_per_trade=.5, use_funding=False,
    )
    with pytest.raises(NotImplementedError, match=error):
        endpoint.backtest(data=data, signal=signal(data, [0, 1, 1, 0]))
    assert endpoint.engine is None and endpoint.result is None


@pytest.mark.parametrize(("scorer", "native_policy", "target_runtime"), [
    ("endpoint", "off", "numba"),
    ("endpoint", "require", "rust"),
    ("proxy", "off", "numba"),
])
@pytest.mark.parametrize(("account_change", "error"), UNSUPPORTED)
def test_pct_wfo_refuses_invalid_account_before_building_engine(
    monkeypatch, scorer, native_policy, target_runtime, account_change, error,
):
    import quantbt.endpoint as implementation
    import quantbt.walkforward as walkforward

    def unexpected(*_args, **_kwargs):
        pytest.fail("unsupported account reached strategy/scorer creation")

    monkeypatch.setattr(implementation, "_make_walkforward_endpoint_scorer", unexpected)
    monkeypatch.setattr(walkforward, "WalkForwardEngine", unexpected)
    endpoint = QuantBTEndpoint.walk_forward(
        strategy_class=unexpected, target_mode="pct_equity", target_runtime=target_runtime,
        optimization_config={"scoring_backend": scorer, "native_prepared_wfo": native_policy},
        account=AccountConfig(initial_capital=1000., **account_change),
        use_funding=False,
    )
    data = market([100.] * 6)
    with pytest.raises(NotImplementedError, match=error):
        endpoint.backtest(data=data, params={"value": 1})
    assert endpoint.engine is None and endpoint.result is None
