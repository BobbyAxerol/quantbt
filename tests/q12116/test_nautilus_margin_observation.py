"""Nautilus signal, bracket and DCA routes enforce no margin rule; the result must say so.

Cash 1000, leverage 10, maintenance 5%, taker fee 0.04%, long ETH @ 100.
Admission: 99 units need 990 <= 1000 - 3.96 = 996.04; 100 units need 1000 > 1000 - 4 = 996.
Maintenance with 50 units: 1000 - 2 - 50 * (100 - P) against 2.5 * P.
P = 85: 248 > 212.5. P = 84: 198 < 210. P = 60: equity -1002.
"""
import warnings

import pandas as pd
import pytest

from quantbt import BracketOrderSpec, DcaGridSpec, OrderSide, QuantBTEndpoint

pytest.importorskip("nautilus_trader")
SYMBOL = "ETHUSDT-PERP.BINANCE"
HOURS = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
ACCOUNT = dict(initial_capital=1_000.0, leverage=10.0, maintenance_ratio=0.05, use_funding=False)


def _run(route, units, last):
    rows = [(100.0,) * 4] * 2 + [(100.0, 100.0, last, last)] + [(last,) * 4] * 2
    data = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=HOURS).assign(volume=1e6)
    order = dict(symbol=SYMBOL, entry_timestamp=HOURS[1], side=OrderSide.BUY,
                 take_profit_price=200.0, stop_loss_price=10.0)
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        if route == "signal":
            result = QuantBTEndpoint.nautilus_validation(alloc_per_trade=units * 100.0, **ACCOUNT).simulate(
                data=data, symbols=[SYMBOL], signal=pd.Series([0.0, 1, 1, 1, 1], index=HOURS))
        elif route == "bracket":
            result = QuantBTEndpoint.nautilus_bracket_orders(
                spec=BracketOrderSpec(qty=units, **order), **ACCOUNT).simulate(data=data)
        else:
            result = QuantBTEndpoint.nautilus_dca_grid(
                spec=DcaGridSpec(base_qty=units, **order), **ACCOUNT).simulate(data=data)
    return result, [w for w in seen if "does not enforce initial margin" in str(w.message)]


@pytest.mark.parametrize("route", ["signal", "bracket", "dca"])
@pytest.mark.parametrize("units,last,final,initial,maintenance", [
    (99.0, 100.0, 996.04, 0, 0),
    (100.0, 100.0, 996.0, 1, 0),
    (50.0, 85.0, 248.0, 0, 0),
    (50.0, 84.0, 198.0, 0, 3),
    (50.0, 60.0, -1_002.0, 0, 3),
])
def test_unenforced_limits_are_reported_and_the_account_is_unchanged(route, units, last, final, initial, maintenance):
    result, seen = _run(route, units, last)
    assert float(result.equity.iloc[-1]) == pytest.approx(final, abs=1e-6)
    assert float(result.positions.iloc[-1, 0]) == units and not result.liquidated
    observed = result.metadata["nautilus_margin_observation_v1"]
    assert observed["initial_margin_admission"] == observed["maintenance_liquidation"] == "not_enforced"
    assert observed["initial_margin_shortfall_at"] == [str(HOURS[1])] * initial
    assert observed["maintenance_breach_at"] == [str(t) for t in HOURS[2:]] * bool(maintenance)
    config = result.metadata["run_config"]
    assert config["execution"]["reject_on_insufficient_margin"] is False
    assert config["requested_execution"]["reject_on_insufficient_margin"] is True
    assert len(seen) == bool(initial or maintenance)
    assert all(w.category is UserWarning and w.filename == __file__ for w in seen)


def test_portfolio_targets_keep_their_own_admission():
    # The same oversized target is refused here: 1000 of notional needs 100% of the cash plus the fee.
    data = pd.DataFrame([(100.0,) * 4] * 5, columns=["open", "high", "low", "close"], index=HOURS).assign(volume=1e6)
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        result = QuantBTEndpoint.portfolio(backend="nautilus", alloc_per_trade=10_000.0, **ACCOUNT).simulate(
            data={SYMBOL: data}, symbols=[SYMBOL],
            positions=pd.DataFrame({SYMBOL: [0.0, 1, 1, 1, 1]}, index=HOURS))
    assert not result.positions.to_numpy().any()
    assert result.metadata["nautilus_margin_observation_v1"]["initial_margin_admission"] == "portfolio_market_targets"
    assert result.metadata["run_config"]["execution"]["reject_on_insufficient_margin"] is True
    assert not [w for w in seen if "does not enforce initial margin" in str(w.message)]
