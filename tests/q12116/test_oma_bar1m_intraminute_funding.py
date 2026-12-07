"""Literal BAR1M funding before maintenance on the existing native ledger."""

from dataclasses import asdict, replace
import json
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MFundingInputsV1
from quantbt.core.carry import (
    BAR1M_INTRAMINUTE_FUNDING_CAPABILITY,
    BAR1M_MULTI_MINUTE_FUNDING_CAPABILITY,
    CarryEvent,
)
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import BAR1M_FUNDING_CORRECTION_CAPABILITY
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.liquidity_q12109.test_public_depth import place

from .test_oma_bar1m_active_maintenance import (
    C2, C3, END, ENTRY, MANDATE_AT, PRE_RECEIPT, RECEIPT, REDUCTION, SECOND,
    active_request, derivative_bundle, endpoint, maintenance_inputs, risk_points,
)
from .test_oma_bar1m_close_stream import facts
from .test_oma_bar1m_multi_close import C4, MINUTE
from .test_oma_joint_funding_risk import _clock, _clock_events, _rows
from .test_oma_risk_actions import actual_health


ENTITLEMENT, PAYMENT = 800, 801
NEXT_ENTITLEMENT, NEXT_PAYMENT = 802, 803
CORRECTION = 804
ENTITLEMENT_AT = C2 + 23 * SECOND
PAYMENT_AT = MANDATE_AT
SCHEMA = "test.bar1m.funding.v1"


def request():
    target = active_request()
    component = target.financial
    orders = component.order_bundle
    binding, = orders.instruments
    # The literal headroom oracle uses no fees. Ordinary lifecycle is exercised
    # by the unchanged A201/A203 fixtures.
    binding = replace(binding, maker_fees=(), taker_fees=())
    orders = replace(orders, instruments=(binding,), decision_times=(PRE_RECEIPT, RECEIPT + 1))
    return replace(target, financial=replace(component, order_bundle=orders,
                   opening_balances=((0, 1, (200, 0, 0, 0, 0, 0, 0)),)))


def market(*, depth=4, funded=True, entry_after_entitlement=False, payment_received=PAYMENT_AT + 2,
           mark="81", rate="0.002"):
    inputs = maintenance_inputs(depth=depth, first_mark=mark, future_mark=mark, future_high="120")
    active = inputs.active_maintenance
    quotes = tuple(replace(row, event=replace(row.event, price_ticks=82), source_record_id="a204-bid-82")
                   for row in active.executable_quotes)
    mandate = active.maintenance
    funding = None
    if funded:
        at = C2 + 1 if entry_after_entitlement else ENTITLEMENT_AT
        ownership = CarryEvent(ENTITLEMENT, "funding_entitlement", (0, 0, 10), at,
                              at, 18_000, 0, reference="100", received_at=at + 1)
        charge = CarryEvent(PAYMENT, "funding_payment", (ENTITLEMENT,), PAYMENT_AT - 1,
                           PAYMENT_AT, 18_000, 1, rate=rate, received_at=payment_received,
                           causes=(ENTITLEMENT,))
        funding = Bar1MFundingInputsV1(entitlement=ownership, payment=charge)
    account, symbol, order, task, command, lots, _ = mandate.payload
    mandate = replace(mandate, payload=(account, symbol, order, task, command, lots, 82),
                      causes=mandate.causes + ((PAYMENT,) if funded else ()))
    if entry_after_entitlement:
        # OLHC passes 100 after the early entitlement and before the +20s mark.
        bars = [row.to_dict() for row in inputs.execution_minutes.rows]
        bars[0]["payload"]["open"] = "101"
        inputs = replace(inputs, modeled_path="OLHC", execution_minutes=derivative_bundle("a204-late-entry", (bars,)))
    return replace(inputs, active_maintenance=replace(active, maintenance=mandate,
                   executable_quotes=quotes, funding=funding))


class Actor:
    def __init__(self, views=None):
        self.views = [] if views is None else views

    def on_order_event(self, context):
        cash = sum(context.known_balance_count(0, 1, bucket) or 0 for bucket in range(3))
        self.views.append([context.received_at, context.known_position_count(0, 0) or 0, cash])

    def state(self):
        return json.dumps(self.views, separators=(",", ":")).encode("ascii")


