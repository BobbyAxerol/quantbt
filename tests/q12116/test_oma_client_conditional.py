"""Public strategy conditional registration and exact child-admission tape."""
from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt.adapters.client_conditional import ClientConditionalOrderV1, ClientConditionalOrdersV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.information import InformationKeyV1, InformationRevisionV1, InformationViewV1
from tests.algorithms_q12110.test_q12110_public import (
    balances, commands, fills, opportunity, protection, reports, request, run, task, template,
)
from tests.orders_q12108.test_public_financial_orders import endpoint


KEY = InformationKeyV1(instrument_id="SYNTH", kind="trigger_price", component="price", role="mark",
    unit="price_ticks", source_id="synthetic-mark", basis_ref="synthetic-epoch", max_staleness_ns=20,
    actors=("client",))


def revision(name, price, economic, available, received):
    return InformationRevisionV1(key=KEY, observation_id=name, revision_id=name, revision=0,
        value=Decimal(price), economic_ns=economic, effective_from_ns=economic, effective_to_ns=25,
        known_ns=available, available_ns=available, received_ns=received, observation="synthetic")


def condition(identity, *, activation="touch", expires_at=25):
    order = template(order_id=identity, command_id=identity, task_id=identity, price_ticks=2000, demand_count=1)
    return ClientConditionalOrderV1(key=KEY, order=order, starts_at=1, expires_at=expires_at,
        trigger_ticks=2000, direction="up", activation=activation)


def base_request(*, opportunities=(), decisions=(2, 9, 10, 13), scheduled=()):
    raw = request(task(protection()), opportunities=opportunities, decisions=decisions, commands=scheduled,
                  submit_latency=2, feedback_latency=3)
    binding, = raw.order_bundle.instruments
    return replace(raw, opening_balances=((0, 0, (40000, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(raw.order_bundle, algorithm_bundle=None,
            instruments=(replace(binding, upper_price_ticks=3000),)))


def test_fifteen_dormant_client_conditions_leave_cash_available_while_fifteen_gtcs_hold_cash():
    conditions = tuple(condition(i) for i in range(1, 16))
    view = InformationViewV1((KEY,), (revision("below", 1990, 1, 1, 1),), "oma06-literal-mark")
    dormant = endpoint().simulate(financial_request=base_request(), strategy=ClientConditionalOrdersV1(conditions),
                                  information_view=view)
    assert commands(dormant) == []
    assert balances(dormant)[(0, 0)][:2] == (40000, 0)

    from quantbt.core.order_execution import OrderExecutionScheduledCommand

    placed = tuple(OrderExecutionScheduledCommand(command=entry.order, event_id=1000 + idx,
        source_id=1000 + idx, source_sequence=0, economic_at=1, available_at=1, received_at=1)
        for idx, entry in enumerate(conditions))
    gtc = run(base_request(decisions=(), scheduled=placed))
    assert len([row for row in reports(gtc) if row["report_kind"] == 1]) == 15
    assert fills(gtc) == []
    assert balances(gtc)[(0, 0)][:2] == (10000, 30000)


@pytest.mark.parametrize("later_eligible", [False, True])
def test_mark_2000_cannot_fill_a_limit_2000_child_at_ask_2005(later_eligible):
    view = InformationViewV1((KEY,), (revision("below", 1990, 1, 1, 1),
        revision("cross", 2000, 4, 5, 10)), "oma06-literal-mark")
    market = (opportunity(1, 9, 1, price=2000), opportunity(2, 11, 1, price=2000),
              opportunity(3, 12, 1, price=2005))
    if later_eligible:
        market += (opportunity(4, 14, 1, price=2000),)
    result = endpoint().simulate(financial_request=base_request(opportunities=market),
        strategy=ClientConditionalOrdersV1((condition(10, activation="cross"),)), information_view=view)
    sent, = commands(result)
    assert (sent["requested_at"], sent["price_ticks"], sent["demand_count"]) == (10, 2000, 1)
    accepted, = [row for row in reports(result) if row["report_kind"] == 1]
    assert (accepted["economic_at"], accepted["received_at"]) == (12, 15)
    if later_eligible:
        fill, = fills(result)
        assert (fill["economic_at"], fill["fill_price_ticks"], fill["fill_delta_lots"]) == (14, 2000, 1)
        assert balances(result)[(0, 0)][:2] == (38000, 0)
    else:
        assert fills(result) == []
        assert balances(result)[(0, 0)][:2] == (38000, 2000)


def test_touch_initial_cross_and_expiry_each_keep_their_declared_policy():
    view = InformationViewV1((KEY,), (revision("high", 2001, 1, 1, 2),), "oma06-literal-mark")
    strategy = ClientConditionalOrdersV1((condition(1), condition(2, activation="cross"), condition(3, expires_at=2)))
    result = endpoint().simulate(financial_request=base_request(), strategy=strategy, information_view=view)
    assert [(row["order_id"], row["requested_at"]) for row in commands(result)] == [(1, 2)]
    assert fills(result) == []


@pytest.mark.parametrize("dirty_value", ["0", "1999.5", "9223372036854775808"])
def test_trigger_information_requires_exact_positive_native_price_ticks(dirty_value):
    with pytest.raises(ContractError, match="INVALID_NUMBER"):
        revision("invalid", dirty_value, 1, 1, 1)
