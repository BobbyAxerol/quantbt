"""Public strategy conditional registration and exact child-admission tape."""
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from types import SimpleNamespace

import pytest

from quantbt.adapters.client_conditional import ClientConditionalOrderV1, ClientConditionalOrdersV1
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.contracts.information import InformationKeyV1, InformationRevisionV1, InformationViewV1
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution_rules import OrderExecutionDefinition
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import (
    balances, commands, fills, opportunity, protection, reports, request, run, scheduled, task, template,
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


@pytest.mark.parametrize("conflict", (False, True))
def test_conditional_retransmission_before_ack_retains_one_command_and_reservation(conflict):
    pending = condition(10, activation="cross")
    view = InformationViewV1((KEY,), (revision("below", 1990, 1, 1, 1),
        revision("cross", 2000, 4, 5, 10)), "oma06-retransmission-mark")

    class Retransmit(ClientConditionalOrdersV1):
        def on_order_event(self, context):
            if context.received_at == 13:
                assert context.known_balance_count(0, 0) == 40000
                assert context.observations.received_report_ids.size == 0
                order = replace(pending.order, price_ticks=1999) if conflict else pending.order
                assert context.submit(order) is None
                return None
            return super().on_order_event(context)

    strategy = Retransmit((pending,))
    market = (opportunity(1, 14, 1, price=2000),)
    if conflict:
        with pytest.raises(ValueError, match="DuplicateConflict") as caught:
            endpoint().simulate(financial_request=base_request(opportunities=market), strategy=strategy,
                                information_view=view)
        result = SimpleNamespace(native=caught.value.quantbt_financial_partial)
        assert fills(result) == []
        assert balances(result)[(0, 0)][:2] == (38000, 2000)
    else:
        result = endpoint().simulate(financial_request=base_request(opportunities=market), strategy=strategy,
                                     information_view=view)
        fill, = fills(result)
        assert (fill["economic_at"], fill["fill_delta_lots"]) == (14, 1)
        assert balances(result)[(0, 0)][:2] == (38000, 0)
    submitted, = commands(result)
    accepted, = [row for row in reports(result) if row["report_kind"] == 1]
    assert (submitted["order_id"], submitted["requested_at"], submitted["price_ticks"]) == (10, 10, 2000)
    assert (accepted["economic_at"], accepted["received_at"]) == (12, 15)


@pytest.mark.parametrize("restriction", (None, "cash", "band"))
def test_activation_rechecks_cash_and_price_band_at_child_arrival(restriction):
    intent = condition(10, activation="cross")
    intent = replace(intent, order=replace(intent.order, price_ticks=1000, demand_count=25))
    view = InformationViewV1((KEY,), (revision("below", 1990, 1, 1, 1),
        revision("cross", 2000, 4, 5, 10)), "oma06-activation-guard-mark")
    prior = ()
    if restriction == "cash":
        ordinary = template(order_id=30, command_id=30, task_id=30, price_ticks=800, demand_count=20)
        prior = (scheduled(ordinary, 2),)
    elif restriction == "band":
        ordinary = replace(intent.order, order_id=30, command_id=30, task_id=30)
        prior = (scheduled(ordinary, 13),)
    quote = opportunity(1, 14, 25, price=999 if restriction == "band" else 1000)
    raw = base_request(opportunities=(quote,), scheduled=prior)
    if restriction == "band":
        binding, = raw.order_bundle.instruments
        definition = OrderExecutionDefinition(event_id=60, source_id=601, source_sequence=0,
            economic_at=11, available_at=11, received_at=16,
            binding=replace(binding, definition_revision=2, upper_price_ticks=999), display_alias="X",
            price_tick_multiple=1)
        raw = replace(raw, order_bundle=replace(raw.order_bundle, definition_events=(definition,)))
    result = endpoint().simulate(financial_request=raw,
        strategy=ClientConditionalOrdersV1((intent,)), information_view=view)
    sent, = [row for row in commands(result) if row["order_id"] == 10]
    assert (sent["requested_at"], sent["demand_count"], sent["price_ticks"]) == (10, 25, 1000)
    if restriction is None:
        fill, = fills(result)
        assert (fill["economic_at"], fill["fill_delta_lots"], fill["fill_price_ticks"]) == (14, 25, 1000)
        assert balances(result)[(0, 0)][:2] == (15000, 0)
    else:
        rejected, = [row for row in reports(result) if row["order_id"] == 10 and row["report_kind"] == 2]
        assert (rejected["economic_at"], rejected["received_at"]) == (12, 15)
        assert rejected["reason"] == ("INSUFFICIENT_NATIVE_CURRENCY" if restriction == "cash" else "PRICE_BAND")
        assert fills(result) == []
        assert balances(result)[(0, 0)][:2] == ((24000, 16000) if restriction == "cash" else (40000, 0))
        if restriction == "band":
            other, = [row for row in reports(result) if row["order_id"] == 30 and row["report_kind"] == 2]
            assert other["reason"] == "PRICE_BAND"


@pytest.mark.parametrize("suffix_ask", (2000, 2005))
def test_hourly_ready_clock_places_conditional_child_inside_declared_minute_suffix(suffix_ask):
    minute = 60_000_000_000
    opening = 60 * minute
    ready = opening + 200_000_000
    arrival = opening + 300_000_000
    suffix = opening + 400_000_000
    cutoff = opening + minute
    key = replace(KEY, max_staleness_ns=minute)
    mark = InformationRevisionV1(key=key, observation_id="hourly-mark", revision_id="hourly-mark",
        revision=0, value=Decimal(2000), economic_ns=opening, effective_from_ns=opening,
        effective_to_ns=cutoff, known_ns=ready, available_ns=ready, received_ns=ready,
        observation="synthetic")
    view = InformationViewV1((key,), (mark,), "oma06-hourly-literal-mark")
    intent = replace(condition(10), key=key, starts_at=opening, expires_at=cutoff)
    market = (opportunity(1, opening, 1, price=2000), opportunity(2, arrival - 1, 1, price=2000),
              opportunity(3, arrival, 1, price=2005), opportunity(4, suffix, 1, price=suffix_ask))
    raw = base_request(opportunities=market, decisions=(opening, ready))
    bundle = replace(raw.order_bundle, profile=replace(raw.order_bundle.profile, submit_latency_ns=100_000_000))
    raw = replace(raw, as_of=cutoff, order_bundle=bundle,
                  fx=tuple(replace(price, maximum_age_ns=cutoff) for price in raw.fx))
    result = endpoint().simulate(financial_request=raw, information_view=view, feedback_policy="SEALED_BATCH_FEEDBACK",
                                 strategy=ClientConditionalOrdersV1((intent,)))
    sent, = commands(result)
    accepted, = [row for row in reports(result) if row["report_kind"] == 1]
    assert (sent["requested_at"], sent["price_ticks"], accepted["economic_at"]) == (ready, 2000, arrival)
    if suffix_ask == 2000:
        fill, = fills(result)
        assert (fill["economic_at"], fill["received_at"], fill["fill_price_ticks"]) == (suffix, suffix + 3, 2000)
    else:
        assert fills(result) == []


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


def advance(owner, strategy, view):
    while (observation := owner.advance_orders()) is not None:
        received = view.bind_client(received_at_ns=observation.received_at,
            decision_id=observation.decision_id, event_id=observation.event_id)
        context = FinancialOrderContext(observation, 8, _information=received)
        owner.submit_orders(strategy.on_order_event(context))


def test_client_trigger_checkpoint_keeps_inflight_child_identity_through_append_and_resume():
    view = InformationViewV1((KEY,), (revision("below", 1990, 1, 1, 1),
        revision("cross", 2000, 4, 5, 10)), "oma06-literal-mark")
    conditions = (condition(10, activation="cross"),)
    initial = replace(base_request(decisions=(2, 9, 10)), as_of=11, carry_bundle=CarryBundle(()))
    later = replace(base_request(opportunities=(opportunity(1, 14, 1, price=2000),)), carry_bundle=CarryBundle(()))
    root = FinancialExecutionRequestV1(financial=audited(initial))
    full = FinancialExecutionRequestV1(financial=audited(later))
    strategy = ClientConditionalOrdersV1(conditions)
    with NativeFinancialStreamSessionV2(root) as owner:
        advance(owner, strategy, view)
        payload = strategy.checkpoint()
        saved = owner.checkpoint(caller_schema=strategy.caller_schema, caller_state=payload)
    with pytest.raises(ValueError, match="conditional checkpoint plan mismatch"):
        ClientConditionalOrdersV1.restore((condition(10, activation="touch"),), payload)

    owner, caller = NativeFinancialStreamSessionV2.restore(root, saved, expected_sha256=sha256(saved).hexdigest(),
        caller_schema=ClientConditionalOrdersV1.caller_schema)
    with owner:
        restored = ClientConditionalOrdersV1.restore(conditions, caller)
        assert restored.checkpoint() == payload
        owner.append(full, expected_generation=0)
        advance(owner, restored, view)
        result = owner.result(finalize=True)
        suffix = owner.continuation_work()["physical_suffix"]
        assert suffix.original_nonzero_fills == 1 and suffix.callback_submissions == 0
    sent, = commands(result)
    assert (sent["order_id"], sent["requested_at"]) == (10, 10)
    fill, = fills(result)
    assert (fill["economic_at"], fill["fill_price_ticks"], fill["fill_delta_lots"]) == (14, 2000, 1)
