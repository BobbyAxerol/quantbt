"""Frozen synthetic Dynamic Grid contrasts through the public financial route."""
from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.adapters.client_conditional import ClientConditionalOrdersV1
from quantbt.contracts.information import InformationViewV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmTrailing, ExecutionAlgorithmBundle, TrailingDistance
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, commands, orders, reports, task
from tests.liquidity_q12109.test_public_depth import place as spot_order, request as spot_request, run as run_spot

from .test_modeled_immediate_match_frontier import _fills, _quote
from .test_native_maintenance_price_grid import _simulate
from .test_oma_campaign_entry_slots import cancel, denials, place, tape
from .test_oma_client_conditional import KEY, condition, revision
from .test_oma_ordinary_margin import gross
from .test_physical_action_partial_cancel import _order_state


@pytest.mark.parametrize("cash,fee,accepted", [
    (10000, 0, 2), (20000, 0, 4), (30000, 0, 6), (20000, 1, 3),
])
def test_frozen_grid_funds_only_the_literal_opening_margin_and_fee_boundary(cash, fee, accepted):
    entries = tuple(place(identity, 2, identity, lots=250) for identity in range(1, 16))
    raw = tape(entries, horizon=25).financial
    bundle = raw.order_bundle
    if fee:
        charge = OrderExecutionFee(currency=1, basis="native_per_lot", rate="0", minimum_count=fee)
        instrument, = bundle.instruments
        bundle = replace(bundle, instruments=(replace(instrument, maker_fees=(charge,), taker_fees=(charge,)),))
    result = _simulate(FinancialExecutionRequestV1(financial=replace(
        raw, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),), order_bundle=bundle)))
    assert [row["order_id"] for row in reports(result) if row["report_kind"] == 1] == list(range(1, accepted + 1))
    assert [row["order_id"] for row in reports(result) if row["report_kind"] == 2] == list(range(accepted + 1, 16))
    assert all(_order_state(result, identity)[:2] == (0, 250) for identity in range(1, accepted + 1))
    assert _fills(result) == []
    assert result.financial_audit_page("account.fees", 0)["rows"] == []
    assert result.nav == cash


@pytest.mark.parametrize("arm,threshold,first_clock,expected_fills", [
    ("conditional", 100, 10, [(1, 14, 99)]),
    ("hybrid", 100, 10, [(1, 9, 100), (2, 14, 99)]),
    ("preactivation", 99, 3, [(1, 9, 100), (2, 9, 100)]),
])
def test_grid_policies_share_the_same_bounce_tape_with_different_eligible_arrivals(
    arm, threshold, first_clock, expected_fills,
):
    early = (place(1, 2, 1),) if arm == "hybrid" else ()
    quotes = (_quote(100, 9, 1, 20, 100), _quote(101, 12, 1, 20, 105), _quote(102, 14, 1, 10, 99))
    raw = tape(early, quotes, maximum=2, horizon=25).financial
    profile = replace(raw.order_bundle.profile, maximum_commands_per_callback=16)
    bundle = replace(raw.order_bundle, decision_times=(2, 3, 10, 13), profile=profile)
    request = FinancialExecutionRequestV1(financial=replace(raw, order_bundle=bundle))
    view = InformationViewV1((KEY,), (
        revision("below", 98, 1, 1, 1),
        revision("approach", 99, 3, 3, 3),
        revision("touch", 100, 4, 5, 10),
    ), "oma08-registered-synthetic-grid")
    start = 2 if arm == "hybrid" else 1
    strategy = ClientConditionalOrdersV1(tuple(
        replace(condition(identity, activation="cross"), trigger_ticks=threshold,
                order=place(identity, 0, identity).command)
        for identity in range(start, 16)
    ))
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust", profile="audit",
                                           accounting_backend="native_currency_v1")
    result = endpoint.simulate(financial_request=request, strategy=strategy, information_view=view)
    proposals = commands(result)
    assert len(proposals) == 15
    assert {row["requested_at"] for row in proposals if row["order_id"] >= start} == {first_clock}
    assert set(denials(result)) == set(range(3, 16))
    assert [(row[0], row[2], int(row[4])) for row in _fills(result)] == expected_fills
    assert {row["order_id"] for row in orders(result)} == {1, 2}


def test_grid_campaign_cannot_promise_a_cap_on_an_independent_native_order_policy():
    root = tape((), maximum=2)
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5))
    native = ExecutionAlgorithmBundle(tasks=(task(policy, locus="native"),))
    with pytest.raises(ValueError, match="exclusive ordinary modeled order ownership"):
        replace(root.financial.order_bundle, algorithm_bundle=native)


