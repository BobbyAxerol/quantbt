"""C3 probe: per Nautilus route, contract_size and InstrumentSpec multiplier (raised / ignored / applied), then IM and MM.
50 lots @100 -> 60, multiplier 1 loses 2000 gross. cs=10 must lose 20000 or be refused before fills."""

from importlib.util import find_spec

import pandas as pd
import pytest
from quantbt import (
    QuantBTEndpoint as Q,
    OrderIntent,
    OrderSide,
    OrderType,
    TimeInForce,
    DcaGridSpec,
    BracketOrderSpec,
    BasketSpec,
    BasketLegSpec,
    InstrumentSpec,
)
from tests.q12116.test_nautilus_package_authority import _vertex_profile

E = "ETHUSDT-PERP.BINANCE"
H = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
D = pd.DataFrame(
    [(100,) * 4, (100,) * 4, (100, 100, 60, 60), (60,) * 4, (60,) * 4],
    columns=["open", "high", "low", "close"],
    index=H,
    dtype=float,
).assign(volume=1e6)


def _run(route, cap, lev, **kw):
    A = dict(
        initial_capital=cap,
        leverage=lev,
        maintenance_ratio=0.05,
        use_funding=False,
        **kw,
    )
    s = pd.Series([0.0, 1, 1, 1, 1], index=H)
    n = (
        5.0 if route.endswith("candle") else 50.0
    )  # candle profile declares size 16 and full 1x financing
    if n == 5.0:
        A["leverage"] = 1.0
    if route in ("orders", "orders_candle"):
        o = OrderIntent(
            timestamp=H[1],
            symbol=E,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            qty=n,
            tif=TimeInForce.IOC,
            tag="p",
        )
        if route == "orders_candle":
            A["execution_contract"] = _vertex_profile(H, 1)
        return Q.orders(backend="nautilus", **A).simulate(
            data=D, symbols=[E], orders=[o]
        )
    if route == "signal":
        return Q.nautilus_validation(alloc_per_trade=5000.0, **A).simulate(
            data=D, symbols=[E], signal=s
        )
    if route in ("dca", "bracket", "bracket_candle"):
        if route == "bracket_candle":
            A["execution_contract"] = _vertex_profile(H, 1)
        if route == "dca":
            return Q.nautilus_dca_grid(
                spec=DcaGridSpec(
                    symbol=E, entry_timestamp=H[1], side=OrderSide.BUY, base_qty=50.0
                ),
                **A,
            ).simulate(data=D)
        return Q.nautilus_bracket_orders(
            spec=BracketOrderSpec(E, H[1], OrderSide.BUY, n, take_profit_price=200.0),
            **A,
        ).simulate(data=D)
    if route == "portfolio":
        return Q.portfolio(backend="nautilus", sizing="target_units", **A).simulate(
            data={E: D}, positions=pd.DataFrame({E: s * 50})
        )
    if route == "arbitrage":
        from quantbt import (
            BasisArbitrageSpec,
            ArbitrageLeg,
            HedgePolicy,
            HedgePolicyKind,
            SizingPolicy,
            SizingPolicyKind,
            ArbExecutionPolicy,
            PackageExecutionKind,
        )

        B = "BTCUSDT-PERP.BINANCE"
        spec = BasisArbitrageSpec(
            "b",
            legs=(
                ArbitrageLeg(symbol=E, ratio=1.0, asset_class="crypto"),
                ArbitrageLeg(symbol=B, ratio=-1.0, asset_class="crypto"),
            ),
            hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
            sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=50.0),
            execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.BEST_EFFORT),
        )
        flat = D.copy()
        flat[["open", "high", "low", "close"]] = 100.0
        return Q.arbitrage(spec.arb_type.value, spec, backend="nautilus", **A).simulate(
            data={E: D, B: flat}, signal=s
        )
    if route == "basket":
        return Q.basket(
            backend="nautilus",
            basket=BasketSpec(
                basket_id="B",
                legs=(BasketLegSpec(symbol=E, ratio=1.0),),
                gross_notional=5000.0,
            ),
            **A,
        ).simulate(data={E: D}, signal=s)


ROUTES = (
    "orders_candle",
    "bracket_candle",
    "dca",
    "bracket",
    "basket",
    "portfolio",
    "arbitrage",
)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("size", [0.1, 10.0])
def test_packages_preserve_unit_or_refuse_conflicting_multiplier(route, size):
    for kwargs in (
        dict(contract_size=size),
        dict(contract_size={E: size}),
        dict(instruments={E: InstrumentSpec(symbol=E, contract_size=size)}),
    ):
        with pytest.raises(
            (ValueError, NotImplementedError), match="contract|multiplier"
        ):
            _run(route, 100000.0, 10.0, **kwargs)


@pytest.mark.parametrize("route", ROUTES)
def test_package_unit_multiplier_fills_with_nautilus(route):
    # The valid control is independent of the two invalid multiplier sizes.
    if find_spec("nautilus_trader") is None:
        pytest.skip("unit fill control requires NautilusTrader")
    assert _run(route, 100000.0, 10.0).fills