def execute(inputs, feedback):
    actor = Actor()
    result = endpoint().simulate(financial_request=request(), market_inputs=inputs,
                                 strategy=actor, feedback_policy=feedback)
    return result, actor.views


def assert_funding(result, lots, amount, *, entitlement_at=ENTITLEMENT_AT):
    source = _clock_events(result)
    assert _clock(source[ENTITLEMENT]) == (entitlement_at, entitlement_at, entitlement_at + 1)
    assert tuple(_clock(source[PAYMENT])[:2]) == (PAYMENT_AT - 1, PAYMENT_AT)
    entitlement, = _rows(result, "carry.entitlements")
    assert (entitlement["entitlement_id"], entitlement["lots"], entitlement["paid"]) == (ENTITLEMENT, lots, True)
    assert _rows(result, "carry.funding_payments") == [
        {"payment_id": PAYMENT, "entitlement": ENTITLEMENT, "amount": amount, "revision": 0},
    ]
    rows = {row[0]: tuple(row[1:3]) for row in result.native.carry_trace.reshape(-1, 9)}
    assert rows[ENTITLEMENT] == rows[PAYMENT] == (C3, C3)
    roots = [row for row in _rows(result, "account.operations") if row.get("channel") == "Funding"]
    if amount:
        operation, = roots
        assert operation["correlation_id"] == PAYMENT
        posting, = [row for row in _rows(result, "account.cash_postings")
                    if row["operation_id"] == operation["operation_id"]]
        assert (posting["economic_at"], posting["available_at"], posting["before_count"], posting["after_count"]) == (
            C3, C3, 200, 198,
        )
    else:
        assert roots == []


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", (0, 4), ids=("no-executable-depth", "four-lot-depth"))
def test_funding_crosses_maintenance_before_ioc_on_same_cursor(feedback, depth):
    control, _ = execute(market(depth=depth, funded=False), feedback)
    assert actual_health(control) == pytest.approx((20, 16.2, 0))
    assert [row["order_id"] for row in fills(control)] == [ENTRY]
    assert _rows(control, "carry.funding_payments") == []

    inputs = market(depth=depth)
    plan = prepare_bar1m_close(request(), inputs, feedback_policy=feedback)
    assert BAR1M_INTRAMINUTE_FUNDING_CAPABILITY in plan.request.handshake.required_capabilities
    result, views = execute(inputs, feedback)
    assert_funding(result, 10, -2)
    position, = _rows(result, "account.terminal_positions")
    cash, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 1]
    if depth:
        opening, reduction = fills(result)
        assert (reduction["order_id"], reduction["fill_price_ticks"], reduction["fill_delta_lots"]) == (REDUCTION, 82, 4)
        assert _clock(opening) == _clock(reduction) == (C3, C3, RECEIPT)
        assert (position["lots"], position["realized_native_count"], cash["available"]) == (6, -72, 126)
        assert actual_health(result) == pytest.approx((24, 9.72, 0))
    else:
        assert [row["order_id"] for row in fills(result)] == [ENTRY]
        assert any(row["reason"] == "NO_TRADABLE_REMAINDER" and row["order_id"] == REDUCTION for row in reports(result))
        assert (position["lots"], cash["available"]) == (10, 198)
        assert actual_health(result) == pytest.approx((16, 16.2, .2))
    assert [row for row in views if row[0] == PRE_RECEIPT] == [[PRE_RECEIPT, 0, 200]]
    assert views[-1] == [RECEIPT + 1, 10 - depth, 198 - 18 * depth]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_private_entry_after_entitlement_cannot_be_charged_at_payment(feedback):
    result, _ = execute(market(entry_after_entitlement=True), feedback)
    assert_funding(result, 0, 0, entitlement_at=C2 + 1)
    assert [row["order_id"] for row in fills(result)] == [ENTRY]
    assert actual_health(result) == pytest.approx((20, 16.2, 0))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_late_funding_receipt_holds_cash_until_its_source_clock(feedback):
    received = RECEIPT + 6
    result, views = execute(market(payment_received=received), feedback)
    assert_funding(result, 10, -2)
    assert _clock(_clock_events(result)[PAYMENT]) == (PAYMENT_AT - 1, PAYMENT_AT, received)
    assert [row for row in views if row[0] == RECEIPT + 1] == [[RECEIPT + 1, 0, 200]]
    assert views[-1] == [received, 6, 126]
    assert all(row["received_at"] == received for row in fills(result))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff,source_receipt", (
    (PAYMENT_AT - 1, PAYMENT_AT + 2), (PRE_RECEIPT, PAYMENT_AT + 2), (RECEIPT + 1, RECEIPT + 6),
), ids=("entitlement-only-admitted", "payment-held", "late-funding-holds-bar"))
def test_intraminute_funding_warm_and_cold_keep_one_posting(feedback, cutoff, source_receipt):
    inputs = market(payment_received=source_receipt)
    expected, expected_views = execute(inputs, feedback)
    plan = prepare_bar1m_close(request(), inputs, feedback_policy=feedback)
    with Bar1MCloseStreamV1(plan, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        assert len(_rows(warm.result(), "carry.funding_payments")) == int(cutoff >= C3)
        checkpoint = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
        assert actor.views == expected_views
    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(plan, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA)
    with cold:
        actor = Actor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        result = cold.result(finalize=True)
        assert_funding(result, 10, -2)
        assert facts(result) == facts(expected)
        assert actor.views == expected_views


def test_due_funding_must_be_a_maintenance_cause():
    inputs = market()
    active = inputs.active_maintenance
    bad = replace(active.maintenance, causes=active.maintenance.causes[:-1])
    with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER"):
        prepare_bar1m_close(request(), replace(inputs, active_maintenance=replace(active, maintenance=bad)),
                            feedback_policy="SEQUENTIAL_FEEDBACK")


def test_sealed_native_minute_cannot_drop_the_funding_payment():
    plan = prepare_bar1m_close(request(), market(), feedback_policy="SEQUENTIAL_FEEDBACK")
    component = plan.request.financial
    bundle = component.carry_bundle
    events = tuple(replace(row, causes=tuple(cause for cause in row.causes if cause != PAYMENT))
                   for row in bundle.events if row.event_id != PAYMENT)
    lowered = replace(plan.request, financial=replace(component, carry_bundle=replace(bundle, events=events)))
    with pytest.raises(ValueError, match="MODELED_BAR_FUNDING_SOURCE"):
        with NativeFinancialStreamSessionV2(lowered, feedback_policy="SEQUENTIAL_FEEDBACK") as stream:
            stream.state()


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_hidden_funding_feedback_does_not_change_prepublication_submission_capacity(feedback):
    requests = {rate: market(depth=0, mark="85", rate=rate) for rate in ("0", "0.002")}

    def can_submit(inputs, maximum_events):
        base = request()
        component = base.financial
        orders = replace(component.order_bundle, maximum_events=maximum_events)
        candidate = replace(base, financial=replace(component, order_bundle=orders))
        plan = prepare_bar1m_close(candidate, inputs, feedback_policy=feedback)
        with NativeFinancialStreamSessionV2(plan.request, feedback_policy=feedback) as owner:
            while (view := owner.advance_orders()) is not None:
                if view.received_at != PRE_RECEIPT:
                    owner.submit_orders(())
                    continue
                assert view.known_balance_count(0, 1, 0) == 200
                try:
                    owner.submit_orders((place(35, 0, price=60, lots=1).command,))
                except ValueError as error:
                    assert "MODELED_BAR_PATH_SUFFIX_PUBLIC_SUBMISSION_CAPACITY" in str(error)
                    return False
                return True
        pytest.fail("The prepublication callback was not delivered")

    found_denial = False
    for maximum_events in range(90, 120):
        zero, debit = (can_submit(inputs, maximum_events) for inputs in requests.values())
        assert zero == debit
        if zero:
            assert found_denial
            break
        found_denial = True
    else:
        pytest.fail("The declared event budget never allowed one staged order")


def two_funded_minutes(*, first_receipt=PAYMENT_AT + 2):
    inputs = market(payment_received=first_receipt)
    active = inputs.active_maintenance
    entitlement = active.funding.entitlement
    payment = active.funding.payment
    following = Bar1MFundingInputsV1(
        entitlement=replace(entitlement, event_id=NEXT_ENTITLEMENT, source_sequence=2,
                           economic_at=entitlement.economic_at + MINUTE, available_at=entitlement.available_at + MINUTE,
                           received_at=entitlement.received_at + MINUTE),
        payment=replace(payment, event_id=NEXT_PAYMENT, source_sequence=3,
                        payload=(NEXT_ENTITLEMENT,), causes=(NEXT_ENTITLEMENT,), rate="0.01",
                        economic_at=payment.economic_at + MINUTE, available_at=payment.available_at + MINUTE,
                        received_at=C4 + 25),
    )
    previous = active.maintenance
    second = replace(previous, event_id=previous.event_id + 1, source_sequence=1,
                     economic_at=previous.economic_at + MINUTE, available_at=previous.available_at + MINUTE,
                     received_at=previous.received_at + MINUTE,
                     payload=(0, 0, REDUCTION + 1, REDUCTION + 1, REDUCTION + 1, 10, 82),
                     causes=tuple(point + 1 for point in previous.causes[:2]) + (NEXT_PAYMENT,))
    return replace(inputs, active_maintenance=replace(active, additional_funding=(following,),
                                                     additional_checks=(second,)))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("first_receipt", (PAYMENT_AT + 2, C4 + 40), ids=("ordered", "overlapping-close"))
def test_funding_tracks_actual_surviving_exposure_and_restores_second_minute(feedback, first_receipt):
    inputs = two_funded_minutes(first_receipt=first_receipt)
    probe_at = C4 + 26
    base = request()
    target = replace(base, financial=replace(base.financial, order_bundle=replace(
        base.financial.order_bundle, decision_times=base.financial.order_bundle.decision_times + (probe_at,),
    )))
    plan = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    assert BAR1M_MULTI_MINUTE_FUNDING_CAPABILITY in plan.request.handshake.required_capabilities
    actor = Actor()
    expected = endpoint().simulate(financial_request=target, market_inputs=inputs, strategy=actor,
                                   feedback_policy=feedback)
    expected_views = actor.views
    assert [
        (row["entitlement_id"], row["lots"], row["paid"])
        for row in _rows(expected, "carry.entitlements")
    ] == [(ENTITLEMENT, 10, True), (NEXT_ENTITLEMENT, 6, True)]
    assert [
        (row["payment_id"], row["amount"])
        for row in _rows(expected, "carry.funding_payments")
    ] == [(PAYMENT, -2), (NEXT_PAYMENT, -6)]
    nodes = _clock_events(expected)
    assert _clock(nodes[PAYMENT]) == (PAYMENT_AT - 1, PAYMENT_AT, first_receipt)
    assert _clock(nodes[NEXT_PAYMENT]) == (PAYMENT_AT + MINUTE - 1, PAYMENT_AT + MINUTE, C4 + 25)
    trace = {row[0]: tuple(row[1:3]) for row in expected.native.carry_trace.reshape(-1, 9)}
    assert trace[ENTITLEMENT] == trace[PAYMENT] == (C3, C3)
    assert trace[NEXT_ENTITLEMENT] == trace[NEXT_PAYMENT] == (C4, C4)
    if first_receipt > probe_at:
        assert [row for row in expected_views if row[0] == probe_at] == [[probe_at, 0, 200]]
        assert expected_views[-1] == [first_receipt, 6, 120]
    else:
        assert expected_views[-1] == [probe_at, 6, 120]
    for cutoff in (PAYMENT_AT + MINUTE - 1, C4 + 19):
        with Bar1MCloseStreamV1(plan, horizon=cutoff) as warm:
            actor = Actor()
            warm.drain(actor)
            assert all(cash != 120 for _, _, cash in actor.views)
            checkpoint = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
            warm.append(END, expected_generation=0)
            warm.drain(actor)
            assert facts(warm.result(finalize=True)) == facts(expected)
            assert actor.views == expected_views
        packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
        cold, caller = Bar1MCloseStreamV1.restore(plan, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA)
        with cold:
            actor = Actor(json.loads(caller))
            cold.append(END, expected_generation=0)
            cold.drain(actor)
            assert facts(cold.result(finalize=True)) == facts(expected)
            assert actor.views == expected_views


def corrected_funding_inputs(*, correct_at=PAYMENT_AT + MINUTE + 1):
    inputs = two_funded_minutes()
    active = inputs.active_maintenance
    payment = active.funding.payment
    correction = CarryEvent(
        CORRECTION, "funding_correction", (PAYMENT,), correct_at, correct_at,
        payment.source_id, 4, received_at=C4 + 40, rate="0.004", revision=1,
        causes=(PAYMENT,),
    )
    return replace(inputs, active_maintenance=replace(active, funding=replace(
        active.funding, corrections=(correction,),
    )))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_funding_correction_keeps_original_fixing_and_posts_once_on_later_seal(feedback):
    inputs = corrected_funding_inputs()
    correction, = inputs.active_maintenance.funding.corrections
    probe_at = C4 + 26
    base = request()
    target = replace(base, financial=replace(base.financial, order_bundle=replace(
        base.financial.order_bundle, decision_times=base.financial.order_bundle.decision_times + (probe_at,),
    )))
    prepared = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    assert BAR1M_FUNDING_CORRECTION_CAPABILITY in prepared.request.handshake.required_capabilities
    actor = Actor()
    result = endpoint().simulate(financial_request=target, market_inputs=inputs, strategy=actor,
                                 feedback_policy=feedback)

    payments = [
        dict(payment_id=PAYMENT, entitlement=ENTITLEMENT, amount=-4, revision=1),
        dict(payment_id=NEXT_PAYMENT, entitlement=NEXT_ENTITLEMENT, amount=-6, revision=0),
    ]
    assert _rows(result, "carry.funding_payments") == payments
    assert [(row["entitlement_id"], row["lots"]) for row in _rows(result, "carry.entitlements")] == [
        (ENTITLEMENT, 10), (NEXT_ENTITLEMENT, 6),
    ]
    assert [(row["order_id"], row["fill_delta_lots"], row["fill_price_ticks"]) for row in fills(result)] == [
        (ENTRY, 10, 100), (REDUCTION, 4, 82),
    ]
    assert _clock(_clock_events(result)[CORRECTION]) == (
        correction.economic_at, correction.available_at, correction.received_at,
    )
    operations = [row for row in _rows(result, "account.operations") if row.get("channel") == "Funding"]
    assert [(row["correlation_id"], row["economic_at"], row["available_at"], row["count"])
            for row in operations] == [(PAYMENT, C3, C3, -2), (NEXT_PAYMENT, C4, C4, -6), (CORRECTION, C4, C4, -2)]
    operation = operations[-1]
    posting, = [row for row in _rows(result, "account.cash_postings")
                if row["operation_id"] == operation["operation_id"]]
    assert (posting["account"], posting["currency"], posting["before_count"], posting["after_count"]) == (
        0, 1, 120, 118,
    )
    assert [row for row in actor.views if row[0] == probe_at] == [[probe_at, 6, 126]]
    assert actor.views[-1] == [correction.received_at, 6, 118]

    for cutoff in (correction.available_at - 1, probe_at):
        with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
            prefix_actor = Actor()
            warm.drain(prefix_actor)
            assert all(cash != 118 for _, _, cash in prefix_actor.views)
            checkpoint = warm.checkpoint(caller_schema=SCHEMA, caller_state=prefix_actor.state())
            warm.append(END, expected_generation=0)
            warm.drain(prefix_actor)
            assert facts(warm.result(finalize=True)) == facts(result)
            assert prefix_actor.views == actor.views
        packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
        cold, caller = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA)
        with cold:
            restored_actor = Actor(json.loads(caller))
            cold.append(END, expected_generation=0)
            cold.drain(restored_actor)
            restored = cold.result(finalize=True)
            assert facts(restored) == facts(result)
            assert _rows(restored, "carry.funding_payments") == payments
            assert restored_actor.views == actor.views


