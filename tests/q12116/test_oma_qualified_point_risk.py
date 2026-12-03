"""Qualified A200 point marks and FX on the existing native risk and ledger."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.contracts.data import DataIntervalV1
from quantbt.contracts.point_risk import PointRiskMarketInputsV1, PointRiskSourceBindingV1
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.risk import MarginParameters
from quantbt.planning.point_risk import prepare_point_risk
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row
from tests.q12116.test_modeled_immediate_match_frontier import _event, _quote
from tests.q12116.test_oma_joint_funding_risk import _clock, _clock_events, _rows
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_actions import actual_health
from tests.q12116.test_physical_action_durable_receipts import _advance


MARK_EVENT, FX_EVENT = 400, 500
MARK_SOURCE, FX_SOURCE = 10_400, 10_500
FIRST_REVISION = 2
FIRST_MARK, FIRST_FX = "81", "2"
ENTITLEMENT, PAYMENT, CHECK, REDUCTION = 601, 602, 603, 604
PAYMENT_AT = MINUTE + 10
FILL_AT, FILL_RECEIPT = MINUTE + 12, MINUTE + 15
HORIZON = 2 * MINUTE + 15
COMMITTED_RISK = "financial_stream_committed_risk_report_v1"
CALLER_SCHEMA = "quantbt.test.oma.point-risk.v1"
CALLER_STATE = b"point-risk-before-reduction-report"


def endpoint():
    return QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1",
    )


def point_rows(kind, role, unit, prices, *, available_delay, receipt_delay):
    rows = []
    for sequence, price in enumerate(prices):
        at = START + (sequence + 1) * MINUTE
        point = row(kind, 0, at, at + MINUTE, index=sequence, price=price, kind=kind, role=role,
                    unit=unit, clock_role="financial_assessment")
        point.update(known_ns=at + 1, available_ns=at + available_delay, received_ns=at + receipt_delay)
        rows.append(point)
    return rows


def point_inputs(*, future_mark=FIRST_MARK, future_fx=FIRST_FX, mark_gap=False, wrong_role=False,
                 missing_receipt=False, underqualified=False):
    mark_values = (FIRST_MARK,) if mark_gap else (FIRST_MARK, future_mark)
    mark = point_rows("mark", "trade_price" if wrong_role else "mark_price", "quote_per_base", mark_values,
                      available_delay=2, receipt_delay=6)
    fx = point_rows("fx", "conversion", "report_per_quote", (FIRST_FX, future_fx),
                    available_delay=3, receipt_delay=8)
    if mark_gap:
        # The layer can carry the first point, but lacks a new minute mark.
        mark[0]["effective_to_ns"] = START + 3 * MINUTE
    if missing_receipt:
        mark[0].pop("received_ns")
    qualified = DataIntervalV1(START + MINUTE, START + 2 * MINUTE) if underqualified else None
    source = bundle("a200-point-risk", (mark, fx), requested=qualified)
    mark_requirement, fx_requirement = source.request.requirements
    return PointRiskMarketInputsV1(
        source=source,
        clock_origin_ns=START,
        risk_interval=DataIntervalV1(START + MINUTE, START + 3 * MINUTE),
        bindings=(
            PointRiskSourceBindingV1(requirement=mark_requirement, native_id=0, source_id=MARK_SOURCE,
                                     first_event_id=MARK_EVENT, first_revision=FIRST_REVISION),
            PointRiskSourceBindingV1(requirement=fx_requirement, native_id=1, source_id=FX_SOURCE,
                                     first_event_id=FX_EVENT, first_revision=FIRST_REVISION),
        ),
    )


def point_request(horizon=HORIZON, *, funded=True):
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
    market = (_quote(1, FILL_AT, -1, 4, 82),) if horizon >= FILL_AT else ()
    base = gross((), market, opening_lots=10, horizon=HORIZON, fees=(fee,)).financial
    orders = base.order_bundle
    risk = orders.initial_risk
    profile, = risk.profiles
    opening_risk = replace(risk, profiles=(replace(profile, margin=MarginParameters(.2, .01)),))
    events = ()
    if funded:
        events = (
            _event(ENTITLEMENT, MINUTE + 9, "funding_entitlement", (0, 0, 10), reference="100"),
            _event(PAYMENT, PAYMENT_AT, "funding_payment", (ENTITLEMENT,), rate="0.002",
                   received=PAYMENT_AT + 4, causes=(ENTITLEMENT,)),
        )
    events += (maintenance_check(
        event_id=CHECK, source_id=1_000_603, source_sequence=0, at=PAYMENT_AT,
        account=0, symbol=0, order_id=REDUCTION, task_id=REDUCTION, command_id=REDUCTION,
        maximum_lots=10, limit_ticks=82, causes=(PAYMENT,) if funded else (),
    ),)
    component = replace(
        base, as_of=horizon,
        opening_balances=((0, 1, (200, 0, 0, 0, 0, 0, 0)),),
        risk_request=replace(opening_risk, frame=replace(opening_risk.frame, as_of=horizon)),
        order_bundle=replace(orders, initial_risk=opening_risk),
        carry_bundle=replace(base.carry_bundle, events=tuple(event for event in events if event.available_at <= horizon)),
    )
    return FinancialExecutionRequestV1(financial=component)


def expected_points(*, future_mark=FIRST_MARK, future_fx=FIRST_FX):
    """Literal owner inputs, without invoking the point-source planner."""
    output = []
    for sequence, at in enumerate((MINUTE, 2 * MINUTE)):
        output.extend((
            CarryEvent(MARK_EVENT + sequence, "mark", (0, MINUTE - 1), at, at + 2, MARK_SOURCE, sequence,
                       reference=(FIRST_MARK, future_mark)[sequence], received_at=at + 6,
                       revision=FIRST_REVISION + sequence),
            CarryEvent(FX_EVENT + sequence, "fx", (1, MINUTE - 1), at, at + 3, FX_SOURCE, sequence,
                       reference=(FIRST_FX, future_fx)[sequence], received_at=at + 8,
                       revision=FIRST_REVISION + sequence),
        ))
    return tuple(output)


def independent_request(request):
    component = request.financial
    base = component.carry_bundle
    events = (*base.events, *(event for event in expected_points() if event.available_at <= component.as_of))
    explicit = FinancialExecutionRequestV1(financial=replace(
        component, carry_bundle=replace(base, events=tuple(sorted(events, key=lambda event: event.available_at))),
    ))
    return replace(explicit, handshake=replace(
        explicit.handshake, required_capabilities=tuple(sorted({*explicit.handshake.required_capabilities, COMMITTED_RISK})),
    ))


def financial_facts(result):
    pages = ("account.operations", "account.terminal_balances", "account.terminal_positions",
             "account.fees", "carry.funding_payments")
    return (fills(result), reports(result), tuple(_rows(result, page) for page in pages),
            result.native.risk_summary()["actual"])


def test_qualified_points_use_same_ledger_as_independent_native_carry():
    request, inputs = point_request(), point_inputs()
    prepared = prepare_point_risk(request, inputs)
    manual_request = independent_request(request)
    assert {event.event_id: event for event in prepared.request.financial.carry_bundle.events} == {
        event.event_id: event for event in manual_request.financial.carry_bundle.events
    }
    assert COMMITTED_RISK in prepared.request.handshake.required_capabilities

    projected = endpoint().simulate(financial_request=request, market_inputs=inputs)
    explicit = endpoint().simulate(financial_request=manual_request)
    assert financial_facts(projected) == financial_facts(explicit)
    assert projected.metadata["point_risk_v1"] == prepared.metadata()["point_risk_v1"]
    assert projected.metadata["execution_plan"]["plan_fingerprint"] == prepared.plan.plan_fingerprint
    assert projected.metadata["point_risk_v1"]["source_rows_sha256"] == sha256(inputs.source.rows_bytes).hexdigest()
    actual_clocks = _clock_events(projected)
    for event in expected_points():
        assert _clock(actual_clocks[event.event_id]) == (event.economic_at, event.available_at, event.received_at)
    assert projected.native.risk_summary()["actual_price_basis"] == "committed_carry_prices_v2"
    assert actual_health(projected) == pytest.approx((20, 9.72, 0))

    fill, = fills(projected)
    assert (fill["order_id"], fill["fill_price_ticks"], fill["fill_delta_lots"]) == (REDUCTION, 82, 4)
    assert _clock(fill) == (FILL_AT, FILL_AT, FILL_RECEIPT)
    position, = _rows(projected, "account.terminal_positions")
    cash, = [row for row in _rows(projected, "account.terminal_balances") if row["currency"] == 1]
    assert (position["lots"], position["realized_native_count"], cash["available"], cash["reserved"]) == (6, -72, 124, 0)
    assert [row["count"] for row in _rows(projected, "account.fees")] == [2]
    assert [row["amount"] for row in _rows(projected, "carry.funding_payments")] == [-2]


def test_future_point_values_change_the_plan_and_final_valuation_only():
    prefixes = []
    finals = []
    for inputs in (point_inputs(), point_inputs(future_mark="95", future_fx="3")):
        prefix_request = point_request(MINUTE + 20)
        prefix = endpoint().simulate(financial_request=prefix_request, market_inputs=inputs)
        final = endpoint().simulate(financial_request=point_request(), market_inputs=inputs)
        prefixes.append((financial_facts(prefix), _clock_events(prefix), prefix.metadata["point_risk_v1"]["events"]))
        finals.append(final)
    assert prefixes[0] == prefixes[1]
    assert fills(finals[0]) == fills(finals[1])
    assert [actual_health(result)[0] for result in finals] == pytest.approx([20, 282])
    assert finals[0].metadata["execution_plan"]["plan_fingerprint"] != finals[1].metadata["execution_plan"]["plan_fingerprint"]


@pytest.mark.parametrize("cutoff,ids,nav,requirement", (
    (MINUTE + 1, (), 200, 10),
    (MINUTE + 2, (MARK_EVENT,), 10, 8.1),
    (MINUTE + 3, (MARK_EVENT, FX_EVENT), 20, 16.2),
), ids=("before-either", "mark-available", "fx-available"))
def test_mark_and_fx_have_independent_inclusive_availability(cutoff, ids, nav, requirement):
    result = endpoint().simulate(financial_request=point_request(cutoff), market_inputs=point_inputs())
    projected = result.metadata["point_risk_v1"]["events"]
    assert tuple(event["event_id"] for event in projected) == ids
    assert all(event["available_at"] <= cutoff < event["received_at"] for event in projected)
    assert set(ids) <= _clock_events(result).keys()
    assert actual_health(result) == pytest.approx((nav, requirement, 0))
    assert fills(result) == []


def test_stale_point_does_not_fall_back_before_next_available_revision():
    result = endpoint().simulate(
        financial_request=point_request(2 * MINUTE + 1), market_inputs=point_inputs(),
    )
    unit, = result.native.risk_summary()["actual"]["units"]
    assert unit["status"] == "Unavailable"
    assert unit["nav"] is None and unit["maintenance_margin"] is None
    assert any("StaleMark" in issue for issue in unit["issues"])
    assert any("StaleFx" in issue for issue in unit["issues"])
    assert result.nav is None
    assert {event["event_id"] for event in result.metadata["point_risk_v1"]["events"]} == {MARK_EVENT, FX_EVENT}
    assert len(fills(result)) == 1


def test_point_projection_resumes_after_fill_before_receipt_without_replaying_prefix():
    inputs = point_inputs()
    short = prepare_point_risk(point_request(FILL_RECEIPT - 1), inputs).request
    full = prepare_point_risk(point_request(), inputs).request
    assert {event.event_id for event in full.financial.carry_bundle.events} - {
        event.event_id for event in short.financial.carry_bundle.events
    } == {MARK_EVENT + 1, FX_EVENT + 1}

    with NativeFinancialStreamSessionV2(short) as owner:
        assert FILL_RECEIPT not in _advance(owner)
        assert len(fills(owner.result())) == 1
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_STATE)

    owner, caller = NativeFinancialStreamSessionV2.restore(
        short, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA,
    )
    with owner:
        assert caller == CALLER_STATE
        owner.append(full, expected_generation=0)
        assert FILL_RECEIPT in _advance(owner)
        resumed = owner.result(finalize=True)
        work = owner.continuation_work()
        assert work["restored"] and work["inherited_nonzero_fills"] == 1
        assert work["physical_suffix"].original_nonzero_fills == 0

    whole = endpoint().simulate(financial_request=point_request(), market_inputs=inputs)
    assert financial_facts(resumed) == financial_facts(whole)


def test_omitting_point_inputs_keeps_default_native_order_route(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("the default native route invoked the point-source planner")

    monkeypatch.setattr("quantbt.planning.point_risk.prepare_point_risk", unexpected)
    request = point_request(MINUTE + 8, funded=False)
    default = endpoint().simulate(financial_request=request)
    explicit_none = endpoint().simulate(financial_request=request, market_inputs=None)
    assert financial_facts(default) == financial_facts(explicit_none)
    assert all("point_risk_v1" not in result.metadata for result in (default, explicit_none))
    assert [result.nav for result in (default, explicit_none)] == [200, 200]


@pytest.mark.parametrize("case,code", (
    ("missing-mark", "POINT_RISK_GRID"),
    ("wrong-role", "POINT_RISK_ROLE"),
    ("missing-receipt", "POINT_RISK_CLOCK"),
    ("mark-mapping", "POINT_RISK_MAPPING"),
    ("fx-mapping", "POINT_RISK_MAPPING"),
    ("event-id", "POINT_RISK_IDENTITY"),
    ("source-id", "POINT_RISK_IDENTITY"),
    ("duplicate-authority", "POINT_RISK_AUTHORITY"),
    ("underqualified-range", "POINT_RISK_QUALIFICATION"),
    ("missing-risk-report", "POINT_RISK_REPORT"),
    ("wrong-risk-report-cutoff", "POINT_RISK_REPORT_HORIZON"),
))
def test_invalid_point_sources_fail_before_native(case, code, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("invalid point input reached the native owner")

    monkeypatch.setattr("quantbt.backends.financial_order_adapter.native_financial_module", unexpected)
    with pytest.raises(ContractError, match=code):
        inputs = point_inputs(mark_gap=case == "missing-mark", wrong_role=case == "wrong-role",
                              missing_receipt=case == "missing-receipt", underqualified=case == "underqualified-range")
        request = point_request()
        mark, fx = inputs.bindings
        if case == "mark-mapping":
            inputs = replace(inputs, bindings=(replace(mark, native_id=9), fx))
        elif case == "fx-mapping":
            inputs = replace(inputs, bindings=(mark, replace(fx, native_id=0)))
        elif case == "event-id":
            inputs = replace(inputs, bindings=(replace(mark, first_event_id=ENTITLEMENT), fx))
        elif case == "source-id":
            inputs = replace(inputs, bindings=(replace(mark, source_id=ENTITLEMENT + 1_000_000), fx))
        elif case == "duplicate-authority":
            component = request.financial
            carry = component.carry_bundle
            duplicate = replace(expected_points()[0], event_id=800, source_id=10_800)
            request = replace(request, financial=replace(
                component, carry_bundle=replace(carry, events=(*carry.events, duplicate)),
            ))
        elif case in ("missing-risk-report", "wrong-risk-report-cutoff"):
            component = request.financial
            report = component.risk_request
            if case == "missing-risk-report":
                report = None
            else:
                report = replace(report, frame=replace(report.frame, as_of=component.as_of - 1))
            request = replace(request, financial=replace(component, risk_request=report))
        endpoint().simulate(financial_request=request, market_inputs=inputs)
