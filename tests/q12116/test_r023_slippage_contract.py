"""AG-R023: legacy `slippage` (a fraction) against `slippage_bps`, as documented in docs/endpoint.md.

Hand arithmetic, 50 units bought at 100 and sold at 120, capital 10,000, one-way fee 0.001,
slippage 0.001 = 10 bps:
  applied: buy 100.1 (fee 5.005), sell 119.88 (fee 5.994)
           10,000 + 50 * 19.78 - 10.999 = 10,978.001
  ignored: fees 5 + 6, 10,000 + 1,000 - 11 = 10,989
Pair +2 A 100->110, -2 B 50->45:
  applied: A 100.1 / 109.89, B 49.95 / 45.045, gross 29.39, fees 0.60997 -> 10,028.78003
  ignored: gross 30, fees 0.61 -> 10,029.39
"""
import warnings

import pandas as pd
import pytest

from quantbt import (
    BasketLegSpec,
    BasketSpec,
    ExecutionConfig,
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)

APPLIED, IGNORED = 10_978.001, 10_989.0
BASE = dict(initial_capital=10_000.0, leverage=1.0, use_funding=False, fee_rate=0.001)


def _bars(closes):
    index = pd.date_range("2026-01-01", periods=len(closes), freq="1D", tz="UTC")
    c = pd.Series(closes, index=index, dtype=float)
    return pd.DataFrame(dict(open=c, high=c, low=c, close=c, volume=1e6))


BARS = _bars([100, 100, 120, 120])
SIGNAL = pd.Series([0.0, 1.0, 1.0, 0.0], index=BARS.index)


def _signal(backend):
    return (
        lambda **k: QuantBTEndpoint.signal_notional(alloc_per_trade=5_000.0, backend=backend, **BASE, **k),
        lambda ep: ep.backtest(data=BARS, signal=SIGNAL),
    )


def _prepared_signal():
    return (
        lambda **k: QuantBTEndpoint.signal_notional(alloc_per_trade=5_000.0, **BASE, **k),
        lambda ep: ep.prepare_service_context(data=BARS, symbols=["X"]).backtest(signal=SIGNAL),
    )


def _orders():
    rows = [(1, OrderSide.BUY), (3, OrderSide.SELL)]
    orders = [
        OrderIntent(timestamp=BARS.index[i], symbol="X", side=side, order_type=OrderType.MARKET,
                    qty=50.0, tif=TimeInForce.IOC)
        for i, side in rows
    ]
    return (
        lambda **k: QuantBTEndpoint.orders(**BASE, **k),
        lambda ep: ep.simulate(data=BARS, orders=orders, symbols=["X"]),
    )


def _basket():
    legs = (BasketLegSpec(symbol="A", ratio=1.0), BasketLegSpec(symbol="B", ratio=-1.0))
    basket = BasketSpec(basket_id="P", legs=legs, gross_notional=300.0)
    data = {"A": _bars([100, 100, 110, 110]), "B": _bars([50, 50, 45, 45])}
    return (
        lambda **k: QuantBTEndpoint.basket(basket=basket, **{**BASE, "leverage": 2.0}, **k),
        lambda ep: ep.simulate(data=data, signal=SIGNAL),
    )


def _portfolio(prepared):
    positions = pd.DataFrame({"A": SIGNAL})

    def run(ep):
        if prepared:
            return ep.prepare_service_context(data={"A": BARS}, symbols=["A"]).backtest(positions=positions)
        return ep.backtest(data={"A": BARS}, positions=positions, symbols=["A"])

    return lambda **k: QuantBTEndpoint.portfolio(alloc_per_trade=5_000.0, **BASE, **k), run


def _intrabar(name):
    entry = pd.Series([50.0, 0.0, 0.0, 0.0], index=BARS.index)
    return (
        lambda **k: getattr(QuantBTEndpoint, name)(report_level="audit", **BASE, **k),
        lambda ep: ep.backtest(data=BARS, signal=entry, symbols=["X"]),
    )


IGNORING = {
    "signal_auto": (*_signal("auto"), APPLIED, IGNORED),
    "signal_vectorized": (*_signal("native_vectorized"), APPLIED, IGNORED),
    "signal_event": (*_signal("native_event"), APPLIED, IGNORED),
    "signal_prepared": (*_prepared_signal(), APPLIED, IGNORED),
    "orders": (*_orders(), APPLIED, IGNORED),
    "basket": (*_basket(), 10_028.78003, 10_029.39),
}
CONVERTING = {
    "portfolio": _portfolio(False),
    "portfolio_prepared": _portfolio(True),
    "intrabar_reference": _intrabar("intrabar_bracket_reference"),
    "intrabar_numba": _intrabar("intrabar_bracket"),
    "intrabar_rust": _intrabar("intrabar_bracket_rust"),
}


