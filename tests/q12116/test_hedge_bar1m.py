"""BAR1M closes and publishes on the native physical-side ledger."""
from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts.bar1m import Bar1MFundingInputsV1
from quantbt.contracts.contingent import LevelSpecV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_hedge import (
    BAR1M_CAPABILITY, funding_entitlement_by_side, hedge_order_sides, maintenance_by_side,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.core.risk import MarginParameters
from quantbt.planning.bar1m import prepare_bar1m_close

from .test_oma_bar1m_active_maintenance import (
    C2, C3, END, ENTRY, MANDATE_AT, ORDINARY_AT, PRE_RECEIPT, REDUCTION, SECOND, ZERO,
    _clock, _rows, active_request, actual_health, derivative_bundle, endpoint, facts, fills,
    maintenance_inputs, place, reports,
)
from .test_oma_bar1m_multi_close import C4

SHORT = 31
FIXING = C2 + 22 * SECOND
PAYMENT = C2 + 23 * SECOND
PUBLICATION = C3 + 25
CALLER = "quantbt.test.bar1m_hedge.v1"
COVER, SECOND_COVER, COVER_UPDATE = 32, 33, 62
COVER_FIRST, COVER_NEXT = C2 + 46 * SECOND, C3 + 26 * SECOND
COVER_TOUCH = C3 + 34 * SECOND


class HedgeActor:
    def __init__(self, views=None):
        self.views = [] if views is None else views

    def on_order_event(self, context):
        at = context.received_at
        self.views.append([
            at, context.known_position_count_by_side(0, 0, "long"),
            context.known_position_count_by_side(0, 0, "short"),
            context.known_balance_count(0, 1, 0),
        ])
        if at == ORDINARY_AT:
            context.submit(place(SHORT, at, lots=6, side=-1, price=110).command)


def funding_pair(side, fixing_id, payment_id, sequence):
    # The signed lots hint differs from actual lots to exercise entitlement.
    fixing = CarryEvent(fixing_id, "funding_entitlement", (0, 0, 97), FIXING, FIXING,
                        18_000, sequence, reference="100", received_at=FIXING + 1)
    payment = CarryEvent(payment_id, "funding_payment", (fixing_id,), PAYMENT - 1, PAYMENT,
                         18_001, sequence, rate="0.01", received_at=PUBLICATION,
                         causes=(fixing_id,))
    return Bar1MFundingInputsV1(entitlement=funding_entitlement_by_side(fixing, side), payment=payment)


def scenario(*, collateral=0, with_funding=True, mark="65"):
    base = active_request().financial
    orders = base.order_bundle
    task, = orders.algorithm_bundle.tasks
    setup = hedge_order_sides(
        account=0, symbol=0, started_at=orders.started_at,
        sides=((SHORT, "short"), (REDUCTION, "long"), *(
            (order, "long") for order in range(ENTRY, ENTRY + task.maximum_actions)
        )),
    )
    risk = orders.initial_risk
    trader = replace(risk.profiles[0], margin=MarginParameters(.05, .01))
    profiles = (trader, replace(trader, account=1)) if collateral else (trader,)
    accounts = (0, 1) if collateral else (0,)
    balances = ((0, 1, (85, *ZERO[1:])),)
    if collateral:
        balances += ((1, 1, (collateral, *ZERO[1:])),)
    request = FinancialExecutionRequestV1(financial=replace(
        base, accounts=accounts, opening_balances=balances, carry_bundle=CarryBundle((setup,)),
        order_bundle=replace(orders, initial_risk=replace(risk, profiles=profiles)),
        risk_request=replace(base.risk_request, profiles=profiles),
    ))
    inputs = maintenance_inputs(depth=2, future_high="110", first_mark=mark, future_mark=mark)
    active = inputs.active_maintenance
    quote, = active.executable_quotes
    quote = replace(quote, event=replace(quote.event, price_ticks=83))
    mandate = maintenance_by_side(active.maintenance, "long")
    if with_funding:
        # Reverse event IDs relative to bill sequence to exercise source ordering.
        long = funding_pair("long", 921, 914, 1)
        short = funding_pair("short", 920, 915, 0)
        mandate = replace(mandate, causes=(*mandate.causes, 915, 914))
        active = replace(active, funding=short, additional_funding=(long,))
    assert PAYMENT < MANDATE_AT
    return request, replace(inputs, cross_margin_pool_id=71 if collateral else None,
                            active_maintenance=replace(active, executable_quotes=(quote,), maintenance=mandate))


def simulate(request, inputs, feedback):
    actor = HedgeActor()
    result = endpoint().simulate(financial_request=request, market_inputs=inputs, strategy=actor,
                                 feedback_policy=feedback)
    return result, actor


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("collateral", (0, 20), ids=("isolated", "shared-pool"))
def test_bar1m_hedge_funding_and_maintenance_respect_physical_side(feedback, collateral):
    request, inputs = scenario(collateral=collateral)
    result, actor = simulate(request, inputs, feedback)
    assert result.metadata["bar1m_close_v1"]["native_physical_hedge"] == BAR1M_CAPABILITY
    material = fills(result)
    assert [(row["order_id"], row["fill_price_ticks"], row["fill_delta_lots"]) for row in material] == [
        (ENTRY, 100, 10), (SHORT, 110, 6), *([] if collateral else [(REDUCTION, 83, 2)]),
    ]
    assert all(_clock(row) == (C3, C3, PUBLICATION) for row in material)
    assert [row["count"] for row in _rows(result, "account.fees")] == [2] * len(material)
    payments = _rows(result, "carry.funding_payments")
    assert {row["payment_id"]: row["amount"] for row in payments} == {914: -10, 915: 6}
    positions = _rows(result, "account.terminal_positions")
    assert {(row["position_side"], row["lots"]) for row in positions} == {
        ("long", 10 if collateral else 8), ("short", -6),
    }
    assert [row["available"] for row in _rows(result, "account.terminal_balances")] == (
        [77, collateral] if collateral else [41]
    )
    assert all(view[1:3] == [0, 0] for view in actor.views if view[0] <= PRE_RECEIPT)
    assert actor.views[-1][1:] == ([10, -6, 77] if collateral else [8, -6, 41])
    if not collateral:
        assert actual_health(result) == pytest.approx((62, 18.2, 0))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", (FIXING, PRE_RECEIPT), ids=("pre-payment", "pre-receipt"))
def test_bar1m_hedge_restores_committed_ledger_and_delayed_observations(feedback, cutoff):
    request, inputs = scenario()
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    expected, expected_actor = simulate(request, inputs, feedback)
    actor = HedgeActor()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        assert all(view[1:3] == [0, 0] for view in actor.views)
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
        assert actor.views == expected_actor.views

    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER,
    )
    with cold:
        actor = HedgeActor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert facts(cold.result(finalize=True)) == facts(expected)
        assert actor.views == expected_actor.views


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_bar1m_hedge_amends_the_short_leg_at_the_remaining_path(feedback, path):
    from .test_oma_bar1m_active_maintenance import CANCEL_AT

    class AmendShort(HedgeActor):
        def on_order_event(self, context):
            if context.received_at == ORDINARY_AT:
                context.submit(place(SHORT, ORDINARY_AT, lots=7, side=-1, price=120).command)
            elif context.received_at == CANCEL_AT:
                context.submit(OrderExecutionCommand(
                    command_id=40, order_id=SHORT, action="amend", revision_id=2,
                    demand_count=6, demand_unit="lots", price_ticks=110,
                ))

    request, inputs = scenario(collateral=20, with_funding=False, mark="100")
    result = endpoint().simulate(financial_request=request, market_inputs=replace(inputs, modeled_path=path),
                                 strategy=AmendShort(), feedback_policy=feedback)
    assert [(row["order_id"], row["fill_price_ticks"], row["fill_delta_lots"]) for row in fills(result)] == [
        (ENTRY, 100, 10), (SHORT, 110, 6),
    ]
    short_reports = [row for row in reports(result) if row["order_id"] == SHORT]
    assert [(row["revision_id"], row["fill_delta_lots"]) for row in short_reports
            if row["fill_delta_lots"] > 0] == [(2, 6)]
    assert all(row["order_id"] != REDUCTION for row in reports(result))


