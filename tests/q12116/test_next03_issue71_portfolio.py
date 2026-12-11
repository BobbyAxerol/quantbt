"""Public issue #71B controls for the modeled chronological portfolio route."""

import json

import pandas as pd
import pytest

from quantbt import LiquidationCloseoutV1, QuantBTEndpoint
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioConditionalV1
from quantbt.core.schema import AccountConfig


FLAT_BAR = (100, 100, 100, 100)
COMMON_BAR = (100, 160, 40, 100)


def _market(last_a, last_b):
    index = pd.date_range("2026-01-01", periods=3, freq="1h", tz="UTC").as_unit("ns")
    data = {symbol: pd.DataFrame([FLAT_BAR, FLAT_BAR, last], index=index,
                                columns=["open", "high", "low", "close"]).assign(volume=100.)
            for symbol, last in (("A", last_a), ("B", last_b))}
    return index, data


def execute_portfolio(path, last_a, last_b, *, flatten=False, starting_cash=1000., units=10.,
                      maintenance_ratio=.005):
    index, data = _market(last_a, last_b)
    chronology = ChronologicalOHLCV1(tuple(int(at) - 3_600_000_000_000 for at in index.asi8), path)
    spec = PortfolioConditionalV1(
        chronology, OwnedProtectionV2(.995, .995, adopt_inventory=True, allow_reversal=True), basis="units",
    )
    endpoint = QuantBTEndpoint.portfolio(
        backend="native_event", native_backend="rust", portfolio_execution=spec,
        account=AccountConfig(starting_cash, leverage=10., maintenance_ratio=maintenance_ratio,
                              liquidation_execution=LiquidationCloseoutV1(additional_fee_rate=.001)),
        fee_rate=0., use_funding=False, report_level="audit",
    )
    targets = pd.DataFrame({"A": (units, 0. if flatten else units, units),
                            "B": (-units, 0. if flatten else -units, -units)}, index=index)
    result = endpoint.simulate(data=data, positions=targets, symbols=["A", "B"])
    assert result.metadata["native_event_backend_resolved"] == "rust"
    assert result.metadata["chronological_profile_v1"]["path"] == path
    assert result.metadata["portfolio_conditional_v1"]["basis"] == "units"
    return result


def _fills(result):
    return [(row.symbol, row.signed_qty, row.price, row.metadata["phase"]) for row in result.fills]


@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_common_mode_and_true_open_basis_are_distinct(path):
    healthy = execute_portfolio(path, COMMON_BAR, COMMON_BAR)
    assert _fills(healthy) == [("A", 10., 100., "OPEN"), ("B", -10., 100., "OPEN")]
    assert list(healthy.positions.iloc[-1]) == [10., -10.]
    assert list(healthy.equity) == [1000., 1000., 1000.]
    assert not healthy.liquidated

    breached = execute_portfolio(path, COMMON_BAR, (199, 199, 40, 100), flatten=True)
    assert breached.liquidated and breached.liquidation_bar == 2
    assert list(breached.positions.iloc[-1]) == [0., 0.]
    assert _fills(breached)[:2] == _fills(healthy)
    assert sorted(_fills(breached)[2:]) == [("A", -10., 100., "OPEN"), ("B", 10., 199., "OPEN")]
    assert not any(row.order_id.startswith("portfolio-target-1-") for row in breached.fills)
    witness = breached.metadata["chronological_liquidation_v1"]
    assert (witness["phase"], witness["actual_closeout_fills"], witness["insolvency_writeoff"]) == ("OPEN", 2, 0.)
    assert witness["pre_liquidation_equity"] == pytest.approx(10.)
    assert witness["maintenance_margin"] == pytest.approx(14.95)
    header = json.loads(breached.metadata["native_forced_closeout_facts_v1"].header_json)
    assert [row[7] for row in header["closeout"]["orders"]] == pytest.approx([1., 1.99])
    assert float(breached.fees.sum()) == pytest.approx(2.99)
    assert float(breached.equity.iloc[-1]) == pytest.approx(7.01)


@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_healthy_open_market_reduces_before_later_breaching_wick(path):
    right = (100, 199, 90, 100)
    reduced = execute_portfolio(path, FLAT_BAR, right, flatten=True)
    assert not reduced.liquidated
    assert sorted(_fills(reduced)[2:]) == [("A", -10., 100., "OPEN"), ("B", 10., 100., "OPEN")]
    assert all(row.order_id.startswith("portfolio-target-1-") for row in reduced.fills[2:])
    assert float(reduced.equity.iloc[-1]) == pytest.approx(1000.)

    held = execute_portfolio(path, FLAT_BAR, right)
    witness = held.metadata["chronological_liquidation_v1"]
    assert held.liquidated and witness["phase"] == "PATH"
    assert witness["segment"] == (0 if path == "OHLC" else 1)


@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_open_reduction_is_invariant_to_a_lower_low_after_the_open(path):
    lower_low = (100, 100, 60, 100)
    flat = execute_portfolio(path, FLAT_BAR, FLAT_BAR, flatten=True, starting_cash=300.)
    reduced = execute_portfolio(path, lower_low, FLAT_BAR, flatten=True, starting_cash=300.)
    assert _fills(flat) == _fills(reduced) == [
        ("A", 10., 100., "OPEN"), ("B", -10., 100., "OPEN"),
        ("A", -10., 100., "OPEN"), ("B", 10., 100., "OPEN"),
    ]
    assert not flat.liquidated and not reduced.liquidated
    assert list(flat.equity) == list(reduced.equity) == [300., 300., 300.]
    assert list(reduced.positions.iloc[-1]) == [0., 0.]

    held = execute_portfolio(path, lower_low, FLAT_BAR, starting_cash=300.)
    assert held.liquidated
    assert held.metadata["chronological_liquidation_v1"]["phase"] == "PATH"


