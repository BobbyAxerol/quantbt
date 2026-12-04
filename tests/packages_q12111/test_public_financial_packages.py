"""Mixed-leg public oracles in 0.0001 currency counts; no alternate ledger."""
from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice
from quantbt.core.order_execution import OrderExecutionInstrument
from quantbt.core.package_execution import (
    PackageFinancial, PackagePlan, PackageResource, PackageTrade,
)
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest,
)

from test_public_packages import balances, command, instrument, opportunity, request, rows, run


def price(value, at=0):
    return FinancialPrice(value, at, at, maximum_age_ns=1_000)


def carry(identifier, kind, payload, at, **changes):
    return CarryEvent(event_id=identifier, kind=kind, payload=tuple(payload),
        economic_at=at, available_at=at, received_at=at,
        source_id=50_000 + identifier, source_sequence=0, **changes)


def financial(node, kind, payload, *, after=(), at=0, reference=None, **changes):
    return PackageFinancial(node_id=node, event=carry(30_000 + node, kind, payload, 0, **changes),
        after=after, not_before=at, reference_node=reference)


def resource(source, currency, cap):
    return PackageResource(from_node=source, account=0, currency=currency, maximum_count=cap)


def plan(nodes):
    return PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy="sequential", nodes=tuple(nodes))


def risk(*, as_of=0, cash_factor=1.0, marks=(), fx=None):
    profile = RiskProfile(account=0, profile_id=71, revision=1, effective_at=0,
        available_at=0, maximum_age_ns=1_000, method="gross",
        collateral=tuple(CollateralSchedule(currency,
            (CollateralTier(None, cash_factor if currency == 0 else 1.0),))
            for currency in range(3)), margin=MarginParameters(0.2, 0.1))
    return RiskRequest(frame=RiskFrame(as_of, 0,
        (price(1), price(2), price(1)) if fx is None else fx, marks), profiles=(profile,))


def flags(result):
    return rows(result.native.order_execution.packages, "package_flags")[0]


def leg(result, node):
    return next(row for row in result.summary()["packages"]["legs"] if row["node_id"] == node)


def trace_times(result, kind, node):
    output = result.native.order_execution.packages
    return [value["at"] for identity, value, observed in zip(
        rows(output, "trace_ids"), rows(output, "trace_values"), output.trace_kinds, strict=True)
        if identity["node_id"] == node and observed == kind]


def fill_times(result):
    output = result.native.order_execution
    return [time["economic_at"] for time, delta in zip(
        rows(output, "report_times"), rows(output, "report_fill_delta_lots"), strict=True)
        if delta["fill_delta_lots"] > 0]


def financed_round_trip(*, as_of=100):
    # All source times are nanoseconds; the explicit rate period is ten ns.
    # Initial cash10 + collateral100; an existing short2 at mark10 funds +2.
    nodes = (
        financial(1, "borrow", (0, 0, 1_000_000)),
        PackageTrade(node_id=2, command=command(0, 0, 1, 1_000_000,
            unit="quote_notional", price=2), after=(1,), resource=resource(1, 0, 1_000_000)),
        PackageTrade(node_id=3, command=command(1, 0, -1, 10_000_000, price=2),
            after=(2,), not_before=30, resource=resource(2, 1, 10_000_000)),
        PackageTrade(node_id=4, command=replace(command(2, 1, 1, 2, price=10), reduce_only=True),
            after=(3,), not_before=35),
        financial(5, "repay", (0, 0, 1_070_000, 1, 0), after=(4,), at=42),
    )
    position = OrderExecutionInstrument(symbol=1, definition_revision=1, kind="position",
        instrument=0, price_quantum="1", quantity_quantum="1", minimum_lots=1,
        maximum_lots=10, minimum_quote_notional_count=0,
        lower_price_ticks=1, upper_price_ticks=1_000)
    events = (
        carry(20_000, "borrow_terms", (0, 0, 10, 0, 1_000_000, 0, 1_000), 0, rate="0.01"),
        carry(20_001, "borrow_terms", (0, 0, 10, 0, 1_000_000, 0, 1_000), 12, rate="0.02"),
        carry(20_002, "funding_entitlement", (0, 0, 999), 15, reference="10"),
        carry(20_003, "funding_payment", (20_002,), 20, rate="0.1"),
        carry(20_004, "fx", (2, 1_000), 18, reference="0.5"),
        carry(20_005, "recall", (0, 0), 22),
    )
    initial = risk(marks=(price(10),))
    final = risk(as_of=as_of, marks=(price(10),), fx=(price(1), price(2), price(0.5, 18)))
    value = request((plan(nodes),), (instrument(0, 1, 0), position),
        (opportunity(0, 0, 1, 5, 2, 500_000), opportunity(1, 0, -1, 30, 2, 500_000),
         opportunity(2, 1, 1, 35, 10, 2)), as_of=as_of,
        balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),
                  (0, 2, (1_000_000, 0, 0, 0, 0, 0, 0))),
        currencies=(FinancialCurrency("0.0001", principal_limit=1_000_000),
                    FinancialCurrency("0.0001"), FinancialCurrency("0.0001")),
        fx=initial.frame.fx, carry_bundle=CarryBundle(events=events))
    return replace(value, instruments=(FinancialInstrument(0, "1"),), marks=(price(10),),
        opening_positions=((0, 0, -2, 10.0, 0),), risk_request=final,
        order_bundle=replace(value.order_bundle, initial_risk=initial))


