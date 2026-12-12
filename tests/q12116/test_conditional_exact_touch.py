"""An exact limit or protection touch and a one-ULP miss are different paths."""
import math

import pandas as pd
import pytest

from quantbt import AccountConfig, ChronologicalOHLCV1, CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioConditionalV1
from tests.test_mac_p08_shared_account_authority import FLAT, INDEX, OPENING, _bars


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("mode", ("long_tp", "short_sl", "short_entry"))
@pytest.mark.parametrize("touch", (False, True))
def test_decimal_frontier(backend, clock, mode, touch):
    high = 110. if touch else math.nextafter(110., 0.)
    limit = mode == "short_entry"
    side = 1 if mode == "long_tp" else -1
    spec = PortfolioConditionalV1(
        clock(OPENING, "OHLC"),
        OwnedProtectionV2(.5 if limit else .1, .5 if limit else .1,
                          adopt_inventory=True, allow_reversal=True),
        limit_offset_pct=.1 if limit else None,
    )
    result = QuantBTEndpoint.portfolio(
        backend="native_event", native_backend=backend, portfolio_execution=spec,
        account=AccountConfig(1000., leverage=2.), fee_rate=.001, slippage_bps=0.,
        qty_step=1., use_funding=False, report_level="audit",
    ).simulate(data={"A": _bars(FLAT, FLAT, (100., high, 100., 100.), FLAT)},
               positions=pd.DataFrame({"A": float(side)}, index=INDEX), symbols=["A"])
    expected = [] if limit else [(INDEX[1], 100., side)]
    if touch:
        expected.append((INDEX[2], 110., side if limit else -side))
    assert [(f.timestamp, f.price, f.signed_qty) for f in result.fills] == expected
    assert result.equity.iloc[-1] == pytest.approx(
        1000. + sum(q * (100. - p) - abs(q) * p * .001 for _, p, q in expected))


@pytest.mark.parametrize("backend", ("reference", "numba", "rust"))
@pytest.mark.parametrize("side,tick,entry,target,miss", [
    (1, 0., 100., 110., math.nextafter(110., 0.)),
    (-1, 0., 100., 110., math.nextafter(110., 0.)),
    (1, .01, 68123., 68123.01, 68123.),
    (1, .001, 68123., 68123.002, 68123.001),
    (-1, .01, 68123., 68123.07, 68123.06),
])
@pytest.mark.parametrize("touch", (False, True))
def test_one_minute_protection_does_not_gain_or_lose_a_tick(backend, side, tick, entry, target, miss, touch):
    from quantbt import IntrabarIntentTape
    from quantbt.core.intrabar_reference import IntrabarLevelMode

    mode = IntrabarLevelMode.ABSOLUTE_PRICE if tick else IntrabarLevelMode.PERCENT_DISTANCE
    high = target if touch else miss
    level = [target if tick else .1, math.nan, math.nan]
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0], entry_size=[1., 0., 0.], level_mode=mode,
        take_profit_value=level if side > 0 else None, stop_value=level if side < 0 else None,
    )
    frame = pd.DataFrame([(entry,) * 4, (entry, high, entry, entry), (entry,) * 4],
        columns=["open", "high", "low", "close"],
        index=pd.date_range("2026-01-01", periods=3, freq="min", tz="UTC")).assign(volume=1.)
    result = QuantBTEndpoint.intrabar_bracket_chronological(
        backend=backend, level_mode=mode, path="OHLC", tick_size=tick, qty_step=1.,
        initial_capital=100000., leverage=1., fee_rate=0., maintenance_ratio=0.,
        slippage_bps=0., use_funding=False,
    ).simulate(data=frame, symbols=["X"], intent=intent)
    expected = [entry, target] if touch else [entry]
    assert [f.price for f in result.fills] == pytest.approx(expected, abs=1e-10, rel=0)
    assert result.positions.iloc[-1, 0] == (0 if touch else side)


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("role", ("safety", "tp", "sl"))
def test_static_dca_percentage_exact_touch(backend, role):
    from quantbt import DcaGridSpec, OrderSide

    spec = DcaGridSpec("A", INDEX[1], OrderSide.BUY if role == "tp" else OrderSide.SELL,
                       entry_price=100., base_qty=1., safety_order_count=int(role == "safety"),
                       safety_qty=1. if role == "safety" else None, step_pct=.1,
                       take_profit_pct=.1 if role == "tp" else None,
                       stop_loss_pct=.1 if role == "sl" else None)
    data = _bars(FLAT, FLAT, (100., 110., 100., 100.), FLAT)
    run = QuantBTEndpoint.native_event_dca_grid(
        spec=spec, initial_capital=1000., report_level="audit", use_funding=False,
        execution_contract=ChronologicalOHLCV1(OPENING, "OHLC"), native_backend=backend,
        fee_rate=0., slippage_bps=0.,
    ).simulate(data=data)
    assert [f.price for f in run.fills] == [100., 110.]


def test_large_price_alignment_and_both_neighbors_against_decimal():
    from decimal import Decimal
    from quantbt.core.intrabar_primitives import _quantize_price
    from quantbt.core.intrabar_kernel import _quantize_price_numba, _level_price_numba, LEVEL_PERCENT_DISTANCE
    from quantbt.core.price_offset import offset_price

    for tick in map(Decimal, ("0.01", "0.05", "0.1", "0.001")):
        for index in range(1, 61):
            exact = Decimal(68123) + tick * index
            for side in (-1, 1):
                for fraction in (-1, 0, 1):
                    raw = float(exact + fraction * tick / 10)
                    expected = float(exact + (side * tick if side == fraction else 0))
                    for model in (_quantize_price, _quantize_price_numba):
                        assert model(raw, side, float(tick)) == pytest.approx(expected, abs=2e-11, rel=0)
    for basis in map(Decimal, ("1.99", "0.039", "100", "68123.01")):
        for ratio in map(Decimal, ("0.1", "0.17", "0.09", "0.0025", "0.00001")):
            for side in (-1, 1):
                expected = float(basis * (1 + side * ratio))
                assert offset_price(float(basis), float(ratio) * side, True) == expected
                assert _level_price_numba(float(basis), side, float(ratio), LEVEL_PERCENT_DISTANCE, False, 0.) == expected