@pytest.mark.parametrize("correct_at,reason", (
    (PAYMENT_AT + 1, "BAR1M_FUNDING_CLOCK"),
    (PAYMENT_AT + MINUTE - 1, "BAR1M_RISK_CAUSAL_ORDER"),
))
def test_funding_correction_refuses_same_minute_or_missing_mandate_dependency(correct_at, reason):
    with pytest.raises(ContractError, match=reason):
        prepare_bar1m_close(request(), corrected_funding_inputs(correct_at=correct_at),
                            feedback_policy="SEQUENTIAL_FEEDBACK")


@pytest.mark.parametrize("changes", ({"revision": 2}, {"payload": (NEXT_PAYMENT,), "causes": (NEXT_PAYMENT,)}))
def test_funding_correction_refuses_wrong_vintage_before_opening_native(changes):
    prepared = prepare_bar1m_close(request(), corrected_funding_inputs(), feedback_policy="SEQUENTIAL_FEEDBACK")
    component = prepared.request.financial
    bundle = component.carry_bundle
    events = tuple(replace(row, **changes) if row.event_id == CORRECTION else row for row in bundle.events)
    malformed = replace(prepared.request, financial=replace(component, carry_bundle=replace(bundle, events=events)))
    with pytest.raises(ValueError, match="MODELED_BAR_FUNDING_SOURCE"):
        with NativeFinancialStreamSessionV2(malformed, feedback_policy="SEQUENTIAL_FEEDBACK") as stream:
            stream.state()


