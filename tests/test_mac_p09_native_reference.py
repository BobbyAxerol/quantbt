"""Single-alpha P09 reference on the public native-currency stream."""

from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionCommand,
    OrderExecutionFee,
    OrderExecutionInstrument,
    OrderExecutionOpportunity,
    OrderExecutionProfile,
)
from quantbt.core.order_risk_observations import OrderRiskObservationPlanV2
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest


COMMITTED_RISK = "financial_stream_committed_risk_report_v1"
OPENING_CASH = 1000
ENTRY_ID = 10
CANCEL_ID = 11
EXIT_ID = 20
ENTITLEMENT_ID = 401
PAYMENT_ID = 402
INITIAL_DECISION_AT = 2
ENTRY_AT = 7
ENTRY_RECEIPT_AT = 10
FUNDING_AT = 11
CANCEL_AT = 12
CHECKPOINT_AT = 13
CANCEL_RECEIPT_AT = 15
FUNDING_RECEIPT_AT = 16
EXIT_AT = 22
EXIT_RECEIPT_AT = 25
HORIZON = 30


def request(horizon=HORIZON, *, exit_price=110, funding_rate="0.01"):
    """The same finite market and opening account, optionally cut at a prefix."""
    mark = FinancialPrice(100., 0, 0, maximum_age_ns=1000)
    fx = FinancialPrice(1., 0, 0, maximum_age_ns=1000)
    risk = RiskRequest(
        frame=RiskFrame(0, 0, (fx,), (mark,)),
        profiles=(
            RiskProfile(
                account=0,
                profile_id=1,
                revision=1,
                effective_at=0,
                available_at=0,
                maximum_age_ns=1000,
                method="gross",
                collateral=(CollateralSchedule(0, (CollateralTier(None, 1.),)),),
                margin=MarginParameters(.2, .05),
            ),
        ),
    )
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=2)
    instrument = OrderExecutionInstrument(
        symbol=0,
        definition_revision=1,
        kind="position",
        instrument=0,
        price_quantum="1",
        quantity_quantum="1",
        minimum_lots=1,
        maximum_lots=100,
        minimum_quote_notional_count=0,
        lower_price_ticks=1,
        upper_price_ticks=1000,
        maker_fees=(fee,),
        taker_fees=(fee,),
    )
    opportunities = tuple(
        OrderExecutionOpportunity(
            event_id=identifier,
            source_id=100 + identifier,
            source_sequence=0,
            economic_at=at,
            available_at=at,
            received_at=at,
            liquidity_id=identifier,
            symbol=0,
            side=side,
            price_ticks=price,
            lots=3,
            role="taker",
            maximum_age_ns=0,
        )
        for identifier, at, side, price in (
            (1, ENTRY_AT, 1, 100),
            (2, EXIT_AT, -1, exit_price),
        )
        if at <= horizon
    )
    funding = (
        CarryEvent(ENTITLEMENT_ID, "funding_entitlement", (0, 0, 3), 9, 9, 501, 0, reference="100"),
        CarryEvent(
            PAYMENT_ID, "funding_payment", (ENTITLEMENT_ID,), FUNDING_AT, FUNDING_AT, 502, 0,
            rate=funding_rate, received_at=FUNDING_RECEIPT_AT, causes=(ENTITLEMENT_ID,),
        ),
    )
    orders = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1,
            maximum_orders=32,
            maximum_reports_per_order=64,
            maximum_commands_per_callback=8,
            submit_latency_ns=2,
            cancel_latency_ns=2,
            amend_latency_ns=0,
            feedback_latency_ns=3,
        ),
        instruments=(instrument,),
        opportunities=opportunities,
        decision_times=tuple(at for at in (INITIAL_DECISION_AT, CHECKPOINT_AT, HORIZON) if at <= horizon),
        initial_risk=risk,
        risk_observation_plan=OrderRiskObservationPlanV2(),
    )
    raw = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"),),
        instruments=(FinancialInstrument(0, "1"),),
        opening_balances=((0, 0, (OPENING_CASH, 0, 0, 0, 0, 0, 0)),),
        operations=(),
        as_of=horizon,
        reporting_currency=0,
        fx=(fx,),
        marks=(mark,),
        risk_request=replace(risk, frame=replace(risk.frame, as_of=horizon)),
        order_bundle=orders,
        carry_bundle=CarryBundle(tuple(row for row in funding if row.available_at <= horizon)),
        retention="audit",
        admission="model_proposal",
        maximum_operations=1024,
    )
    audit = FinancialAuditPlanV1(
        opening_at=0,
        maximum_operations=1024,
        maximum_cash_postings=4096,
        maximum_position_postings=4096,
        maximum_state_cells=4096,
        maximum_auxiliary_rows=16384,
    )
    envelope = FinancialExecutionRequestV1(
        financial=FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=audit),
    )
    # Select the checkpoint-capable committed-risk owner on the public route.
    required = tuple(sorted({*envelope.handshake.required_capabilities, COMMITTED_RISK}))
    return replace(envelope, handshake=replace(envelope.handshake, required_capabilities=required))