def test_financed_graph_preserves_rate_recall_fx_and_actual_funding_between_fills():
    result = run(financed_round_trip())
    actual = balances(result)
    # Interest: 100*.01*(12-2)/10=1; 100*.02*(22-12)/10=2;
    # then 100*.02*(42-22)/10=4. Cash10 + funding2 - interest7 = cash5.
    assert actual[(0, 0)] == (50_000, 0, 0, 0, 0, 0, 0)
    assert actual.get((0, 1), (0,) * 7) == (0,) * 7
    assert actual[(0, 2)] == (1_000_000, 0, 0, 0, 0, 0, 0)
    assert result.native.position_lots.tolist() == [0]
    assert result.nav == pytest.approx(55.0)  # cash5 + collateral100 * FX0.5.
    assert fill_times(result) == [5, 30, 35]
    assert leg(result, 3)["requested_count"] == 500_000  # Net50, not template1,000.
    assert leg(result, 5)["actor_known_disposition"] == "APPLIED"
    assert flags(result)["quantity_complete"] and flags(result)["lifecycle_complete"]
    funding = [row for row in result.native.carry_trace.reshape(-1, 9).tolist()
               if row[0] == 20_003]
    assert len(funding) == 1
    assert funding[0][5:8] == [-2, 20_000, 999]  # Actual entitlement, cash2, requested999.


def test_recalled_financed_graph_is_solvent_but_cash_short_without_free_repayment():
    result = run(financed_round_trip(as_of=24))
    actual = balances(result)
    assert actual[(0, 0)] == (120_000, 0, 0, 1_000_000, 30_000, 0, 0)
    assert actual[(0, 1)] == (500_000, 0, 0, 0, 0, 0, 0)
    assert result.native.position_lots.tolist() == [-2]
    assert fill_times(result) == [5]
    unit = result.summary()["risk"]["actual"]["units"][0]
    assert unit["nav"] == pytest.approx(59.0)  # 12 + spot100 + collateral50 - debt103.
    assert unit["status"] == "SolventButCurrencyShortfall"
    due = next(row for row in unit["liquidity"] if row["currency"] == 0)
    assert (due["due_outflow_count"], due["available_count"], due["shortfall_count"]) == (
        1_030_000, 120_000, 910_000)
    assert due["recalled"]
    assert leg(result, 5)["attempts"] == 0
    assert not flags(result)["quantity_complete"] and not flags(result)["lifecycle_complete"]


@pytest.mark.parametrize("collateral,capacity,principal,eligible", [
    (0, 1_000_000, 0, 0.0),
    (1_000_000, 1_000_000, 1_000_000, 50.0),
    (1_000_000, 999_999, 0, 100.0),
])
def test_borrow_requires_collateral_as_well_as_source_quota(collateral, capacity, principal, eligible):
    initial = risk(cash_factor=0.5)
    terms = carry(21_000, "borrow_terms", (0, 0, 10, 0, capacity, 0, 1_000), 0)
    value = request((plan((financial(1, "borrow", (0, 0, 1_000_000)),)),),
        (instrument(0, 1, 0),), (),
        balances=((0, 0, (0,) * 7), (0, 2, (collateral, 0, 0, 0, 0, 0, 0))),
        currencies=(FinancialCurrency("0.0001", principal_limit=1_000_000),
                    FinancialCurrency("0.0001"), FinancialCurrency("0.0001")),
        fx=initial.frame.fx, carry_bundle=CarryBundle(events=(terms,)),
        risk_request=replace(initial, frame=replace(initial.frame, as_of=100)))
    value = replace(value, order_bundle=replace(value.order_bundle, initial_risk=initial))
    result = run(value)
    assert balances(result)[(0, 0)] == (principal, 0, 0, principal, 0, 0, 0)
    assert balances(result)[(0, 2)][0] == collateral
    unit = result.summary()["risk"]["actual"]["units"][0]
    assert unit["nav"] == pytest.approx(collateral / 10_000)
    assert unit["eligible_collateral"] == pytest.approx(eligible)
    assert flags(result)["quantity_complete"] == bool(principal)
    assert not flags(result)["lifecycle_complete"]  # Accepted draw still owes principal.
    if not collateral:
        assert "PACKAGE_BORROW_COLLATERAL_RISK" in result.native.order_execution.packages.trace_reasons
    assert leg(result, 1)["actor_known_disposition"] == (
        "APPLIED" if principal else "REJECTED_OR_UNFILLED")