def test_funding_correction_negotiates_capability_before_opening_native(monkeypatch):
    prepared = prepare_bar1m_close(request(), corrected_funding_inputs(), feedback_policy="SEQUENTIAL_FEEDBACK")
    handshake = prepared.request.handshake
    old_descriptor = replace(handshake, required_capabilities=tuple(
        capability for capability in handshake.required_capabilities if capability != BAR1M_FUNDING_CORRECTION_CAPABILITY
    ))
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(
        q121_boundary_descriptor=lambda: asdict(old_descriptor),
    ))
    with pytest.raises(ContractError, match=f"MISSING_NATIVE_CAPABILITY.*{BAR1M_FUNDING_CORRECTION_CAPABILITY}"):
        Bar1MCloseStreamV1(prepared, horizon=C2)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_unfunded_close_inherits_pending_prior_funding_publication(feedback):
    prior_receipt = C4 + 40
    inputs = two_funded_minutes(first_receipt=prior_receipt)
    active = inputs.active_maintenance
    original_quote, = active.executable_quotes
    quote = original_quote.event
    later_quote = replace(
        original_quote, known_at=original_quote.known_at + MINUTE, source_record_id="bid-2-at-72",
        event=replace(quote, event_id=quote.event_id + 1, source_id=quote.source_id + 1,
                      liquidity_id=quote.liquidity_id + 1, economic_at=quote.economic_at + MINUTE,
                      available_at=quote.available_at + MINUTE, received_at=quote.received_at + MINUTE,
                      price_ticks=72, lots=2),
    )
    mandate, = active.additional_checks
    mandate = replace(mandate, causes=mandate.causes[:-1] + (later_quote.event.event_id,),
                      payload=mandate.payload[:-1] + (72,))
    inputs = replace(inputs, active_maintenance=replace(
        active, additional_funding=(), executable_quotes=(original_quote, later_quote),
        additional_checks=(mandate,), point_risk=risk_points(first_mark="81", future_mark="70"),
    ))
    probe_at = C4 + 26
    base = request()
    target = replace(base, financial=replace(base.financial, order_bundle=replace(
        base.financial.order_bundle, decision_times=base.financial.order_bundle.decision_times + (probe_at,),
    )))
    actor = Actor()
    result = endpoint().simulate(financial_request=target, market_inputs=inputs, strategy=actor,
                                 feedback_policy=feedback)
    assert [row for row in actor.views if row[0] == probe_at] == [[probe_at, 0, 200]]
    assert [(row["order_id"], row["fill_delta_lots"], row["received_at"]) for row in fills(result)] == [
        (ENTRY, 10, prior_receipt), (REDUCTION, 4, prior_receipt), (REDUCTION + 1, 2, prior_receipt),
    ]
    assert actor.views[-1] == [prior_receipt, 4, 70]
    plan = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    assert BAR1M_MULTI_MINUTE_FUNDING_CAPABILITY in plan.request.handshake.required_capabilities
    second, = [row for row in plan.request.financial.order_bundle.liquidity_bundle.events
               if row.available_at == C4]
    clock = _clock_events(result)
    assert _clock(clock[second.event_id]) == (C4, C4, second.received_at)
    native_actions = [row for row in clock.values() if row["actor"] == "Exchange"
                      and row["economic_at"] == C4 and row["source_id"] >= 1 << 63]
    assert native_actions and all(row["received_at"] == prior_receipt for row in native_actions)


