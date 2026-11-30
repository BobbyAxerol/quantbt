"""Actual native fees/definition transitions, not enum or pure-helper proof."""
from dataclasses import replace

import numpy as np
import pytest

from quantbt.core.order_execution import OrderExecutionFee, OrderExecutionScheduledCommand
from quantbt.core.order_execution_rules import (
    OrderExecutionDefinition, OrderExecutionFeeProfile, OrderExecutionFeeSchedule,
    OrderExecutionFeeTier,
)
from test_public_financial_orders import S, endpoint, fixture_request, command


def test_old_order_capability_cannot_silently_ignore_effective_rule_inputs(monkeypatch):
    from dataclasses import asdict
    from types import SimpleNamespace
    import sys
    from quantbt.contracts.compatibility import BoundaryHandshakeV1
    from quantbt.core.financial_replay import (
        MODELED_IMMEDIATE_MATCH_CAPABILITY, MODELED_IMMEDIATE_MATCH_OWNERSHIP_CAPABILITY,
        MODELED_OPPORTUNITY_ELIGIBILITY_CAPABILITY, native_financial_module,
    )

    descriptor = asdict(BoundaryHandshakeV1(required_capabilities=(
        MODELED_IMMEDIATE_MATCH_CAPABILITY, MODELED_OPPORTUNITY_ELIGIBILITY_CAPABILITY,
        MODELED_IMMEDIATE_MATCH_OWNERSHIP_CAPABILITY)))
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(
        q121_boundary_descriptor=lambda: descriptor,
        run_financial_account_v1=lambda *_: pytest.fail("must reject before execution"),
        ORDER_EXECUTION_SCHEMA_VERSION=1, FINANCIAL_RISK_SCHEMA_VERSION=1))
    with pytest.raises(RuntimeError, match="effective order-rule schema"):
        native_financial_module(fee_request())


def fee(rate):
    return (OrderExecutionFee(currency=0, basis="quote_notional", rate=rate, minimum_count=0),)


def fee_profile():
    return OrderExecutionFeeProfile(account=0, currency=0, opening_volume_count=0, schedules=(
        OrderExecutionFeeSchedule(revision=1, effective_at=0, available_at=0, tiers=(
            OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=(), taker_fees=fee("0.01")),
            OrderExecutionFeeTier(minimum_committed_count=30000, maker_fees=fee("-0.001"), taker_fees=fee("0.005")))),
        OrderExecutionFeeSchedule(revision=2, effective_at=15*S, available_at=17*S, tiers=(
            OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=fee("-0.001"), taker_fees=fee("0.002")),)),
    ))


def fee_request(retention="audit"):
    request = fixture_request(static=True, retention=retention)
    opportunities = tuple(replace(row, symbol=0, side=1, role=role)
        for row, role in zip(request.order_bundle.opportunities[:3], ("taker", "maker", "taker"), strict=True))
    bundle = replace(request.order_bundle, instruments=request.order_bundle.instruments[:1],
        opportunities=opportunities, initial_risk=None, fee_profiles=(fee_profile(),))
    return replace(request, order_bundle=bundle)


@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_actual_tier_crossing_uses_only_committed_volume_and_both_schedule_clocks(retention):
    result = endpoint("orders", retention).simulate(financial_request=fee_request(retention))
    output = result.native.order_execution
    assert output.original_fill_count == 3
    assert output.fee_volume_keys.tolist() == [0, 0]
    assert output.fee_volume_counts.tolist() == [55000]
    assert result.nav == pytest.approx(19997.10, abs=1e-8)
    if retention == "audit":
        assert output.report_fee_counts.tolist() == [300, -20, 10]
    else:
        assert output.report_fee_counts is None