def transfer_graph(*, as_of=100):
    nodes = (
        financial(1, "transfer_request", (0, 1, 0, 100_000)),
        financial(2, "transfer_return", (0, 100_000), after=(1,), at=20, reference=1),
        PackageTrade(node_id=3, command=command(0, 0, 1, 100_000,
            unit="quote_notional", price=2), after=(2,), resource=resource(2, 0, 100_000)),
    )
    return request((plan(nodes),), (instrument(0, 1, 0),),
        (replace(opportunity(0, 0, 1, 22, 2, 50_000), maximum_age_ns=0),
         opportunity(1, 0, 1, 30, 2, 50_000)), accounts=(0, 1), as_of=as_of,
        balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),
                  (1, 0, (900_000, 0, 0, 0, 0, 0, 0))),
        fx=(price(1), price(2), price(1)), feedback=5)


def test_transfer_pending_claim_and_delayed_return_feedback_do_not_fund_early_trade():
    pending = run(transfer_graph(as_of=10))
    assert balances(pending)[(0, 0)] == (0, 0, 0, 0, 0, 100_000, 0)
    assert balances(pending)[(1, 0)][0] == 900_000  # Neither wallet is credited early.
    assert pending.native.order_execution.original_fill_count == 0
    returned = run(transfer_graph(as_of=24))
    assert balances(returned)[(0, 0)] == (100_000, 0, 0, 0, 0, 0, 0)
    assert leg(returned, 2)["actor_known_disposition"] == "FINANCIAL_PENDING"
    assert leg(returned, 3)["attempts"] == 0
    assert returned.native.order_execution.command_count == 0
    assert trace_times(returned, "FINANCIAL_EFFECTIVE", 2) == [20]
    assert trace_times(returned, "FINANCIAL_FEEDBACK", 2) == []
    result = run(transfer_graph())
    assert trace_times(result, "FINANCIAL_FEEDBACK", 2) == [25]
    assert trace_times(result, "TRADE_REQUEST", 3) == [25]
    assert fill_times(result) == [30]  # The one-shot opportunity at22 has expired.
    assert balances(result)[(0, 0)] == (0,) * 7
    assert balances(result)[(0, 1)] == (50_000, 0, 0, 0, 0, 0, 0)
    assert balances(result)[(1, 0)][0] == 900_000
    assert flags(result)["quantity_complete"] and flags(result)["lifecycle_complete"]


def redemption_graph(*, as_of=100, paid=True):
    nodes = (
        financial(1, "redeem_request", (0, 1, 0, 100_000, 90, 100_000, 1), rate="2"),
        financial(2, "redeem_accept", (0, 100_000), after=(1,), at=12, reference=1),
    )
    if paid:
        nodes += (
            financial(3, "redeem_payment", (0, 200_000), after=(1, 2), at=30, reference=1),
            PackageTrade(node_id=4, command=command(0, 0, 1, 200_000,
                unit="quote_notional", price=2), after=(3,), resource=resource(3, 0, 200_000)),
        )
    return request((plan(nodes),), (instrument(0, 1, 0),),
        (opportunity(0, 0, 1, 40, 2, 100_000),), as_of=as_of,
        balances=((0, 0, (0,) * 7), (0, 1, (100_000, 0, 0, 0, 0, 0, 0))),
        fx=(price(1), price(2), price(1)), feedback=5)


def test_applied_redemption_children_do_not_complete_an_unpaid_settlement_claim():
    result = run(redemption_graph(as_of=20, paid=False))
    assert balances(result)[(0, 0)] == (0, 0, 0, 0, 0, 200_000, 0)
    assert balances(result)[(0, 1)] == (0,) * 7
    assert result.nav == pytest.approx(20.0)  # Receivable value is not cash.
    assert all(leg(result, node)["actor_known_disposition"] == "APPLIED" for node in (1, 2))
    assert flags(result)["quantity_complete"]
    assert not flags(result)["lifecycle_complete"]
    assert result.native.lifecycle_status == "OUTSTANDING_OR_CENSORED"
    assert result.native.carry_outstanding


def test_redemption_cash_is_physical_before_client_receipt_but_dependent_order_waits():
    before = run(redemption_graph(as_of=20))
    assert balances(before)[(0, 0)] == (0, 0, 0, 0, 0, 200_000, 0)
    assert leg(before, 4)["attempts"] == 0
    paid = run(redemption_graph(as_of=32))
    assert balances(paid)[(0, 0)] == (200_000, 0, 0, 0, 0, 0, 0)
    assert leg(paid, 3)["actor_known_disposition"] == "FINANCIAL_PENDING"
    assert leg(paid, 4)["attempts"] == 0
    assert not flags(paid)["quantity_complete"] and not flags(paid)["lifecycle_complete"]
    result = run(redemption_graph())
    assert trace_times(result, "FINANCIAL_EFFECTIVE", 3) == [30]
    assert trace_times(result, "FINANCIAL_FEEDBACK", 3) == [35]
    assert trace_times(result, "TRADE_REQUEST", 4) == [35]
    assert fill_times(result) == [40]
    assert balances(result)[(0, 0)] == (0,) * 7
    assert balances(result)[(0, 1)] == (100_000, 0, 0, 0, 0, 0, 0)
    assert leg(result, 4)["requested_count"] == 200_000
    assert flags(result)["quantity_complete"] and flags(result)["lifecycle_complete"]
