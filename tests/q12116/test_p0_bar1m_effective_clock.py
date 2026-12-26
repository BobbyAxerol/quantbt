"""A contiguous data layer need not make each selected bar effective at its close."""

from dataclasses import replace

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, Actor, endpoint, market_inputs, spot_request


def _covered_source(*, parent, delay):
    opening, close = (START, START + C2) if parent else (START + C2, START + C3)
    role = "strategy_information" if parent else "execution_observation"
    prior = row("prior", opening - MINUTE, opening, close + delay, volume="0", clock_role=role)
    current = row("current", opening, close, close + delay + 1, price="101", volume="3", clock_role=role)
    current["effective_from_ns"] = close + delay
    return bundle("covered", ([prior, current],), assets=None if parent else ASSETS)


def _refused_before_native(inputs, feedback, code, monkeypatch, request=None):
    actor = Actor()

    def unexpected(*args, **kwargs):
        pytest.fail("invalid effective interval reached native")

    monkeypatch.setattr("quantbt.backends.financial_order_adapter.native_financial_module", unexpected)
    with pytest.raises(ContractError, match=code):
        endpoint().simulate(financial_request=spot_request() if request is None else request, market_inputs=inputs,
                            strategy=actor, feedback_policy=feedback)
    assert not actor.trace


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,arrival", [(None, None), ("OHLC", None), ("OLHC", "equal_thirds_v1")])
@pytest.mark.parametrize("delay", [1, 21])
def test_execution_effective_after_close_cannot_use_preceding_coverage(feedback, path, arrival, delay, monkeypatch):
    inputs = replace(market_inputs(), modeled_path=path, modeled_arrival_policy=arrival,
                     execution_minutes=_covered_source(parent=False, delay=delay))
    _refused_before_native(inputs, feedback, "BAR1M_CLOSE_NOT_EFFECTIVE", monkeypatch)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_parent_must_be_effective_on_receipt(feedback, monkeypatch):
    inputs = replace(market_inputs(), parent_source=_covered_source(parent=True, delay=1))
    _refused_before_native(inputs, feedback, "BAR1M_PARENT_RECEIPT", monkeypatch)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("delay", [0, 1])
def test_exact_effective_boundary_admits_delayed_parent_and_on_time_trade(feedback, delay):
    inputs = replace(market_inputs(), parent_source=_covered_source(parent=True, delay=delay),
                     parent_receipt_ns=START + C2 + delay, execution_minutes=_covered_source(parent=False, delay=0))
    prepared = prepare_bar1m_close(spot_request(), inputs, feedback_policy=feedback)
    orders = prepared.request.financial.order_bundle
    assert C2 + delay in orders.decision_times
    event = orders.liquidity_bundle.events[-1]
    assert (event.economic_at, event.received_at) == (C3, C3 + 20)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_second_bar_cannot_inherit_validity_of_first_bar(feedback, path, monkeypatch):
    from quantbt.contracts.data import DataIntervalV1
    from tests.q12116.test_oma_bar1m_multi_close import C4, financial_request

    first = row("first", START + C2, START + C3, START + C4 + 1, price="101", volume="3")
    second = row("second", START + C3, START + C4, START + C4 + 2, price="101", volume="4")
    second["effective_from_ns"] = START + C4 + 1
    inputs = replace(market_inputs(), modeled_path=path, execution_interval=DataIntervalV1(START + C2, START + C4),
                     execution_minutes=bundle("two", ([first, second],), assets=ASSETS))
    _refused_before_native(inputs, feedback, "BAR1M_CLOSE_NOT_EFFECTIVE", monkeypatch, financial_request())
