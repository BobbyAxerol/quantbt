"""Literal BAR1M funding before maintenance on the existing native ledger."""

from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MFundingInputsV1
from quantbt.core.carry import BAR1M_INTRAMINUTE_FUNDING_CAPABILITY, CarryEvent
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.liquidity_q12109.test_public_depth import place

from .test_oma_bar1m_active_maintenance import (
    C2, C3, END, ENTRY, MANDATE_AT, PRE_RECEIPT, RECEIPT, REDUCTION, SECOND,
    active_request, derivative_bundle, endpoint, maintenance_inputs,
)
from .test_oma_bar1m_close_stream import facts
from .test_oma_joint_funding_risk import _clock, _clock_events, _rows
from .test_oma_risk_actions import actual_health


ENTITLEMENT, PAYMENT = 800, 801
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