class CoverActor:
    def __init__(self, schedule, submitted=()):
        self.schedule = dict(schedule)
        self.submitted = set(submitted)

    def on_order_event(self, context):
        at = context.received_at
        if at in self.schedule and at not in self.submitted:
            context.submit(self.schedule[at])
            self.submitted.add(at)


def cover_command(order_id):
    return replace(place(order_id, 0, lots=2, price=75).command, reduce_only=True)


def cover_case(*, volume="10", second_cover=False):
    root, market = scenario(with_funding=False, mark="100")
    data = root.financial
    orders = data.order_bundle
    bracket, = orders.algorithm_bundle.tasks
    take_profit, = bracket.policy.take_profits
    # Leave the bracket owner active without opening an unrelated protective sell.
    take_profit = replace(take_profit, trigger=LevelSpecV1("distance_ticks", 30),
                          limit=LevelSpecV1("distance_ticks", 35))
    bracket = replace(bracket, policy=replace(bracket.policy, take_profits=(take_profit,)))
    short_sides = ((SHORT, "short"), (COVER, "short"))
    if second_cover:
        short_sides += ((SECOND_COVER, "short"),)
    setup = hedge_order_sides(account=0, symbol=0, started_at=orders.started_at,
        sides=(*short_sides, (REDUCTION, "long"), *(
            (order, "long") for order in range(ENTRY, ENTRY + bracket.maximum_actions))))
    bars = [row.to_dict() for row in market.execution_minutes.rows]
    bars[0]["payload"]["low"] = "90"
    bars[1]["payload"]["volume"] = volume
    orders = replace(orders, algorithm_bundle=replace(orders.algorithm_bundle, tasks=(bracket,)))
    data = replace(data, opening_balances=((0, 1, (1000, *ZERO[1:])),),
                   carry_bundle=replace(data.carry_bundle, events=(setup,)), order_bundle=orders)
    market = replace(market, execution_minutes=derivative_bundle("hedge-standing-cover", (bars,)))
    return data, market