def _limit(order_id, *, side, lots, price, reduce_only=False):
    return OrderExecutionCommand(
        action="place",
        command_id=order_id,
        order_id=order_id,
        task_id=order_id,
        revision_id=1,
        account=0,
        symbol=0,
        side=side,
        style="limit",
        price_ticks=price,
        tif="gtc",
        demand_unit="lots",
        demand_count=lots,
        reduce_only=reduce_only,
        post_only=False,
    )


class SingleAlpha:
    """Use only delivered receipts and inventory to decide when to exit."""

    def __init__(self):
        self.views = []
        self.commands = []
        self.entry_submitted = False
        self.cancel_submitted = False
        self.cancel_received = False
        self.funding_received = False
        self.exit_submitted = False

    def on_order_event(self, context):
        native = context.observations
        order_reports = tuple(
            (int(ids[1]), int(code[0]))
            for ids, code in zip(
                native.received_report_ids.reshape(-1, 6),
                native.received_report_codes.reshape(-1, 2),
                strict=True,
            )
        )
        account_reports = tuple(
            (int(ids[1]), *map(int, clocks))
            for ids, clocks in zip(
                native.received_account_report_ids.reshape(-1, 2),
                native.received_account_report_times.reshape(-1, 3),
                strict=True,
            )
        )
        lots = context.known_position_count(0, 0)
        self.views.append((
            context.received_at,
            lots,
            context.known_balance_count(0, 0),
            context.known_balance_count(0, 0, 1),
            order_reports,
            account_reports,
        ))
        # The native report enums use 3 for a fill and 7 for a cancel.
        self.cancel_received |= (ENTRY_ID, 7) in order_reports
        self.funding_received |= any(row[0] == PAYMENT_ID for row in account_reports)
        command = None
        if not self.entry_submitted and context.received_at >= INITIAL_DECISION_AT:
            command = _limit(ENTRY_ID, side=1, lots=4, price=100)
            self.entry_submitted = True
        elif not self.cancel_submitted and (ENTRY_ID, 3) in order_reports and lots:
            command = OrderExecutionCommand(command_id=CANCEL_ID, order_id=ENTRY_ID, action="cancel")
            self.cancel_submitted = True
        elif not self.exit_submitted and self.cancel_received and self.funding_received and lots:
            command = _limit(EXIT_ID, side=-1, lots=lots, price=110, reduce_only=True)
            self.exit_submitted = True
        if command is not None:
            self.commands.append((context.received_at, command))
            context.submit(command)


def strategy(params=None):
    if params:
        raise ValueError("the reference strategy has no parameters")
    return SingleAlpha()


