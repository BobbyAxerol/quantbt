"""Coupled late-fee correction and immutable native received decision history."""

from dataclasses import replace

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument, OrderExecutionProfile,
)

S = 1_000_000_000
CASES = ("base", "late-fee")
HEADERS = ("schema_version", "decision_id", "event_id", "received_at",
           "delivered_financial_reports", "received_report_count")


def request(case):
    if case not in CASES:
        raise ValueError("unknown fixed restatement control")
    buy = FinancialOperation(1, 101, "position_fill", (0, 0, 1), S, S,
                             price="100", fees=((0, 10, 201),))
    sell = FinancialOperation(2, 102, "position_fill", (0, 0, -1), 10*S, 10*S,
                              price="110", fees=((0, 10, 202),))
    operations = (buy, sell)
    if case == "late-fee":
        replacement = replace(buy, available_at=20*S, revision=1, fees=((0, 30, 201),))
        operations += (FinancialOperation(3, 101, "correction", (1,), 20*S, 20*S,
                                          revision=1, replacement=replacement),)
    orders = OrderExecutionBundle(
        profile=OrderExecutionProfile(revision=1, maximum_orders=4,
            maximum_reports_per_order=16, maximum_commands_per_callback=1,
            submit_latency_ns=0, cancel_latency_ns=S, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1,
            kind="position", instrument=0, price_quantum="1", quantity_quantum="1",
            minimum_lots=1, maximum_lots=10, minimum_quote_notional_count=0,
            lower_price_ticks=1, upper_price_ticks=125),),
        opportunities=(), decision_times=(0, 5*S, 15*S, 25*S),
    )
    financial = FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency(".01"),),
        instruments=(FinancialInstrument(0, "1"),), operations=operations,
        opening_balances=((0, 0, (2_000_000, 0, 0, 0, 0, 0, 0)),),
        as_of=30*S, reporting_currency=0,
        fx=(FinancialPrice(1., 0, 0, maximum_age_ns=100*S),),
        marks=(FinancialPrice(110., 0, 0, maximum_age_ns=100*S),),
        order_bundle=orders, retention="audit", admission="model_proposal")
    return FinancialAuditedReplayRequestV2.from_financial(financial, audit_plan=FinancialAuditPlanV1(
        opening_at=0, maximum_operations=16, maximum_cash_postings=64,
        maximum_position_postings=16, maximum_state_cells=256, maximum_auxiliary_rows=256))


def snapshot(view):
    arrays = {name: getattr(view, name) for name, *_ in view.array_schema}
    if not all(isinstance(value, np.ndarray) and not value.flags.writeable for value in arrays.values()):
        raise AssertionError("all original native observation buffers must be readonly")
    return dict(headers={name: getattr(view, name) for name in HEADERS},
                array_schema=view.array_schema, enum_schema=view.enum_schema,
                arrays={name: value.copy() for name, value in arrays.items()})


class Policy:
    def __init__(self):
        self.trace, self.actions = [], []
        self.first = self.second = False
        self.held = self.before = self.after = None

    def on_order_event(self, context):
        t, cash = context.received_at, context.known_balance_count(0, 0)
        self.trace.append(dict(received_at=t, decision_id=context.decision_id,
            cash=cash, position=context.known_position_count(0, 0), view=snapshot(context.observations)))
        if t == 15*S and self.held is None:
            self.held = context.observations
            self.before = snapshot(self.held)
        if t >= 25*S and self.after is None:
            self.after = snapshot(self.held)
        target = None
        if not self.first and t >= 5*S:
            target = 900
            self.first = True
        elif not self.second and t >= 25*S:
            target = 901 if cash >= 2_000_970 else 902
            self.second = True
        if target is not None:
            command = OrderExecutionCommand(command_id=300+len(self.actions), action="cancel", order_id=target)
            context.submit(command)
            self.actions.append(dict(received_at=t, command=command))


def plan(case):
    return dict(name=case, request=request(case), actor=Policy(),
                expected_nav=20009.8 if case == "base" else 20009.6,
                expected_fee_count=20 if case == "base" else 40)


def execute(row):
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", profile="audit", backend="rust",
                                          accounting_backend="native_currency_v1")
    return endpoint.simulate(financial_request=row["request"], strategy=row["actor"])


@pytest.mark.parametrize("case", CASES)
def test_actual_late_fee_and_immutable_observed_history(case):
    row = plan(case)
    result = execute(row)
    actor = row["actor"]
    assert result.native.status == "COMPLETE"
    assert result.nav == pytest.approx(row["expected_nav"], abs=1e-8)
    assert result.native.position_lots.tolist() == [0]
    assert actor.before is not None and actor.after is not None
    assert actor.before["headers"] == actor.after["headers"]
    for name, values in actor.before["arrays"].items():
        np.testing.assert_array_equal(values, actor.after["arrays"][name])
    assert [a["received_at"] for a in actor.actions] == [5*S, 25*S]
    assert [a["command"].order_id for a in actor.actions] == [900, 901 if case == "base" else 902]
    assert result.metadata["callback_invocations"] == len(actor.trace)
