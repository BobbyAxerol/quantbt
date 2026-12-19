"""AG81. A causal anchor cannot attest a late, earlier execution."""

import pytest

from quantbt import QuantBTEndpoint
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
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionCommand,
    OrderExecutionInstrument,
    OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.core.order_recorded import OrderExecutionRecordedReport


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


@pytest.mark.parametrize(
    "available,anchor,expected", [(90, True, -15), (150, False, -10), (150, True, None)]
)
def test_prior_fill_vs_cited_fixing(available, anchor, expected):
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
        source_id=301,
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
    bill_cited = CarryEvent(502, "funding_payment", (501,), 210, 210, 900, 1, rate="0.01", causes=(501,))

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
        collateral=(CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=1.0),)),),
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

    packet = build((fixing_cited, bill_cited))
    if expected is None:
        with pytest.raises(ValueError, match="late prior fill conflicts with funding fixing prefix") as err:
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