def test_rolling_funded_subset_releases_only_on_the_cancellation_receipt():
    scheduled = (place(1, 1, 1, price=90), place(2, 1, 2, price=90), cancel(50, 1, 6))
    market = (_quote(100, 11, 1, 10, 100), _quote(101, 15, 1, 10, 100))
    request = tape(scheduled, market, maximum=2, cancel_latency_ns=3, feedback_latency_ns=3)

    class RollOnReceipt:
        def __init__(self):
            self.sent = False

        def on_order_event(self, context):
            observed = context.observations
            canceled = any(ids[1] == 1 and codes[0] == 7 for ids, codes in zip(
                observed.received_report_ids.reshape(-1, 6),
                observed.received_report_codes.reshape(-1, 2), strict=True))
            if canceled and not self.sent:
                self.sent = True
                return (place(3, 0, 3).command,)
            return None

    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust", profile="audit",
                                           accounting_backend="native_currency_v1")
    result = endpoint.simulate(financial_request=request, strategy=RollOnReceipt())
    rolled, = [row for row in commands(result) if row["order_id"] == 3]
    assert rolled["requested_at"] == 12
    accepted, = [row for row in reports(result) if row["order_id"] == 3 and row["report_kind"] == 1]
    assert accepted["economic_at"] == 14
    assert [(row[0], row[2], row[3]) for row in _fills(result)] == [(3, 15, 10)]
    assert _order_state(result, 2)[:2] == (0, 10)


@pytest.mark.parametrize("cancel_at,expected_count_ns", [(9, 175000), (12, 250000)])
def test_same_grid_limit_measures_held_quote_time_up_to_effective_cancel(cancel_at, expected_count_ns):
    rooted = spot_request((), (spot_order(1, 2, price=100, lots=250), cancel(2, 1, cancel_at)),
                          balances=30000, feedback_latency=3)
    prefix = run_spot(replace(rooted, as_of=6, order_bundle=replace(
        rooted.order_bundle, scheduled_commands=(rooted.order_bundle.scheduled_commands[0],))))
    assert balances(prefix)[(0, 0)][:2] == (5000, 25000)
    result = run_spot(rooted)
    accepted, = [row for row in reports(result) if row["report_kind"] == 1]
    canceled, = [row for row in reports(result) if row["report_kind"] == 7]
    assert (accepted["economic_at"], canceled["economic_at"], canceled["received_at"]) == (2, cancel_at, cancel_at + 3)
    assert balances(prefix)[(0, 0)][1] * (canceled["economic_at"] - accepted["economic_at"]) == expected_count_ns
    assert balances(result)[(0, 0)][:2] == (30000, 0)


def test_overnight_funding_and_mark_revalue_actual_inventory_with_a_grid_order_still_working():
    due = 8 * 3_600_000_000_000
    events = (
        CarryEvent(1001, "funding_entitlement", (0, 0, 10), due - 1, due - 1, 1001, 0, reference="100"),
        CarryEvent(1002, "funding_payment", (1001,), due, due, 1002, 0,
                   rate="0.01", received_at=due + 3, causes=(1001,)),
        CarryEvent(1003, "mark", (0, due + 10), due + 1, due + 1, 1003, 0, reference="90"),
    )
    root = gross((place(1, 1, 1),), opening_lots=10, horizon=due + 10).financial
    # This route accepts a separate final reporting risk snapshot. Bind it
    # to the same available mark while leaving opening admission at 100.
    terminal_mark = replace(root.marks[0], value=90., economic_at=due + 1, available_at=due + 1)
    risk = replace(root.risk_request, frame=replace(root.risk_request.frame, marks=(terminal_mark,)))
    result = _simulate(FinancialExecutionRequestV1(financial=replace(
        root, carry_bundle=CarryBundle(events), risk_request=risk)))
    assert result.financial_audit_page("carry.funding_payments", 0)["rows"] == [
        {"payment_id": 1002, "entitlement": 1001, "amount": -10, "revision": 0},
    ]
    actual, = result.native.risk_summary()["actual"]["units"]
    assert actual["nav"] == result.nav == 19890
    assert (actual["initial_margin"], actual["maintenance_margin"]) == (180, 45)
    assert _order_state(result, 1)[:2] == (0, 10)
    assert _fills(result) == []
