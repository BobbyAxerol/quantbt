"""AG81. A causal anchor cannot attest a late, earlier execution."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import (
    FinancialAuditedReplayRequestV2,
    FinancialAuditPlanV1,
)
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionCommand,
    OrderExecutionInstrument,
    OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from tests.q12116.test_physical_action_durable_receipts import _advance


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0,
        maximum_operations=64,
        maximum_cash_postings=256,
        maximum_position_postings=128,
        maximum_state_cells=256,
        maximum_auxiliary_rows=1024,
    )


def _run_native(req):
    return QuantBTEndpoint.event_driven(
        input_mode="orders",
        backend="rust",
        profile="audit",
        accounting_backend="native_currency_v1",
    ).simulate(financial_request=req)


def _run_fill_replay(req):
    return QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1",
        report_level="audit",
    ).simulate(financial_request=req)


def _rows(result, section):
    return result.financial_audit_page(section, 0)["rows"]


def _funding_case(available, anchor, *, source=301):
    op_f1 = FinancialOperation(
        21,
        21,
        "position_fill",
        (0, 0, 10),
        90,
        available,
        price="100",
        correlation_id=10,
        definition_revision=1,
    )
    op_f2 = FinancialOperation(
        22,
        22,
        "position_fill",
        (0, 0, 5),
        100,
        100,
        price="100",
        correlation_id=11,
        definition_revision=1,
    )
    p1 = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            command_id=10,
            order_id=10,
            task_id=10,
            revision_id=1,
            action="place",
            account=0,
            symbol=0,
            side=1,
            style="limit",
            price_ticks=100,
            tif="gtc",
            demand_unit="lots",
            demand_count=10,
            post_only=False,
            reduce_only=False,
        ),
        event_id=201,
        source_id=201,
        source_sequence=0,
        economic_at=1,
        available_at=1,
        received_at=1,
    )
    p2 = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            command_id=11,
            order_id=11,
            task_id=11,
            revision_id=1,
            action="place",
            account=0,
            symbol=0,
            side=1,
            style="limit",
            price_ticks=100,
            tif="gtc",
            demand_unit="lots",
            demand_count=5,
            post_only=False,
            reduce_only=False,
        ),
        event_id=202,
        source_id=202,
        source_sequence=0,
        economic_at=1,
        available_at=1,
        received_at=1,
    )
    r1 = OrderExecutionRecordedReport(
        event_id=301,
        source_id=source,
        source_sequence=0,
        economic_at=90,
        available_at=available,
        received_at=available + 5,
        order_id=10,
        report_id=101,
        order_revision_id=1,
        mode="incremental",
        quantity_lots=10,
        fill_id=101,
        price_ticks=100,
        operation=op_f1,
    )
    r2 = OrderExecutionRecordedReport(
        event_id=302,
        source_id=302,
        source_sequence=0,
        economic_at=100,
        available_at=100,
        received_at=105,
        order_id=11,
        report_id=102,
        order_revision_id=1,
        mode="incremental",
        quantity_lots=5,
        fill_id=102,
        price_ticks=100,
        operation=op_f2,
    )
    fixing_cited = CarryEvent(
        501,
        "funding_entitlement",
        (0, 0, 15),
        100,
        200,
        900,
        0,
        reference="100",
        causes=(302,) if anchor else (),
    )
    bill_cited = CarryEvent(
        502, "funding_payment", (501,), 210, 210, 900, 1, rate="0.01", causes=(501,)
    )

    from quantbt.core.risk import (
        CollateralSchedule,
        CollateralTier,
        MarginParameters,
        RiskFrame,
        RiskProfile,
        RiskRequest,
    )

    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),)
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),)
    risk_profile = RiskProfile(
        account=0,
        profile_id=1,
        revision=1,
        effective_at=0,
        available_at=0,
        maximum_age_ns=1000,
        method="gross",
        collateral=(
            CollateralSchedule(
                currency=0, tiers=(CollateralTier(upper_bound=None, factor=1.0),)
            ),
        ),
        margin=MarginParameters(initial_rate=0.1, maintenance_rate=0.05),
    )
    init_risk = RiskRequest(
        profiles=(risk_profile,),
        frame=RiskFrame(as_of=0, risk_currency=0, fx=fx, marks=marks),
    )
    final_risk = RiskRequest(
        profiles=(risk_profile,),
        frame=RiskFrame(as_of=250, risk_currency=0, fx=fx, marks=marks),
    )

    def build(events):
        return FinancialAuditedReplayRequestV2.from_financial(
            FinancialReplayRequest(
                accounts=(0,),
                currencies=(FinancialCurrency("1"),),
                instruments=(FinancialInstrument(0, "1"),),
                as_of=250,
                reporting_currency=0,
                fx=fx,
                marks=marks,
                opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),),
                operations=(),
                carry_bundle=CarryBundle(events),
                risk_request=final_risk,
                order_bundle=OrderExecutionBundle(
                    profile=OrderExecutionProfile(
                        revision=1,
                        maximum_orders=8,
                        maximum_reports_per_order=8,
                        maximum_commands_per_callback=4,
                        submit_latency_ns=0,
                        cancel_latency_ns=0,
                        amend_latency_ns=0,
                        feedback_latency_ns=5,
                    ),
                    instruments=(
                        OrderExecutionInstrument(
                            symbol=0,
                            definition_revision=1,
                            kind="position",
                            base=None,
                            quote=None,
                            instrument=0,
                            price_quantum="1",
                            quantity_quantum="1",
                            minimum_lots=1,
                            maximum_lots=100,
                            minimum_quote_notional_count=0,
                            lower_price_ticks=1,
                            upper_price_ticks=1000,
                        ),
                    ),
                    initial_risk=init_risk,
                    scheduled_commands=(p1, p2),
                    recorded_reports=(r1, r2),
                ),
                retention="audit",
                admission="recorded_fact",
            ),
            audit_plan=_audit_plan(),
        )

    return build((fixing_cited, bill_cited))


@pytest.mark.parametrize(
    "available,anchor,expected", [(90, True, -15), (150, False, -10), (150, True, None)]
)
def test_prior_fill_vs_cited_fixing(available, anchor, expected):
    packet = _funding_case(available, anchor)
    if expected is None:
        with pytest.raises(
            ValueError, match="late prior fill conflicts with funding fixing prefix"
        ) as err:
            _run_native(packet)
        partial = err.value.quantbt_financial_partial
        assert partial.position_lots.tolist() == [15]
        assert partial.balance_counts[0] == 10_000
        return
    res = _run_native(packet)
    (payment,) = _rows(res, "carry.funding_payments")
    assert payment["amount"] == expected
    assert res.native.balance_counts[0] == 10_000 + expected


def test_operations_are_a_sequence_and_cannot_spend_future_deposits():
    # Order B (fill then deposit): fails InsufficientSpendable (or changes cash/admission order)!
    deposit = FinancialOperation(11, 11, "capital", (-1, 0, 0, 100), 5, 5)
    fill = FinancialOperation(12, 12, "spot_fill", (0, 1, 0, 1), 5, 5, price="100")

    def build(ops):
        return FinancialAuditedReplayRequestV2.from_financial(
            FinancialReplayRequest(
                accounts=(0,),
                currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
                operations=ops,
                as_of=10,
                reporting_currency=0,
                fx=(
                    FinancialPrice(1.0, 0, 0, maximum_age_ns=100),
                    FinancialPrice(100.0, 0, 0, maximum_age_ns=100),
                ),
                opening_balances=((0, 0, (0, 0, 0, 0, 0, 0, 0)),),
                retention="audit",
                admission="model_proposal",
            ),
            audit_plan=_audit_plan(),
        )

    res_ab = _run_fill_replay(build((deposit, fill)))
    assert res_ab.nav == 100

    with pytest.raises(ValueError, match="InsufficientSpendable"):
        _run_fill_replay(build((fill, deposit)))


@pytest.mark.parametrize(
    "available,source", [(99, 303), (100, 301), (100, 303), (101, 301)]
)
def test_prior_trade_must_precede_the_anchor_dispatch(available, source):
    # Both trades reach the exchange at t100 in the tie case. Source 302
    # is the named end of the exchange prefix. Client receipts stay later.
    request = _funding_case(available, True, source=source)
    if (available, source) > (100, 302):
        with pytest.raises(ValueError, match="late prior fill conflicts") as error:
            _run_native(request)
        partial = error.value.quantbt_financial_partial
        assert partial.position_lots.tolist() == [15]
        assert partial.balance_counts[0] == 10_000
    else:
        result = _run_native(request)
        assert result.native.balance_counts[0] == 9_985


@pytest.mark.parametrize("available", [200, 201, 209, 211, 230])
@pytest.mark.parametrize("anchor", [False, True])
def test_sealed_fixing_rejects_a_new_earlier_trade_without_reversing_cash(
    available, anchor
):
    # At t200 the funding phase precedes the recorded order report.
    # After t210 a real payment already committed. Never restate its cash.
    with pytest.raises(ValueError, match="late prior fill conflicts") as error:
        _run_native(_funding_case(available, anchor))
    partial = error.value.quantbt_financial_partial
    assert partial.position_lots.tolist() == [5]
    assert partial.balance_counts[0] == 10_000 - (
        5 if anchor and available > 210 else 0
    )


@pytest.mark.parametrize("economic_at", [100, 101, 211])
@pytest.mark.parametrize("anchor", [False, True])
def test_after_cutoff_trade_does_not_change_an_earlier_funding_payment(
    economic_at, anchor
):
    request = _funding_case(230, anchor)
    book = request.order_bundle
    first, second = book.recorded_reports
    later = replace(
        first,
        economic_at=economic_at,
        operation=replace(first.operation, economic_at=economic_at),
    )
    request = replace(
        request, order_bundle=replace(book, recorded_reports=(later, second))
    )
    result = _run_native(request)
    assert result.native.position_lots.tolist() == [15]
    assert result.native.balance_counts[0] == 10_000 - (5 if anchor else 0)


@pytest.mark.parametrize("anchor", [True, False])
def test_after_cutoff_fill_in_another_instrument_is_admitted(anchor):
    req = _funding_case(230, anchor)
    old = req.order_bundle
    instrument = replace(old.instruments[0], symbol=1, instrument=1)
    first, second = old.scheduled_commands
    first = replace(first, command=replace(first.command, symbol=1))
    late, timely = old.recorded_reports
    late = replace(late, operation=replace(late.operation, payload=(0, 1, 10)))

    def extend_risk(risk):
        return replace(risk, frame=replace(risk.frame, marks=req.marks * 2))

    bundle = replace(
        old,
        instruments=(*old.instruments, instrument),
        scheduled_commands=(first, second),
        recorded_reports=(late, timely),
        initial_risk=extend_risk(old.initial_risk),
    )
    result = _run_native(
        replace(
            req,
            order_bundle=bundle,
            instruments=req.instruments * 2,
            marks=req.marks * 2,
            risk_request=extend_risk(req.risk_request),
        )
    )
    assert result.native.position_lots.tolist() == [5, 10]
    assert result.native.balance_counts[0] == 10_000 - (5 if anchor else 0)


@pytest.mark.parametrize("cut", [205, 220])
def test_new_prior_trade_conflicts_after_restore(cut):
    req = _funding_case(230, True)
    full = FinancialExecutionRequestV1(financial=req)
    book = req.order_bundle
    risk = req.risk_request
    prefix = FinancialExecutionRequestV1(
        financial=replace(
            req,
            as_of=cut,
            carry_bundle=replace(
                req.carry_bundle,
                events=tuple(
                    event
                    for event in req.carry_bundle.events
                    if event.available_at <= cut
                ),
            ),
            order_bundle=replace(book, recorded_reports=book.recorded_reports[1:]),
            risk_request=replace(risk, frame=replace(risk.frame, as_of=cut)),
        )
    )
    schema = "test.ag81.sealed"
    with NativeFinancialStreamSessionV2(
        prefix, execution_source="recorded_reports"
    ) as owner:
        _advance(owner)
        assert owner.result().native.balance_counts[0] == (9995 if cut > 210 else 10000)
        packet = owner.checkpoint(caller_schema=schema, caller_state=b"sealed")
        owner.append(full, expected_generation=0)
        with pytest.raises(ValueError, match="late prior fill conflicts"):
            _advance(owner)
    restored, state = NativeFinancialStreamSessionV2.restore(
        prefix,
        packet,
        execution_source="recorded_reports",
        expected_sha256=sha256(packet).hexdigest(),
        caller_schema=schema,
    )
    with restored:
        assert state == b"sealed"
        restored.append(full, expected_generation=0)
        with pytest.raises(ValueError, match="late prior fill conflicts"):
            _advance(restored)