def _slippage_warnings(call):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        value = call()
    return value, [w.category for w in caught if "slippage" in str(w.message)]


def _nav(result):
    return float(result.equity.iloc[-1])


@pytest.mark.parametrize("name", IGNORING)
def test_native_routes_ignore_the_fraction_and_say_so_once(name):
    make, run, applied, ignored = IGNORING[name]
    for costs, expected, category in (
        ({}, ignored, []),
        (dict(slippage=0.0), ignored, []),
        (dict(slippage=0.001), ignored, [UserWarning]),
        (dict(slippage_bps=10.0), applied, []),
        (dict(execution=ExecutionConfig(slippage_bps=10.0)), applied, []),
    ):
        result, categories = _slippage_warnings(lambda: run(make(**costs)))
        assert _nav(result) == pytest.approx(expected, abs=1e-6), costs
        assert categories == category, costs


@pytest.mark.parametrize("name", CONVERTING)
def test_converting_routes_apply_the_fraction_and_deprecate_it_once(name):
    make, run = CONVERTING[name]
    for costs, expected, category in (
        ({}, IGNORED, []),
        (dict(slippage=0.0), IGNORED, [DeprecationWarning]),
        (dict(slippage=0.001), APPLIED, [DeprecationWarning]),
        (dict(slippage_bps=10.0), APPLIED, []),
    ):
        result, categories = _slippage_warnings(lambda: run(make(**costs)))
        assert _nav(result) == pytest.approx(expected, abs=1e-6), costs
        assert categories == category, costs


@pytest.mark.parametrize("name", [*IGNORING, *CONVERTING])
def test_both_spellings_together_are_refused(name):
    make = (IGNORING.get(name) or CONVERTING.get(name))[0]
    with pytest.raises(ValueError, match="either slippage_bps or legacy slippage"):
        make(slippage=0.001, slippage_bps=10.0)


WFO_BARS = _bars([100, 100, 120, 120, 120, 100, 100, 100, 120, 120])
WFO_SIGNAL = pd.Series([0.0, 1, 1, 0, 0, 0, 0, 1, 1, 0], index=WFO_BARS.index)


def _wfo_strategy(data, params=None, train_index=None, test_index=None, **_):
    return WFO_SIGNAL.reindex(data.index if test_index is None else test_index)


@pytest.mark.parametrize("target,backend,costs,total_return", [
    # Omitted legacy costs keep the 1 bp default: buy 100.01 (5.0005), sell 119.988 (5.9994).
    ("signal_notional", "legacy", {}, 0.09879001),
    ("pct_equity", "auto", {}, 0.09879001),
    ("signal_notional", "auto", {}, 0.0989),
    ("signal_notional", "auto", dict(slippage=0.001), 0.0989),
    ("signal_notional", "auto", dict(slippage_bps=10.0), 0.0978001),
    ("signal_notional", "legacy", dict(slippage=0.001), 0.0978001),
    ("pct_equity", "auto", dict(slippage=0.001), 0.0978001),
    ("dca_ladder", "auto", dict(slippage=0.001), 0.0978001),
    ("dca_ladder", "auto", dict(slippage_bps=10.0), 0.0978001),
])
def test_walk_forward_scores_and_deploys_at_the_same_cost(monkeypatch, target, backend, costs, total_return):
    from quantbt import endpoint as module

    scores = []
    original = module._WalkForwardEndpointScorer.score_batch

    def record(self, tasks):
        rows = original(self, tasks)
        scores.extend(row["mean_return"] for row in rows)
        return rows

    monkeypatch.setattr(module._WalkForwardEndpointScorer, "score_batch", record)
    ep, categories = _slippage_warnings(lambda: QuantBTEndpoint.walk_forward(
        strategy_class=_wfo_strategy, split_mode=WFO_BARS.index[6], split_frequency="single",
        target_mode=target, backend=backend, optimization_mode="mode_1_decay", optuna_trials=1,
        optimization_config={"scoring_backend": "endpoint"},
        alloc_per_trade=0.5 if target == "pct_equity" else 5_000.0, **BASE, **costs,
    ))
    ignored = target == "signal_notional" and backend == "auto" and "slippage" in costs
    assert categories == ([UserWarning] if ignored else [])
    result = ep.backtest(data=WFO_BARS, param_ranges={"x": (0, 1, 1)})
    # The fitting and the test window each hold one round trip of the same prices.
    assert scores and scores == pytest.approx([total_return] * len(scores), abs=1e-9)
    assert _nav(result) == pytest.approx(10_000.0 * (1.0 + total_return), abs=1e-6)