def test_funding_rejects_a_second_pair_in_the_same_minute_before_execution():
    inputs = two_funded_minutes()
    active = inputs.active_maintenance
    entitlement = active.funding.entitlement
    payment = active.funding.payment
    duplicate_minute = Bar1MFundingInputsV1(
        entitlement=replace(entitlement, event_id=NEXT_ENTITLEMENT, source_sequence=2,
                           economic_at=PAYMENT_AT + 1, available_at=PAYMENT_AT + 1, received_at=PAYMENT_AT + 2),
        payment=replace(payment, event_id=NEXT_PAYMENT, source_sequence=3, payload=(NEXT_ENTITLEMENT,),
                        causes=(NEXT_ENTITLEMENT,), economic_at=PAYMENT_AT + 3, available_at=PAYMENT_AT + 3,
                        received_at=PAYMENT_AT + 4),
    )
    bad = replace(inputs, active_maintenance=replace(active, additional_funding=(duplicate_minute,)))
    with pytest.raises(ContractError, match="BAR1M_FUNDING_CLOCK"):
        prepare_bar1m_close(request(), bad, feedback_policy="SEQUENTIAL_FEEDBACK")


def test_next_maintenance_cannot_cite_the_previous_minute_payment():
    inputs = two_funded_minutes()
    active = inputs.active_maintenance
    check, = active.additional_checks
    bad_check = replace(check, causes=check.causes[:-1] + (PAYMENT,))
    bad = replace(inputs, active_maintenance=replace(active, additional_checks=(bad_check,)))
    with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER"):
        prepare_bar1m_close(request(), bad, feedback_policy="SEQUENTIAL_FEEDBACK")