@pytest.mark.parametrize("backend", ("legacy_portfolio", "native_portfolio"))
def test_legacy_portfolio_keeps_independent_wick_stress(backend):
    index, data = _market(COMMON_BAR, COMMON_BAR)
    endpoint = QuantBTEndpoint.portfolio(backend=backend, sizing="unit",
        alloc_per_trade=1000., initial_capital=1000., leverage=10.,
        maintenance_ratio=.005, fee_rate=0., use_funding=False)
    result = endpoint.simulate(data=data, symbols=["A", "B"], positions=pd.DataFrame(
        {"A": [0., 1., 1.], "B": [0., -1., -1.]}, index=index))
    assert list(result.positions.iloc[1]) == [10., -10.]
    assert 1000. + 10. * (40. - 100.) - 10. * (160. - 100.) == -200.
    assert result.liquidated and result.liquidation_bar == 2
    assert result.metadata["liquidation_contract"] == "simultaneous_adverse_ohlc_zero_equity_legacy"
    assert not getattr(result, "fills", ())


@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_sb18_joint_mark_holds_nav_where_independent_stress_would_breach(path):
    shared = (100, 130, 70, 100)
    coherent = execute_portfolio(path, shared, shared, starting_cash=200., units=4.,
                                 maintenance_ratio=.01)
    assert not coherent.liquidated
    assert list(coherent.equity) == [200., 200., 200.]
    assert _fills(coherent) == [("A", 4., 100., "OPEN"), ("B", -4., 100., "OPEN")]

    index, data = _market(shared, shared)
    stress = QuantBTEndpoint.portfolio(backend="native_portfolio", sizing="unit", alloc_per_trade=400.,
                                      initial_capital=200., leverage=10., maintenance_ratio=.01,
                                      use_funding=False, fee_rate=0.)
    result = stress.simulate(data=data, symbols=["A", "B"], positions=pd.DataFrame(
        {"A": [0., 1., 1.], "B": [0., -1., -1.]}, index=index))
    assert result.positions.iloc[1].tolist() == [4., -4.]
    assert 200. + 4. * (70. - 100.) - 4. * (130. - 100.) == -40.
    assert result.liquidated and result.liquidation_bar == 2


@pytest.mark.parametrize("missing", ("joint_mark", "joint_calendar", "isolated"))
def test_conditional_portfolio_refuses_unavailable_joint_risk(missing):
    index, data = _market(COMMON_BAR, COMMON_BAR)
    if missing == "joint_mark":
        data["B"] = data["B"].drop(columns="low")
    elif missing == "joint_calendar":
        data["B"] = data["B"].iloc[:-1]
    profile = ChronologicalOHLCV1(tuple(int(at) - 3_600_000_000_000 for at in index.asi8), "OHLC")
    spec = PortfolioConditionalV1(
        profile, OwnedProtectionV2(.995, .995, adopt_inventory=True, allow_reversal=True), basis="units",
    )
    account = AccountConfig(1000., leverage=10., margin_mode="isolated" if missing == "isolated" else "cross")
    reason = {
        "joint_mark": "chronology missing required OHLC columns.*low",
        "joint_calendar": "exact OHLCV calendar",
        "isolated": "margin_mode|CROSS|cross",
    }[missing]
    with pytest.raises((ValueError, NotImplementedError), match=reason):
        endpoint = QuantBTEndpoint.portfolio(backend="native_event", native_backend="rust",
                                             portfolio_execution=spec, account=account)
        endpoint.simulate(data=data, positions=pd.DataFrame({"A": (4., 4., 4.), "B": (-4., -4., -4.)},
                                                           index=index), symbols=["A", "B"])


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", ["v4", "v5"])
def test_conditional_portfolio_uses_declared_symbol_priority(backend, version):
    from quantbt.core.close_ingress import CloseIngressOHLCV1

    index, data = _market((110,) * 4, (130,) * 4)
    clock = CloseIngressOHLCV1 if version == "v5" else ChronologicalOHLCV1
    profile = clock(tuple(int(at) - 3_600_000_000_000 for at in index.asi8), "OHLC")
    spec = PortfolioConditionalV1(profile, OwnedProtectionV2(.9, .9, adopt_inventory=True, allow_reversal=True))
    reverse = {"B": data["B"], "A": data["A"]}
    targets = pd.DataFrame(1., index=index, columns=["A", "B"])

    def run(market, positions, *, capital=150., **kwargs):
        return QuantBTEndpoint.portfolio(
            symbols=["A", "B"], backend="native_event", native_backend=backend,
            account=AccountConfig(capital, leverage=1.), portfolio_execution=spec, fee_rate=0., use_funding=False,
        ).simulate(data=market, positions=positions, **kwargs)

    assert run(data, targets).equity.iloc[-1] == 160.
    result = run(reverse, targets.loc[:, ["B", "A"]])
    assert result.metadata["portfolio_conditional_v1"]["symbols"] == ["A", "B"]
    assert [(fill.symbol, fill.qty, fill.price) for fill in result.fills] == [("A", 1., 100.)]
    assert result.equity.iloc[-1] == 160.
    assert run(reverse, targets, symbols=["B", "A"]).equity.iloc[-1] == 180.
    assert run(reverse, targets, capital=250.).equity.iloc[-1] == 290.
    with pytest.raises(ValueError, match="same keys"):
        run({"A": data["A"]}, targets)