def test_fok_one_lot_short_never_earns_tier_credit_or_posts_a_fee():
    request = fee_request()
    row = request.order_bundle.scheduled_commands[0]
    opportunity = replace(request.order_bundle.opportunities[0], economic_at=0,
        available_at=0, received_at=0, lots=999)
    bundle = replace(request.order_bundle, opportunities=(opportunity,),
        scheduled_commands=(replace(row, command=replace(row.command, tif="fok")),))
    result = endpoint("orders").simulate(financial_request=replace(request, order_bundle=bundle))
    output = result.native.order_execution
    assert output.original_fill_count == 0 and output.fee_volume_counts.tolist() == [0]
    assert result.nav == 20000
    assert not len(result.native.reservation_resources)


def definition_request(*, changed=False):
    request = fixture_request(static=True)
    binding = request.order_bundle.instruments[0]
    row = request.order_bundle.scheduled_commands[0]
    # A passive canonical price99.99 is deliberately off the new .05 tick.
    initial = replace(row, command=replace(row.command, price_ticks=9999))
    definition = OrderExecutionDefinition(event_id=50, source_id=500, source_sequence=0,
        economic_at=15*S, available_at=15*S, received_at=17*S,
        binding=replace(binding, definition_revision=2), display_alias="RENAMED",
        price_tick_multiple=5 if not changed else 10)
    bad = OrderExecutionScheduledCommand(command=replace(command(20, 20), price_ticks=9999),
        event_id=60, source_id=600, source_sequence=0, economic_at=18*S,
        available_at=18*S, received_at=18*S)
    good = replace(bad, event_id=61, source_id=601, command=command(21, 21))
    quote = replace(request.order_bundle.opportunities[-1], symbol=0, side=1, lots=300)
    bundle = replace(request.order_bundle, instruments=(binding,), initial_risk=None,
        scheduled_commands=(initial, bad, good), opportunities=(quote,), definition_events=(definition,))
    return replace(request, order_bundle=bundle,
        opening_balances=request.opening_balances + ((0, 1, (100, 0, 0, 0, 0, 0, 0)),))


def test_tick_change_cancels_working_demand_without_reinterpreting_prices_or_duplicating_inventory():
    result = endpoint("orders").simulate(financial_request=definition_request())
    output = result.native.order_execution
    assert output.original_fill_count == 1 and output.rejected_count == 1
    assert output.definition_keys.tolist() == [0, 0]
    assert output.definition_ids.tolist() == [1, 2]
    assert output.definition_tick_multiples.tolist() == [1, 5]
    assert output.definition_aliases == ["symbol:0", "RENAMED"]
    ids, codes = output.report_ids.reshape(-1, 6), output.report_codes.reshape(-1, 2)
    canceled = [i for i, code in zip(ids, codes, strict=True) if int(i[1]) == 10 and code[0] == 7]
    assert len(canceled) == 1
    assert "DEFINITION_CHANGED_CANCEL_ALL" in output.report_reasons
    assert "PRICE_TICK_GRID" in output.report_reasons
    # Initial BASE1 survives; only new order21 adds BASE3, not another alias row.
    balances = dict(zip(map(tuple, result.native.balance_keys.reshape(-1, 2)),
        result.native.balance_counts.reshape(-1, 7), strict=True))
    assert balances[(0, 1)][0] == 400
    assert result.nav == 20100
    report_definitions = dict(map(tuple, output.report_definitions.reshape(-1, 2)))
    assert all(report_definitions[i[0]] == (1 if i[1] == 10 else 2)
        for i in ids if i[0] in report_definitions)
    fills = output.report_fill_price_ticks[output.report_fill_price_valid]
    np.testing.assert_array_equal(fills, [10000])  # Still100.00, not500.00.


def test_definition_update_cannot_rebase_canonical_price_encoding_silently():
    request = definition_request()
    definition = request.order_bundle.definition_events[0]
    bad = replace(definition, binding=replace(definition.binding, price_quantum="0.05"))
    with pytest.raises(ValueError, match="canonical price/quantity encoding"):
        endpoint("orders").simulate(financial_request=replace(request,
            order_bundle=replace(request.order_bundle, definition_events=(bad,))))


