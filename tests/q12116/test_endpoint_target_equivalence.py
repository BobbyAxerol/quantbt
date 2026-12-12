"""Cross-check owned targets, static market tapes and the portfolio ledger."""

from decimal import Decimal as D
from random import Random

import pandas as pd
import pytest
from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1 as V4,
    CloseIngressOHLCV1 as V5,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint as Q,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.funding_clock import FundingEventRates
from quantbt.core.portfolio_conditional import PortfolioConditionalV1
from quantbt.core.owned_protection import OwnedProtectionV2


def market(prices):
    idx = pd.date_range("2026-12-05T07:57Z", periods=len(prices), freq="min").as_unit(
        "ns"
    )
    frame = pd.DataFrame(
        {k: prices for k in ("open", "high", "low", "close")}, index=idx
    ).assign(volume=500.0)
    return idx, {"ETH": frame}


def contract(clock, idx):
    return clock(tuple(map(int, idx.asi8 - 60_000_000_000)), "OHLC")


def check(actual, expected):
    assert list(actual) == pytest.approx(
        [float(x) for x in expected], rel=1e-12, abs=1e-10
    )


@pytest.mark.parametrize("clock", [V4, V5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize(
    "step,counts",
    [
        ("0.01", [17, 18, 17, 0, 0]),
        ("0.01", [3, 17, 18, -19, 0]),
        ("0.001", [12, -13, 18, 17, 0]),
        ("0.1", [29, 30, 29, -1, 0]),
    ],
)
def test_target_lot_journal(clock, backend, side, step, counts):
    prices = [100, 100, 101, 102, 103, 104]
    idx, data = market(prices)
    units = [side * n * D(step) for n in [0, *counts]]
    spec = PortfolioConditionalV1(
        contract(clock, idx),
        OwnedProtectionV2(0.30, 0.30, adopt_inventory=True, allow_reversal=True),
        basis="units",
    )
    out = Q.portfolio(
        backend="native_event",
        native_backend=backend,
        portfolio_execution=spec,
        account=AccountConfig(1000.0, leverage=2.0),
        fee_rate=0.001,
        slippage_bps=0.0,
        qty_step=float(step),
        use_funding=False,
        report_level="audit",
    ).simulate(
        data=data,
        positions=pd.DataFrame({"ETH": list(map(float, units[1:])) + [0.0]}, index=idx),
        symbols=["ETH"],
    )
    # Observations become eligible at the following bar. No signal is
    # inferred from the execution bar. Reversals are a single market delta.
    deltas = [b - a for a, b in zip(units, units[1:])]
    check(out.positions.values.ravel(), units)
    check((f.signed_qty for f in out.fills), [q for q in deltas if q])
    check((f.price for f in out.fills), [p for p, q in zip(prices[1:], deltas) if q])
    fees = [abs(q) * p / D(1000) for q, p in zip(deltas, prices[1:])]
    check((f.fee for f in out.fills), [fee for fee in fees if fee])
    check(out.fees, [0, *fees])
    nav = [D(1000)]
    for i, fee in enumerate(fees):
        nav.append(nav[-1] + units[i] * (prices[i + 1] - prices[i]) - fee)
    check(out.equity, nav)


def static_market(idx, data, cfg, clock, backend, units):
    orders = []
    for i, (a, b) in enumerate(zip(units, units[1:]), start=1):
        if a != b:
            orders.append(
                OrderCommand(
                    idx[i],
                    symbol="ETH",
                    order_id=str(i),
                    order_type=OrderType.MARKET,
                    side=OrderSide.BUY if b > a else OrderSide.SELL,
                    qty=float(abs(b - a)),
                )
            )
    return Q.event_driven_chronological(
        chronology=contract(clock, idx), input_mode="orders", backend=backend, **cfg
    ).simulate(data=data, order_commands=orders)


@pytest.mark.parametrize("seed", range(80))
def test_linear_equivalence(seed):
    # Freeze the entire strategy in integer lots. No order at fixing, so
    # open vs close eligibility cannot change entitlement in this matrix.
    rng = Random(seed)
    step = D(rng.choice(["0.01", "0.1", "0.25", "0.001", "1"]))
    a, b, c, d = (rng.randint(-20, 20) for _ in range(4))
    units = [n * step for n in (0, a, b, b, c, d, 0)]
    mult = D(rng.choice([1, 2.5, 10]))
    slip = rng.choice([0, 17, 101])
    prices = [95, 100, 111, 127, 104, 91, 98]
    idx, data = market(prices)
    cfg = dict(
        initial_capital=10000.0,
        leverage=3.0,
        contract_size=float(mult),
        fee_rate=0.003,
        slippage_bps=slip,
        use_funding=True,
        qty_step=float(step),
        funding_rate=FundingEventRates(pd.Series(0.01, index=idx[3:4])),
    )
    nav, fees, funding, notional = [D(10000)], [0], [0], [0]
    fills = []
    for i, p in enumerate(prices[1:], start=1):
        old = units[i - 1]
        delta = units[i] - old
        execution = p * (1 + (1 if delta > 0 else -1) * D(slip) / 10000)
        fees.append(abs(delta) * execution * mult * D(".003"))
        funding.append(old * p * mult / 100 if i == 3 else 0)
        nav.append(
            nav[-1]
            + old * (p - prices[i - 1]) * mult
            + delta * (p - execution) * mult
            - funding[-1]
            - fees[-1]
        )
        notional.append(abs(units[i]) * p * mult)
        if delta:
            fills.append((idx[i], delta, execution, fees[-1]))
    positions = pd.DataFrame({"ETH": list(map(float, units))}, index=idx)
    ep = Q.portfolio(hedge_type="target_units", **cfg)

    def verify(result):
        check(result.positions.values.ravel(), units)
        check(result.equity, nav)
        check(result.fees, fees)
        check(result.funding, funding)
        check(result.margin.initial_margin, [D(v) / 3 for v in notional])
        check(result.margin.maintenance_margin, [D(v) / 200 for v in notional])

    verify(ep.simulate(data=data, positions=positions))
    verify(ep.prepare_service_context(data=data).simulate(positions=positions))
    for clock in (V4, V5):
        for backend in ("python", "rust"):
            out = static_market(idx, data, cfg, clock, backend, units)
            verify(out)
            assert len(out.fills) == len(fills)
            for fill, (at, q, price, fee) in zip(out.fills, fills):
                assert fill.timestamp == at
                check([fill.signed_qty, fill.price, fill.fee], [q, price, fee])


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_open_and_close_are_distinct_at_funding(backend):
    idx, data = market([100, 100, 100, 100, 100])
    data["ETH"].loc[idx[3], ["open", "high"]] = 110
    cfg = dict(
        initial_capital=10000.0,
        leverage=3.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=True,
        funding_rate=FundingEventRates(pd.Series(0.01, index=idx[3:4])),
    )
    units = [0, 1, 1, -1, 0]
    for clock, price, cost, nav in [(V4, 110, -1, 10021), (V5, 100, 1, 9999)]:
        out = static_market(idx, data, cfg, clock, backend, units)
        assert out.fills[1].price == price
        check(out.funding, [0, 0, 0, cost, 0])
        check(out.equity, [10000, 10000, 10000, nav, nav])
    pt = Q.portfolio(hedge_type="target_units", **cfg).simulate(
        data=data, positions=pd.DataFrame({"ETH": units}, index=idx)
    )
    check(pt.funding, [0, 0, 0, 1, 0])
    check(pt.equity, [10000, 10000, 10000, 9999, 9999])


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [V4, V5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("replace_target", [False, True])
def test_partial_target_last_lot(backend, clock, side, replace_target):
    idx, data = market([100] * 5)
    touch = "low" if side > 0 else "high"
    data["ETH"].loc[idx[2:], touch] = 100 - 6 * side
    capacity = CandleFillCapacityV1(((0.0,), (0.0,), (0.17,), (0.01,), (0.25,)))
    profile = clock(
        tuple(map(int, idx.asi8 - 60_000_000_000)), "OHLC", fill_capacity=capacity
    )
    spec = PortfolioConditionalV1(
        profile,
        OwnedProtectionV2(0.30, 0.30, adopt_inventory=True, allow_reversal=True),
        basis="units",
        limit_offset_pct=0.05,
    )
    values = [0.25 if replace_target else 0.18] * 2 + [0.18] * 3
    out = Q.portfolio(
        backend="native_event",
        native_backend=backend,
        portfolio_execution=spec,
        account=AccountConfig(1000.0, leverage=2.0),
        fee_rate=0.001,
        slippage_bps=0.0,
        qty_step=0.01,
        use_funding=False,
        report_level="audit",
    ).simulate(
        data=data,
        positions=pd.DataFrame({"ETH": [side * q for q in values]}, index=idx),
        symbols=["ETH"],
    )
    price = 100 - 5 * side
    check(out.positions.values.ravel(), [0, 0, side * 0.17, side * 0.18, side * 0.18])
    check((f.signed_qty for f in out.fills), [side * 0.17, side * 0.01])
    check((f.price for f in out.fills), [price, price])
    assert [f.timestamp for f in out.fills] == [idx[2], idx[3]]
    check(
        out.equity,
        [1000, 1000] + [1000 + q * (5 - price * 0.001) for q in (0.17, 0.18, 0.18)],
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [V4, V5])
@pytest.mark.parametrize(
    "basis,amounts",
    [
        ("units", [0.179, 0.18, 0.179, 0, 0]),
        ("notional", [35.8, 36.0, 35.8, 0, 0]),
        ("weight", [0.0358, 0.036, 0.0358, 0, 0]),
    ],
)
def test_floor_target_before_differencing(backend, clock, basis, amounts):
    # At 200 quote per contract the first desired exposure is 17.9 lots.
    # Admit 17, then add exactly one lot, and close from actual inventory.
    idx, data = market([100] * 5)
    spec = PortfolioConditionalV1(
        contract(clock, idx),
        OwnedProtectionV2(0.30, 0.30, adopt_inventory=True, allow_reversal=True),
        basis=basis,
    )
    out = Q.portfolio(
        backend="native_event",
        native_backend=backend,
        portfolio_execution=spec,
        account=AccountConfig(1000.0, leverage=2.0),
        contract_size=2.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        qty_step=0.01,
        use_funding=False,
        report_level="audit",
    ).simulate(
        data=data, positions=pd.DataFrame({"ETH": amounts}, index=idx), symbols=["ETH"]
    )
    check(out.positions.values.ravel(), [0, 0.17, 0.18, 0.17, 0])
    check([f.signed_qty for f in out.fills], [0.17, 0.01, -0.01, -0.17])
    check(out.equity, [1000] * 5)
    check(out.margin.initial_margin, [0, 17, 18, 17, 0])
