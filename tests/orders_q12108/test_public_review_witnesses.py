"""Independent final-review witnesses, registered before fixing the runtime."""
from dataclasses import replace

import numpy as np

from quantbt.core.financial_replay import FinancialCurrency
from test_public_financial_orders import S, endpoint, fixture_request
from test_public_effective_rules import definition_request


def test_delayed_definition_cancels_at_actual_activation_not_before_order_acceptance():
    request = definition_request()
    definition = replace(request.order_bundle.definition_events[0], economic_at=10*S,
        available_at=20*S, received_at=22*S)
    initial = replace(request.order_bundle.scheduled_commands[0], economic_at=15*S,
        available_at=15*S, received_at=15*S)
    bundle = replace(request.order_bundle, scheduled_commands=(initial,), opportunities=(),
        definition_events=(definition,))
    result = endpoint("orders").simulate(financial_request=replace(request, order_bundle=bundle))
    output = result.native.order_execution
    codes = output.report_codes.reshape(-1, 2)
    times = output.report_times.reshape(-1, 3)
    np.testing.assert_array_equal(times[codes[:, 0] == 7], [[20*S, 20*S, 22*S]])
    np.testing.assert_array_equal(output.definition_times, [0, 0, 10*S, 20*S])
    assert output.original_fill_count == 0
    assert not len(result.native.reservation_resources)
    assert result.nav == 20100


def test_spot_acceptance_reserves_principal_for_possible_split_rounding():
    request = fixture_request(static=True)
    fx = (request.fx[0], replace(request.fx[1], value=1.5))
    binding = replace(request.order_bundle.instruments[0], price_quantum="0.5",
        quantity_quantum="1", lower_price_ticks=1, upper_price_ticks=3)
    initial = request.order_bundle.scheduled_commands[0]
    initial = replace(initial, command=replace(initial.command, price_ticks=3, demand_count=2))
    opportunities = tuple(replace(row, symbol=0, side=1, price_ticks=3, lots=1)
        for row in request.order_bundle.opportunities[:2])
    bundle = replace(request.order_bundle, instruments=(binding,), initial_risk=None,
        scheduled_commands=(initial,), opportunities=opportunities)
    request = replace(request, order_bundle=bundle, currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        instruments=(), marks=(), fx=fx, opening_balances=((0, 0, (3, 0, 0, 0, 0, 0, 0)),))
    result = endpoint("orders").simulate(financial_request=request)
    output = result.native.order_execution
    # Total2 @1.5 rounds3 in aggregate, but two single fills each cost2. The
    # declared conservative split profile must not accept that demand for cash3.
    assert output.rejected_count == 1
    assert "INSUFFICIENT_NATIVE_CURRENCY" in output.report_reasons
    assert output.original_fill_count == 0
    assert not len(result.native.reservation_resources)
    assert result.nav == 3


def test_modeled_match_uses_execution_frontier_not_an_older_opportunity_timestamp():
    request = fixture_request(static=True)
    initial = replace(request.order_bundle.scheduled_commands[0], economic_at=11*S,
        available_at=11*S, received_at=11*S)
    opportunity = replace(request.order_bundle.opportunities[0], economic_at=10*S,
        available_at=12*S, received_at=12*S)
    bundle = replace(request.order_bundle, instruments=request.order_bundle.instruments[:1],
        initial_risk=None, scheduled_commands=(initial,), opportunities=(opportunity,))
    result = endpoint("orders").simulate(financial_request=replace(request, order_bundle=bundle))
    output = result.native.order_execution
    codes, times = output.report_codes.reshape(-1, 2), output.report_times.reshape(-1, 3)
    np.testing.assert_array_equal(times[codes[:, 0] == 3], [[12*S, 12*S, 14*S]])
    assert output.original_fill_count == 1
    assert result.nav == 20000