def test_unfunded_fee_increase_cancels_at_match_without_ghost_fill_or_volume_credit():
    request = fee_request()
    first = OrderExecutionFeeSchedule(revision=1, effective_at=0, available_at=0,
        tiers=(OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=(), taker_fees=()),))
    later = replace(first, revision=2, effective_at=S, available_at=S,
        tiers=(OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=(), taker_fees=fee("0.1")),))
    profile = replace(fee_profile(), schedules=(first, later))
    row = request.order_bundle.scheduled_commands[0]
    bundle = replace(request.order_bundle, fee_profiles=(profile,),
        scheduled_commands=(replace(row, command=replace(row.command, demand_count=100)),),
        opportunities=(replace(request.order_bundle.opportunities[0], lots=100),))
    result = endpoint("orders").simulate(financial_request=replace(request, order_bundle=bundle,
        opening_balances=((0, 0, (10000, 0, 0, 0, 0, 0, 0)),)))
    output = result.native.order_execution
    assert output.original_fill_count == 0 and output.fee_volume_counts.tolist() == [0]
    assert "INSUFFICIENT_NATIVE_CURRENCY" in output.report_reasons
    assert result.nav == 100
    assert not len(result.native.reservation_resources)


def test_unseen_fee_schedule_suffix_cannot_change_earlier_cash_knowledge_or_orders():
    class Entry:
        def __init__(self):
            self.views = []
        def on_order_event(self, context):
            self.views.append((context.received_at, context.known_balance_count(0, 0),
                context.known_balance_count(0, 1)))
            if len(self.views) == 1:
                context.submit(command(10, 10))
    original = fee_request()
    bundle = replace(original.order_bundle, scheduled_commands=(), decision_times=(0, 11*S, 20*S))
    original = replace(original, order_bundle=bundle)
    profile = fee_profile()
    changed_schedule = replace(profile.schedules[1], tiers=(
        replace(profile.schedules[1].tiers[0], taker_fees=fee("0.003")),))
    changed_profile = replace(profile, schedules=(profile.schedules[0], changed_schedule))
    mutation = replace(original, order_bundle=replace(bundle, fee_profiles=(changed_profile,)))
    a, b = Entry(), Entry()
    first = endpoint().simulate(financial_request=original, strategy=a)
    second = endpoint().simulate(financial_request=mutation, strategy=b)
    assert [v for v in a.views if v[0] <= 20*S] == [v for v in b.views if v[0] <= 20*S]
    assert first.nav == pytest.approx(19997.10, abs=1e-8)
    assert second.nav == pytest.approx(19997.05, abs=1e-8)


def test_fee_profile_for_an_unused_quote_unit_cannot_be_silently_ignored():
    request = fee_request()
    wrong = replace(request.order_bundle.fee_profiles[0], currency=1)
    with pytest.raises(ValueError, match="scope has no quote/settlement binding"):
        endpoint("orders").simulate(financial_request=replace(request,
            order_bundle=replace(request.order_bundle, fee_profiles=(wrong,))))


def test_future_definition_cannot_change_internal_financial_or_order_prefix():
    a = endpoint("orders").simulate(financial_request=replace(definition_request(), as_of=14*S))
    b = endpoint("orders").simulate(financial_request=replace(definition_request(changed=True), as_of=14*S))
    for name in ("balance_keys", "balance_counts", "position_lots", "reservation_resources"):
        np.testing.assert_array_equal(getattr(a.native, name), getattr(b.native, name))
    for name in ("order_quantities", "report_ids", "report_times", "definition_ids", "definition_tick_multiples"):
        np.testing.assert_array_equal(getattr(a.native.order_execution, name), getattr(b.native.order_execution, name))
    assert a.native.order_execution.definition_ids.tolist() == [1]
    assert a.native.order_execution.original_fill_count == 0