def test_funding_source_slots_cannot_be_reused_across_minutes():
    inputs = two_funded_minutes()
    active = inputs.active_maintenance
    next_pair, = active.additional_funding
    reused = replace(next_pair, entitlement=replace(
        next_pair.entitlement, source_sequence=active.funding.entitlement.source_sequence))
    bad = replace(inputs, active_maintenance=replace(active, additional_funding=(reused,)))
    with pytest.raises(ContractError, match="BAR1M_FUNDING_SOURCE"):
        prepare_bar1m_close(request(), bad, feedback_policy="SEQUENTIAL_FEEDBACK")


def test_native_funding_cannot_charge_another_minutes_entitlement():
    plan = prepare_bar1m_close(request(), two_funded_minutes(), feedback_policy="SEQUENTIAL_FEEDBACK")
    component = plan.request.financial
    bundle = component.carry_bundle
    events = tuple(replace(row, payload=(ENTITLEMENT,), causes=(ENTITLEMENT,)) if row.event_id == NEXT_PAYMENT else row
                   for row in bundle.events)
    lowered = replace(plan.request, financial=replace(component, carry_bundle=replace(bundle, events=events)))
    with pytest.raises(ValueError, match="MODELED_BAR_FUNDING_SOURCE"):
        with NativeFinancialStreamSessionV2(lowered, feedback_policy="SEQUENTIAL_FEEDBACK") as stream:
            stream.state()
