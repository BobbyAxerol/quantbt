"""Synthetic information-frontier integration, using the actual native ledger."""

from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt import QuantBTEndpoint
from quantbt.contracts import InformationKeyV1, InformationRevisionV1, InformationViewV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile,
)
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest


S = 1_000_000_000
CASES = ("base", "future", "no-view")


def keys():
    funding = InformationKeyV1("position-0", "funding_rate", "rate", "estimate", "per_event_decimal",
        "funding-information", "settlement-10s", 100*S)
    specifications = (
        ("external-fx", "fx", "rate", "conversion", "USD_per_EUR", "explicit-pair"),
        ("external-model", "greek", "delta", "sensitivity", "delta", "supplied-greek-model"),
        ("USD", "borrow_rate", "rate", "borrow", "per_year_decimal", "Actual365"),
        ("USD", "borrow_capacity", "capacity", "borrow", "USD", "finite-credit-signal"),
        ("USD", "haircut", "haircut", "risk_estimate", "fraction", "supplied-risk-signal"),
        ("external-model", "ratio", "ratio", "feature", "ratio", "supplied-ratio-model"),
    )
    generic = tuple(InformationKeyV1(instrument, kind, component, role, unit, "signal-only-source", basis, 100*S)
                    for instrument, kind, component, role, unit, basis in specifications)
    return funding, replace(funding, role="final"), *generic


def information(case):
    declared = keys(); rows = []
    rows.append(InformationRevisionV1(declared[0], "prediction", "prediction-v0", 0, ".005",
        S, S, 10*S, S, 2*S, 4*S, observation="synthetic"))
    rows.append(InformationRevisionV1(declared[1], "settlement", "final-v0", 0, ".01",
        10*S, 10*S, 100*S, 10*S, 11*S, (18 if case == "future" else 14)*S, observation="synthetic"))
    before = ("1", ".2", ".03", "50", ".1", ".5")
    normal = ("1.1", ".4", ".05", "100", ".2", "1")
    changed = ("1.2", ".8", ".1", "150", ".3", "1.5")
    for number, (key, original, revised) in enumerate(zip(declared[2:], before,
            changed if case == "future" else normal, strict=True)):
        name = "signal-" + str(number)
        rows.append(InformationRevisionV1(key, name, name+"-v0", 0, original,
            S, S, 100*S, S, 2*S, 4*S, observation="synthetic"))
        rows.append(InformationRevisionV1(key, name, name+"-v1", 1, revised,
            S, S, 100*S, 11*S, 12*S, 14*S, supersedes=name+"-v0", observation="synthetic"))
    return InformationViewV1(declared, tuple(rows), "explicit-synthetic-information-" + case)


def financial_request():
    price = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=100*S)
    fx, marks = (price(1.),), (price(100.),)
    risk = RiskRequest(frame=RiskFrame(0, 0, fx, marks), profiles=(RiskProfile(account=0,
        profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=100*S, method="gross",
        collateral=(CollateralSchedule(0, (CollateralTier(None, 1.),)),), margin=MarginParameters(.1, .005)),))
    instrument = OrderExecutionInstrument(symbol=0, definition_revision=1, kind="position", instrument=0,
        price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=10,
        minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=125,
        taker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate=".001", minimum_count=0),))
    opportunities = tuple(OrderExecutionOpportunity(event_id=i, source_id=100+i, source_sequence=0,
        economic_at=t*S, available_at=t*S, received_at=t*S, liquidity_id=i, symbol=0,
        side=1, price_ticks=100, lots=10, role="taker", maximum_age_ns=0)
        for i, t in enumerate((9, 15, 19), 1))
    orders = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=8,
        maximum_reports_per_order=16, maximum_commands_per_callback=2, submit_latency_ns=0,
        cancel_latency_ns=S, amend_latency_ns=0, feedback_latency_ns=2*S),
        instruments=(instrument,), opportunities=opportunities, initial_risk=risk,
        decision_times=tuple(t*S for t in (0, 5, 8, 12, 14, 18, 21)))
    funding = CarryBundle((
        CarryEvent(100001, "funding_entitlement", (0, 0, 7), 10*S, 10*S, 20, 0, reference="100"),
        CarryEvent(100002, "funding_payment", (100001,), 10*S, 10*S, 20, 1, rate=".01"),
    ))
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency(".01"),), operations=(),
        as_of=24*S, reporting_currency=0, fx=fx, marks=marks, instruments=(FinancialInstrument(0, "1"),),
        opening_balances=((0, 0, (2_000_000, 0, 0, 0, 0, 0, 0)),),
        order_bundle=orders, carry_bundle=funding, retention="audit", admission="model_proposal")