def cover_one_shot_and_restore(data, market, feedback, schedule):
    schedule = ((ORDINARY_AT, place(SHORT, 0, lots=6, side=-1, price=110).command), *schedule)
    orders = data.order_bundle
    decisions = tuple(sorted({*orders.decision_times, *(at for at, _ in schedule)}))
    request = FinancialExecutionRequestV1(financial=replace(data, order_bundle=replace(
        orders, decision_times=decisions)))
    actor = CoverActor(schedule)
    result = endpoint().simulate(financial_request=request, market_inputs=market,
                                 strategy=actor, feedback_policy=feedback)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 25) as source:
        prefix_actor = CoverActor(schedule)
        source.drain(prefix_actor)
        prefix = source.result()
        caller = json.dumps(sorted(prefix_actor.submitted)).encode()
        checkpoint = source.checkpoint(caller_schema=CALLER, caller_state=caller)
    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, restored = Bar1MCloseStreamV1.restore(prepared, packet,
        expected_sha256=checkpoint.fingerprint, caller_schema=CALLER)
    with cold:
        assert restored == caller
        resumed_actor = CoverActor(schedule, json.loads(restored))
        cold.append(END, expected_generation=0)
        cold.drain(resumed_actor)
        resumed = cold.result(finalize=True)
        assert facts(resumed) == facts(result)
        assert resumed.native.modeled_bar_path_fills_v1() == result.native.modeled_bar_path_fills_v1()
        assert resumed_actor.submitted == actor.submitted
    return prefix, result


def assert_cover_ledger(result, expected):
    filled = sum(lots for _, lots, _ in expected)
    material = fills(result)
    assert [(row["order_id"], row["fill_price_ticks"], row["fill_delta_lots"], row["revision_id"])
            for row in material] == [(ENTRY, 100, 10, 1), (SHORT, 110, 6, 1), *(
                (order, 75, lots, revision) for order, lots, revision in expected)]
    assert all(_clock(row) == (C4, C4, C4 + 20) for row in material[2:])
    assert {(row["position_side"], row["lots"], row["realized_native_count"])
            for row in _rows(result, "account.terminal_positions")} == {
                ("long", 10, 0), ("short", -6 + filled, 35 * filled),
            }
    assert [(row["currency"], row["count"]) for row in _rows(result, "account.fees")] == (
        [(1, 2)] * (2 + len(expected)))
    wallet, = _rows(result, "account.terminal_balances")
    assert (wallet["currency"], wallet["available"], wallet["reserved"], wallet["principal"]) == (
        1, 996 + 35 * filled - 2 * len(expected), 0, 0)
    audits = result.native.modeled_bar_path_fills_v1()["rows"][2:]
    assert [row["report_id"] for row in audits] == [row["report_id"] for row in material[2:]]
    assert all("protection" not in row and "maintenance" not in row for row in audits)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("case", ("standing", "arrival", "amend"))