def assert_native_reference(result, actor):
    """Literal independent ledger and delivered clock assertions."""
    fills = [
        (row["correlation_id"], row["account"], row["economic_at"], row["lots"], row["price"])
        for row in result.financial_audit_page("account.operations", 0)["rows"]
        if row["kind"] == "PositionFill" and row["parent_row"] is None
    ]
    assert fills == [
        (ENTRY_ID, 0, ENTRY_AT, 3, "100"),
        (EXIT_ID, 0, EXIT_AT, -3, "110"),
    ]
    output = result.native.order_execution
    assert output.original_fill_count == 2
    order_kinds = dict(dict(output.enum_schema)["report_kind"])
    selected = [
        (int(ids[1]), order_kinds[codes[0]], *map(int, clocks))
        for ids, codes, clocks in zip(
            output.report_ids.reshape(-1, 6),
            output.report_codes.reshape(-1, 2),
            output.report_times.reshape(-1, 3),
            strict=True,
        )
        if codes[0] in (3, 7)
    ]
    assert selected == [
        (ENTRY_ID, "Filled", ENTRY_AT, ENTRY_AT, ENTRY_RECEIPT_AT),
        (ENTRY_ID, "Canceled", CANCEL_AT, CANCEL_AT, CANCEL_RECEIPT_AT),
        (EXIT_ID, "Filled", EXIT_AT, EXIT_AT, EXIT_RECEIPT_AT),
    ]
    assert [(at, cmd.command_id) for at, cmd in actor.commands] == [
        (INITIAL_DECISION_AT, ENTRY_ID),
        (ENTRY_RECEIPT_AT, CANCEL_ID),
        (FUNDING_RECEIPT_AT, EXIT_ID),
    ]
    assert actor.commands[-1][1].demand_count == 3
    assert actor.commands[-1][1].reduce_only

    fixing, = result.financial_audit_page("carry.entitlements", 0)["rows"]
    assert fixing["lots"] == 3 and fixing["paid"]
    assert result.financial_audit_page("carry.funding_payments", 0)["rows"] == [
        {"payment_id": PAYMENT_ID, "entitlement": ENTITLEMENT_ID, "amount": -3, "revision": 0},
    ]
    assert [(row["currency"], row["count"]) for row in result.financial_audit_page("account.fees", 0)["rows"]] == [
        (0, 2), (0, 2),
    ]
    prefix, = [view for view in actor.views if view[0] == CHECKPOINT_AT]
    assert prefix[1] == 3
    assert prefix[2] + prefix[3] == 998
    assert (ENTRY_ID, 7) not in prefix[4] and not prefix[5]
    received, = [
        view for view in actor.views
        if view[0] == FUNDING_RECEIPT_AT and (PAYMENT_ID, FUNDING_AT, FUNDING_AT, FUNDING_RECEIPT_AT) in view[5]
    ]
    assert received[:4] == (FUNDING_RECEIPT_AT, 3, 995, 0)
    assert all(
        report[0] != PAYMENT_ID
        for view in actor.views if view[0] < FUNDING_RECEIPT_AT
        for report in view[5]
    )

    balance, = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert (balance["account"], balance["currency"], balance["available"], balance["reserved"]) == (0, 0, 1023, 0)
    position, = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert (position["account"], position["lots"], position["realized_native_count"]) == (0, 0, 30)
    risk, = result.native.risk_summary()["actual"]["units"]
    assert (risk["nav"], risk["initial_margin"], risk["maintenance_margin"]) == (1023., 0., 0.)
    assert result.nav == 1023.


def test_public_native_strategy_has_one_partial_fee_funding_cancel_and_actual_close():
    actor = strategy()
    endpoint = QuantBTEndpoint.event_driven(
        input_mode="strategy",
        backend="rust",
        profile="audit",
        accounting_backend="native_currency_v1",
    )
    result = endpoint.simulate(
        financial_request=request(), strategy=actor, feedback_policy="SEQUENTIAL_FEEDBACK",
    )
    assert result.metadata["backend"] == "rust"
    assert result.metadata["callback_invocations"] == len(actor.views)
    assert_native_reference(result, actor)