class Policy:
    def __init__(self, *, use_information):
        self.use_information = use_information
        self.entered = self.added = False
        self.trace, self.actions = [], []

    def on_order_event(self, context):
        values = tuple(context.information(key) for key in keys()) if self.use_information else ()
        self.trace.append(dict(received_at=context.received_at, decision_id=context.decision_id,
            known_cash=context.known_balance_count(0, 0), known_position=context.known_position_count(0, 0),
            selections=tuple(value.to_dict() for value in values)))
        lots = None
        if not self.entered and context.received_at >= 8*S:
            if not self.use_information or values[0].status == "VALID":
                lots = 2; self.entered = True
        elif self.entered and not self.added and context.received_at >= 14*S:
            if not self.use_information or values[1].status == "VALID":
                lots = 1 if not self.use_information or values[-1].value <= Decimal(1) else 2
                self.added = True
        if lots is not None:
            number = 1 if not self.added else 2
            order = OrderExecutionCommand(command_id=300+number, action="place", order_id=100+number,
                task_id=200+number, revision_id=1, account=0, symbol=0, side=1, style="limit",
                price_ticks=100, tif="gtc", demand_unit="lots", demand_count=lots,
                reduce_only=False, post_only=False)
            context.submit(order)
            self.actions.append(dict(received_at=context.received_at, command=order))


def plan(case):
    if case not in CASES:
        raise ValueError("unknown fixed information control")
    return dict(name=case, request=financial_request(), information=None if case == "no-view" else information(case),
        actor=Policy(use_information=case != "no-view"), expected_lots=4 if case == "future" else 3,
        expected_nav=19997.6 if case == "future" else 19997.7,
        expected_fees="0.4" if case == "future" else "0.3")


def execute(row):
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", profile="audit", backend="rust",
        accounting_backend="native_currency_v1")
    kwargs = {} if row["information"] is None else {"information_view": row["information"]}
    return endpoint.simulate(financial_request=row["request"], strategy=row["actor"], **kwargs)


@pytest.mark.parametrize("case", CASES)
def test_actual_native_information_received_clock(case):
    row = plan(case); result = execute(row)
    native, orders, actor = result.native, result.native.order_execution, row["actor"]
    assert native.status == "COMPLETE"
    assert result.nav == pytest.approx(row["expected_nav"], abs=1e-8)
    assert native.position_lots.tolist() == [row["expected_lots"]]
    assert orders.original_fill_count == 2
    assert [a["received_at"] for a in actor.actions] == [8*S, (18 if case == "future" else 14)*S]
    assert [a["command"].demand_count for a in actor.actions] == [2, 2 if case == "future" else 1]
    assert result.metadata["callback_invocations"] == len(actor.trace)
    if case == "no-view":
        assert "information_schema" not in result.metadata
        assert all(not item["selections"] for item in actor.trace)
    else:
        assert result.metadata["information_schema"] == "quantbt.information_view.v1"
        for item in actor.trace:
            t = item["received_at"]
            for selected in item["selections"]:
                assert selected["knowledge_at_ns"] == selected["effective_at_ns"] == t
            if t < (18 if case == "future" else 14)*S:
                assert item["selections"][1]["status"] == "MISSING"
        assert any(item["selections"][0]["status"] == "VALID" for item in actor.trace if item["received_at"] < 10*S)
        assert any(item["selections"][1]["status"] == "VALID" for item in actor.trace if item["received_at"] >= 18*S)