def test_bar1m_ordinary_short_cover_and_revision_survive_a_seal(feedback, case):
    data, market = cover_case()
    schedule = ((COVER_NEXT if case == "arrival" else COVER_FIRST, cover_command(COVER)),)
    if case == "amend":
        change = OrderExecutionCommand(command_id=COVER_UPDATE, order_id=COVER, action="amend",
                                      revision_id=2, demand_unit="lots", demand_count=2)
        schedule += ((COVER_NEXT - data.order_bundle.profile.amend_latency_ns, change),)
    prefix, result = cover_one_shot_and_restore(data, market, feedback, schedule)
    accepted = [row for row in reports(prefix) if row["order_id"] == COVER]
    assert [(row["report_kind"], row["working_count"]) for row in accepted] == (
        [] if case == "arrival" else [(1, 2)])
    assert_cover_ledger(result, [(COVER, 2, 2 if case == "amend" else 1)])
    if case == "amend":
        changed, = [row for row in reports(result) if row["command_id"] == COVER_UPDATE and row["report_kind"] == 9]
        fill = fills(result)[-1]
        assert (changed["revision_id"], changed["working_count"], _clock(changed)) == (2, 2, (C4, C4, C4 + 20))
        assert changed["report_id"] < fill["report_id"]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("delta,filled", ((-1, False), (0, True), (1, True)),
                         ids=("before-touch", "at-touch", "after-touch"))
def test_bar1m_standing_short_cover_touch_precedes_same_tick_cancel(feedback, delta, filled):
    data, market = cover_case()
    # The second minute moves from 110 to 60 during its second 20-second segment.
    cancel_at = COVER_TOUCH + delta - data.order_bundle.profile.cancel_latency_ns
    cancel = OrderExecutionCommand(command_id=COVER_UPDATE, order_id=COVER, action="cancel")
    _, result = cover_one_shot_and_restore(data, market, feedback,
        ((COVER_FIRST, cover_command(COVER)), (cancel_at, cancel)))
    assert_cover_ledger(result, [(COVER, 2, 1)] if filled else [])
    canceled, = [row for row in reports(result) if row["command_id"] == COVER_UPDATE and row["report_kind"] == 7]
    assert (canceled["report_kind"], canceled["filled_count"], canceled["terminal_unfilled_count"],
            _clock(canceled)) == (7, 2 if filled else 0, 0 if filled else 2, (C4, C4, C4 + 20))
    if filled:
        assert fills(result)[-1]["report_id"] < canceled["report_id"]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_bar1m_standing_short_covers_share_capacity_in_native_priority_order(feedback):
    data, market = cover_case(volume="3", second_cover=True)
    _, result = cover_one_shot_and_restore(data, market, feedback,
        ((COVER_FIRST, cover_command(COVER)), (COVER_FIRST + SECOND, cover_command(SECOND_COVER))))
    assert_cover_ledger(result, [(COVER, 2, 1), (SECOND_COVER, 1, 1)])
    assert (fills(result)[-1]["working_count"], fills(result)[-1]["terminal_unfilled_count"]) == (1, 0)


def test_bar1m_hedge_keeps_mandate_and_bracket_order_ids_bound_to_sides():
    from quantbt.contracts._shared import ContractError

    request, inputs = scenario(with_funding=False)
    root = request.financial
    setup, = root.carry_bundle.events
    side_at = setup.payload.index(ENTRY, 2) + 1
    payload = (*setup.payload[:side_at], 2, *setup.payload[side_at + 1:])
    with pytest.raises(ContractError, match="bracket parent and child"):
        FinancialExecutionRequestV1(financial=replace(
            root, carry_bundle=CarryBundle((replace(setup, payload=payload),)),
        ))

    active = inputs.active_maintenance
    wrong = replace(active.maintenance, payload=(*active.maintenance.payload[:7], 2))
    with pytest.raises(ValueError, match="maintenance authority does not match"):
        simulate(request, replace(inputs, active_maintenance=replace(active, maintenance=wrong)),
                 FEEDBACK_POLICIES[0])
