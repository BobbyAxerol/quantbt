"""Literal clocks and wallet oracles for composed BAR1M pooled closeout."""

from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.contracts.bar1m import Bar1MCollateralFXInputsV1, Bar1MExecutableQuoteV1, Bar1MPooledMaintenancePriorityV1
from quantbt.contracts.data import DataIntervalV1
from quantbt.contracts.point_risk import PointRiskSourceBindingV1
from quantbt.core.financial_hedge import BAR1M_POOL_MULTI_DELAY_CAPABILITY, hedge_order_sides
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import (
    BAR1M_COLLATERAL_FX_CAPABILITY, BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY,
    BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY, BAR1M_MULTI_SETTLEMENT_CAPABILITY,
    BAR1M_POOLED_PRIORITY_CAPABILITY,
)
from quantbt.core.risk import BAR1M_EXPANDED_POOL_CAPABILITY
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.contracts.test_oma_minute_resolution import START, bundle, row

from .test_hedge_bar1m_extension import LATER
from .test_hedge_bar1m_pool_roster import (
    PoolActor, SECOND_ARRIVAL_ORDER, SECOND_DETECTION_ORDER, SECOND_TRADER_ORDER, pool_case,
)
from .test_modeled_immediate_match_frontier import _quote
from .test_oma_bar1m_active_maintenance import C3, END, MINUTE, SECOND, _clock, _rows, derivative_bundle, endpoint, facts, fills
from .test_oma_bar1m_coherent_cross_market import HEDGE_BASE, CrossActor
from .test_oma_bar1m_cross_pool_delayed_maintenance import ARRIVAL_ORDER, C4, C5, END as CROSS_END, delayed_pool_case

SECOND_SETTLEMENT = "asset-usdc"
SECOND_FX = 820


def two_latches(*, first_depth, shared_quote=False):
    root, market = pool_case()
    data = root.financial
    first, _ = data.carry_bundle.events
    second = hedge_order_sides(account=1, symbol=0, started_at=data.order_bundle.started_at,
        sides=((SECOND_TRADER_ORDER, "long"), (SECOND_DETECTION_ORDER, "long"),
               (SECOND_ARRIVAL_ORDER, "long")), binding_index=1)
    active = market.active_maintenance
    detect, arrive = active.checks
    first_quote, = active.executable_quotes
    first_quote = replace(first_quote, event=replace(first_quote.event, lots=first_depth))
    original = first_quote.event
    quote = replace(_quote(99, original.economic_at, -1, 1, 83), available_at=original.available_at,
                    received_at=original.received_at, maximum_age_ns=original.maximum_age_ns)
    second_quote = Bar1MExecutableQuoteV1(event=quote, known_at=first_quote.known_at,
                                         source_record_id="pooled-second-independent-quote")
    next_detect = replace(detect, payload=(1, 0, SECOND_DETECTION_ORDER, SECOND_DETECTION_ORDER,
        SECOND_DETECTION_ORDER, 1, 83, 611, arrive.available_at + 2),
        event_id=610, source_id=10610, economic_at=detect.economic_at + 2,
        available_at=detect.available_at + 2, received_at=detect.received_at + 2)
    next_arrive = replace(arrive, payload=(1, 0, SECOND_ARRIVAL_ORDER, SECOND_ARRIVAL_ORDER,
        SECOND_ARRIVAL_ORDER, 1, 83, 1), event_id=611, source_id=10610,
        economic_at=arrive.economic_at + 2, available_at=arrive.available_at + 2,
        received_at=arrive.received_at + 2, causes=tuple(
            next_detect.event_id if cause == detect.event_id
            else (original.event_id if shared_quote else quote.event_id) if cause == original.event_id
            else cause for cause in arrive.causes))
    active = replace(active, additional_checks=(next_detect, arrive, next_arrive),
                     executable_quotes=(first_quote,) if shared_quote else (first_quote, second_quote))
    root = FinancialExecutionRequestV1(financial=replace(
        data, carry_bundle=replace(data.carry_bundle, events=(first, second))))
    return root, replace(market, active_maintenance=active)


def cold_result(prepared, actor_type, prefix_at, end):
    actor = actor_type()
    with Bar1MCloseStreamV1(prepared, horizon=prefix_at) as prefix:
        prefix.drain(actor)
        packet = prefix.checkpoint(caller_schema="test.bar1m.pool.composition", caller_state=json.dumps(actor.views).encode())
        prefix.append(end, expected_generation=0)
        prefix.drain(actor)
        warm = prefix.result(finalize=True)
    owner, state = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint,
                                              caller_schema="test.bar1m.pool.composition")
    with owner:
        actor = actor_type(json.loads(state))
        owner.append(end, expected_generation=0)
        owner.drain(actor)
        restored = owner.result(finalize=True)
        assert facts(restored) == facts(warm)
        return restored


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("first_depth,cash,exits", (
    (2, (45, 22), ((LATER, 2),)),
    (1, (62, 3), ((LATER, 1), (SECOND_ARRIVAL_ORDER, 1))),
))
def test_two_overlapping_latches_recheck_shared_pool_after_each_actual_posting(feedback, first_depth, cash, exits):
    root, market = two_latches(first_depth=first_depth)
    prepared = prepare_bar1m_close(root, market, feedback_policy=feedback)
    assert BAR1M_POOL_MULTI_DELAY_CAPABILITY in prepared.request.handshake.required_capabilities
    result = endpoint().simulate(financial_request=root, market_inputs=market, strategy=PoolActor(),
                                 feedback_policy=feedback)
    seal = C3 + MINUTE
    delayed = [row for row in fills(result) if _clock(row)[0] == seal]
    assert tuple((row["order_id"], row["fill_delta_lots"]) for row in delayed) == exits
    assert all(_clock(row) == (seal, seal, seal + 20) for row in delayed)
    assert tuple(row["available"] for row in _rows(result, "account.terminal_balances")) == cash
    rows = result.native.modeled_bar_path_fills_v1()["rows"]
    quotes = [row["maintenance"]["quote_event_id"] for row in rows if "maintenance" in row]
    assert quotes == [quote.event.event_id for quote in market.active_maintenance.executable_quotes[:len(exits)]]
    assert facts(cold_result(prepared, PoolActor, C3 + 10, END)) == facts(result)


def test_two_latches_cannot_reuse_one_executable_quote():
    root, market = two_latches(first_depth=1, shared_quote=True)
    with pytest.raises(ValueError, match="a quote can fund at most one maintenance mandate"):
        prepare_bar1m_close(root, market, feedback_policy=FEEDBACK_POLICIES[0])


def two_settlements(*, late=False):
    request, market = delayed_pool_case()
    component = request.financial
    book = component.order_bundle
    left, right = book.instruments
    fee, = right.maker_fees
    fee = replace(fee, currency=2)
    left_instrument, right_instrument = component.instruments
    initial = book.initial_risk
    fx = (*component.fx, replace(component.fx[1], value=3.))
    profiles = tuple(replace(profile, collateral=(*profile.collateral,
        replace(next(item for item in profile.collateral if item.currency == 1), currency=2)))
        for profile in initial.profiles)
    initial = replace(initial, profiles=profiles, frame=replace(initial.frame, fx=fx))
    terminal = replace(component.risk_request, profiles=profiles, frame=replace(component.risk_request.frame, fx=fx))
    component = replace(component, currencies=(*component.currencies, component.currencies[1]), fx=fx,
        instruments=(left_instrument, replace(right_instrument, settlement=2)),
        opening_balances=((0, 1, (170, 0, 0, 0, 0, 0, 0)), (1, 1, (10, 0, 0, 0, 0, 0, 0)),
                          (0, 2, (25, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(book, initial_risk=initial, instruments=(left, replace(right, maker_fees=(fee,), taker_fees=(fee,)))),
        risk_request=terminal)
    request = FinancialExecutionRequestV1(financial=component)
    cross = market.cross_market
    points = cross.mark_points
    marks = tuple(source.to_dict() for source in points.source.rows)
    index_rows = []
    for index in range(3):
        at = points.risk_interval.start_ns + index * MINUTE
        record = row("second-settlement-index", 0, at, at + MINUTE, index=index, price="3",
                     kind="fx", role="conversion", unit="report_per_quote", clock_role="financial_assessment")
        available = at + (10 * SECOND if late and index == 2 else 2)
        record.update(instrument_id=cross.instrument_id, available_ns=available, received_ns=available + 3)
        index_rows.append(record)
    source = bundle("two-settlement-hedge-points", (marks, tuple(index_rows)))
    bindings = (replace(points.bindings[0], requirement=source.request.requirements[0]),
                PointRiskSourceBindingV1(requirement=source.request.requirements[1], native_id=2,
                    first_event_id=SECOND_FX, first_revision=2, source_id=10_820))
    tape = derivative_bundle("second-wallet-bars", (tuple(source.to_dict() for source in cross.execution_minutes.rows),),
                             assets=(HEDGE_BASE, SECOND_SETTLEMENT))
    cross = replace(cross, quote_asset_id=SECOND_SETTLEMENT, execution_minutes=tape,
                    mark_points=replace(points, source=source, bindings=bindings))
    active = market.active_maintenance
    detection, arrival = active.checks
    active = replace(active, maintenance=replace(detection, causes=(*detection.causes, SECOND_FX + 1)),
                     additional_checks=(replace(arrival, causes=(*arrival.causes, SECOND_FX + 2)),))
    return request, replace(market, active_maintenance=active, cross_market=cross)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_two_settlement_fx_points_price_the_same_pool_and_post_fees_to_each_wallet(feedback):
    request, market = two_settlements()
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert BAR1M_MULTI_SETTLEMENT_CAPABILITY in prepared.request.handshake.required_capabilities
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=CrossActor(),
                                 feedback_policy=feedback)
    liquidation, = [row for row in fills(result) if row["order_id"] == ARRIVAL_ORDER]
    assert (liquidation["fill_delta_lots"], liquidation["fill_price_ticks"], _clock(liquidation)) == (
        4, 95, (C5, C5, C5 + 20))
    assert {(row["account"], row["currency"]): row["available"]
            for row in _rows(result, "account.terminal_balances")} == {(0, 1): 146, (0, 2): 23, (1, 1): 10}
    assert [(row["currency"], row["count"]) for row in _rows(result, "account.fees")] == [(2, 2), (1, 2), (1, 2)]
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert (pool["nav"], pool["maintenance_margin"], pool["maintenance_shortfall"]) == pytest.approx((-39, 43.8, 82.8))
    assert facts(cold_result(prepared, CrossActor, C4 + 20, CROSS_END)) == facts(result)


def test_late_second_settlement_fx_cannot_authorize_arrival():
    request, market = two_settlements(late=True)
    with pytest.raises(ValueError, match="BAR1M_RISK_CAUSAL_ORDER"):
        prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])


def two_settlements_two_latches(*, recovered=False, share_quote=False):
    request, market = two_settlements()
    if recovered:
        data = request.financial
        primary, *rest = data.opening_balances
        primary = (*primary[:2], (220, *primary[2][1:]))
        request = replace(request, financial=replace(data, opening_balances=(primary, *rest)))
    active = market.active_maintenance
    detection, arrival = active.checks
    quoted, = active.executable_quotes
    second_quote = replace(
        quoted, source_record_id="independent-second-cross-pool-quote",
        event=replace(_quote(101, quoted.event.economic_at, -1, 3, 95),
                      available_at=quoted.event.available_at, received_at=quoted.event.received_at,
                      maximum_age_ns=quoted.event.maximum_age_ns),
    )
    second_detection = replace(detection, event_id=910, source_id=10910,
        economic_at=detection.economic_at + 2, available_at=detection.available_at + 2,
        received_at=detection.received_at + 2,
        payload=(*detection.payload[:2], 602, 602, 602, 3, 95, 911, arrival.available_at + 2))
    second_arrival = replace(arrival, event_id=911, source_id=10911,
        economic_at=arrival.economic_at + 2, available_at=arrival.available_at + 2,
        received_at=arrival.received_at + 2, payload=(*arrival.payload[:2], 302, 302, 302, 3, 95),
        causes=tuple(910 if cause == detection.event_id else
                     second_quote.event.event_id if cause == quoted.event.event_id and not share_quote else cause
                     for cause in arrival.causes))
    active = replace(active, additional_checks=(second_detection, arrival, second_arrival),
                     executable_quotes=(quoted,) if share_quote else (quoted, second_quote))
    return request, replace(market, active_maintenance=active)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("recovered", (False, True))
def test_two_settlement_pool_rechecks_each_ioc_with_independent_quote_and_wallet_fx(feedback, recovered):
    request, market = two_settlements_two_latches(recovered=recovered)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert {BAR1M_MULTI_SETTLEMENT_CAPABILITY, BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY} <= set(
        prepared.request.handshake.required_capabilities)
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=CrossActor(),
                                 feedback_policy=feedback)
    sells = [row for row in fills(result) if row["order_id"] in (ARRIVAL_ORDER, 302)]
    assert [(row["order_id"], row["fill_delta_lots"]) for row in sells] == (
        [(ARRIVAL_ORDER, 4)] if recovered else [(ARRIVAL_ORDER, 4), (302, 3)])
    assert all(_clock(row) == (C5, C5, C5 + 20) for row in sells)
    cash = {(row["account"], row["currency"]): row["available"]
            for row in _rows(result, "account.terminal_balances")}
    assert cash == {(0, 1): 196 if recovered else 129, (0, 2): 23, (1, 1): 10}
    fees = [(row["currency"], row["count"]) for row in _rows(result, "account.fees")]
    assert fees == [(2, 2), (1, 2), (1, 2)] + ([] if recovered else [(1, 2)])
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert (pool["nav"], pool["maintenance_margin"], pool["maintenance_shortfall"]) == pytest.approx(
        (61, 43.8, 0.) if recovered else (-13, 38.4, 51.4))
    assert facts(cold_result(prepared, CrossActor, C4 + 20, CROSS_END)) == facts(result)


def test_two_settlement_pool_refuses_one_quote_for_two_arrivals():
    request, market = two_settlements_two_latches(share_quote=True)
    with pytest.raises(ValueError, match="a quote can fund at most one maintenance mandate"):
        prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])


def test_one_funding_payment_precedes_both_iocs_in_the_two_settlement_pool():
    from .test_oma_bar1m_cross_pool_funding import ENTITLEMENT, PAYMENT, funded_case

    request, market = two_settlements_two_latches()
    _, funded = funded_case()
    active = market.active_maintenance
    second_detection, first_arrival, second_arrival = active.additional_checks
    market = replace(market, active_maintenance=replace(
        active, funding=funded.active_maintenance.funding, additional_checks=(
            second_detection, replace(first_arrival, causes=(*first_arrival.causes, PAYMENT)),
            replace(second_arrival, causes=(*second_arrival.causes, PAYMENT)),
        )))
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=CrossActor(),
                                 feedback_policy=FEEDBACK_POLICIES[0])
    assert _rows(result, "carry.funding_payments") == [
        dict(payment_id=PAYMENT, entitlement=ENTITLEMENT, amount=-9, revision=0),
    ]
    assert [row["available"] for row in _rows(result, "account.terminal_balances")
            if row["account"] == 0] == [120, 23]
    assert [row["fill_delta_lots"] for row in fills(result) if row["order_id"] in (ARRIVAL_ORDER, 302)] == [4, 3]


def ranked_shared_depth(*, depth, reverse=False, simultaneous=True, first_limit=95, first_maximum_lots=4):
    request, market = two_settlements_two_latches(share_quote=True)
    active = market.active_maintenance
    second_detection, first, second = active.additional_checks
    first = replace(first, payload=(*first.payload[:5], first_maximum_lots, first_limit))
    detection = active.maintenance
    detection = replace(detection, payload=(
        *detection.payload[:5], first_maximum_lots, first_limit, *detection.payload[7:],
    ))
    if simultaneous:
        second = replace(second, economic_at=first.economic_at, available_at=first.available_at,
                         received_at=first.received_at)
        second_detection = replace(second_detection, payload=(*second_detection.payload[:-1], second.available_at))
    ranked = (second.event_id, first.event_id) if reverse else (first.event_id, second.event_id)
    (quote,) = active.executable_quotes
    active = replace(active, maintenance=detection, additional_checks=(second_detection, first, second),
        executable_quotes=(replace(quote, event=replace(quote.event, lots=depth)),),
        pooled_priority=Bar1MPooledMaintenancePriorityV1(arrival_event_ids=ranked))
    return request, replace(market, active_maintenance=active)


def test_ranked_same_clock_prepare_preserves_priority_on_native_sources():
    request, market = ranked_shared_depth(depth=5, reverse=True)
    prepared = prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])
    assert BAR1M_POOLED_PRIORITY_CAPABILITY in prepared.request.handshake.required_capabilities
    ids = market.active_maintenance.pooled_priority.arrival_event_ids
    rows = {row.event_id: row for row in prepared.request.financial.carry_bundle.events}
    assert [(rows[event_id].microstep, rows[event_id].available_at) for event_id in ids] == [
        (1, rows[ids[0]].available_at), (2, rows[ids[0]].available_at),
    ]
    assert prepared.metadata()["bar1m_close_v1"]["native_pooled_maintenance_priority"] == ids


def test_ranked_quote_is_not_reusable_at_a_later_clock():
    request, market = ranked_shared_depth(depth=5, simultaneous=False)
    with pytest.raises(ValueError, match="a quote can fund at most one maintenance mandate"):
        prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth,reverse,first_limit,first_maximum_lots,expected,cash", (
    (4, False, 95, 4, ((ARRIVAL_ORDER, 4),), 146),
    (5, False, 95, 4, ((ARRIVAL_ORDER, 4), (302, 1)), 139),
    (5, True, 95, 4, ((302, 3), (ARRIVAL_ORDER, 2)), 139),
    (5, False, 95, 10, ((ARRIVAL_ORDER, 5),), 141),
    (3, False, 96, 4, ((302, 3),), 151),
))
def test_ranked_same_clock_iocs_share_only_actual_remaining_depth(
    feedback, depth, reverse, first_limit, first_maximum_lots, expected, cash,
):
    request, market = ranked_shared_depth(
        depth=depth, reverse=reverse, first_limit=first_limit, first_maximum_lots=first_maximum_lots,
    )
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=CrossActor(),
                                 feedback_policy=feedback)
    exits = [row for row in fills(result) if row["order_id"] in (ARRIVAL_ORDER, 302)]
    assert tuple((row["order_id"], row["fill_delta_lots"]) for row in exits) == expected
    assert all((row["fill_price_ticks"], _clock(row)) == (95, (C5, C5, C5 + 20)) for row in exits)
    balances = {(row["account"], row["currency"]): row["available"]
                for row in _rows(result, "account.terminal_balances")}
    assert balances == {(0, 1): cash, (0, 2): 23, (1, 1): 10}
    assert [(row["currency"], row["count"]) for row in _rows(result, "account.fees")] == [
        (2, 2), (1, 2), *([(1, 2)] * len(expected)),
    ]
    proofs = [row["maintenance"] for row in result.native.modeled_bar_path_fills_v1()["rows"]
              if "maintenance" in row]
    (quote,) = market.active_maintenance.executable_quotes
    rank_by_order = {302: 1, ARRIVAL_ORDER: 2} if reverse else {ARRIVAL_ORDER: 1, 302: 2}
    assert [(row["quote_event_id"], row["priority"]) for row in proofs] == [
        (quote.event.event_id, rank_by_order[order]) for order, _ in expected
    ]
    assert facts(cold_result(prepared, CrossActor, C4 + 20, CROSS_END)) == facts(result)


def expanded_collateral(*, declared=(2, 3)):
    request, market = two_settlements()
    data = request.financial
    orders = data.order_bundle
    first, donor = orders.initial_risk.profiles
    profiles = (first, donor, replace(donor, account=2), replace(donor, account=3))
    opening = ((0, 1, (170, 0, 0, 0, 0, 0, 0)), (0, 2, (25, 0, 0, 0, 0, 0, 0)),
               (1, 1, (4, 0, 0, 0, 0, 0, 0)), (2, 1, (3, 0, 0, 0, 0, 0, 0)),
               (3, 1, (3, 0, 0, 0, 0, 0, 0)))
    data = replace(data, accounts=(0, 1, 2, 3), opening_balances=opening,
        risk_request=replace(data.risk_request, profiles=profiles),
        order_bundle=replace(orders, initial_risk=replace(orders.initial_risk, profiles=profiles)))
    return replace(request, financial=data), replace(market, additional_collateral_accounts=declared)


def test_expanded_collateral_projection_binds_exact_donor_roster():
    request, market = expanded_collateral()
    prepared = prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])
    assert BAR1M_EXPANDED_POOL_CAPABILITY in prepared.request.handshake.required_capabilities
    assert prepared.metadata()["bar1m_close_v1"]["native_collateral_only_accounts"] == (1, 2, 3)
    swapped, wrong = expanded_collateral(declared=(3, 2))
    with pytest.raises(ValueError, match="BAR1M_CROSS_MARGIN_SCOPE"):
        prepare_bar1m_close(swapped, wrong, feedback_policy=FEEDBACK_POLICIES[0])


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_expanded_pool_prices_all_four_accounts_and_preserves_donor_cash(feedback):
    request, market = expanded_collateral()
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=CrossActor(),
                                 feedback_policy=feedback)
    liquidation, = [row for row in fills(result) if row["order_id"] == ARRIVAL_ORDER]
    assert (liquidation["fill_delta_lots"], _clock(liquidation)) == (4, (C5, C5, C5 + 20))
    cash = {(row["account"], row["currency"]): row["available"]
            for row in _rows(result, "account.terminal_balances")}
    assert cash == {(0, 1): 146, (0, 2): 23, (1, 1): 4, (2, 1): 3, (3, 1): 3}
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert (pool["nav"], pool["maintenance_margin"], pool["maintenance_shortfall"]) == pytest.approx((-39, 43.8, 82.8))
    assert facts(cold_result(prepared, CrossActor, C4 + 20, CROSS_END)) == facts(result)


def multi_minute_pool_funding(*, first_after_detection=True):
    from .test_oma_bar1m_cross_pool_funding import PAYMENT, funded_case

    request, market = two_settlements()
    _, funded = funded_case(rate="-0.02")
    current = funded.active_maintenance.funding
    active = market.active_maintenance
    detection, arrival = active.checks
    offset = -MINUTE if first_after_detection else -MINUTE - 2 * SECOND
    old = replace(current.entitlement, event_id=930, source_id=18_010,
        economic_at=current.entitlement.economic_at + offset, available_at=current.entitlement.available_at + offset,
        received_at=current.entitlement.received_at + offset)
    paid = replace(current.payment, event_id=931, source_id=18_010, payload=(old.event_id,),
        economic_at=current.payment.economic_at - MINUTE, available_at=current.payment.available_at - MINUTE,
        received_at=C4 + 25, causes=(old.event_id,), rate="0.01")
    active = replace(active, funding=replace(current, entitlement=old, payment=paid),
        additional_funding=(current,), additional_checks=(replace(arrival, causes=(*arrival.causes, PAYMENT)),))
    return request, replace(market, active_maintenance=active)


def test_funded_pool_schedule_prepare_requires_first_fixing_after_detection():
    request, market = multi_minute_pool_funding()
    prepared = prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])
    assert BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY in prepared.request.handshake.required_capabilities
    wrong_request, wrong_market = multi_minute_pool_funding(first_after_detection=False)
    with pytest.raises(ValueError, match="BAR1M_POOL_FUNDING_CLOCK"):
        prepare_bar1m_close(wrong_request, wrong_market, feedback_policy=FEEDBACK_POLICIES[0])


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_funded_pool_schedule_posts_signed_payments_once_to_the_trading_wallet(feedback):
    from .test_oma_bar1m_cross_pool_funding import ENTITLEMENT, PAYMENT, RECEIPT_AT

    request, market = multi_minute_pool_funding()
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=CrossActor(),
                                 feedback_policy=feedback)
    funding = {row["payment_id"]: (row["entitlement"], row["amount"], row["revision"])
               for row in _rows(result, "carry.funding_payments")}
    assert funding == {931: (930, -9, 0), PAYMENT: (ENTITLEMENT, 18, 0)}
    cashflows = {row["correlation_id"]: (row["account"], row["currency"], row["count"],
                                       row["economic_at"], row["available_at"])
                 for row in _rows(result, "account.operations") if row.get("channel") == "Funding"}
    assert cashflows == {931: (0, 1, -9, C4, C4), PAYMENT: (0, 1, 18, C5, C5)}
    liquidation, = [row for row in fills(result) if row["order_id"] == ARRIVAL_ORDER]
    assert (liquidation["fill_delta_lots"], _clock(liquidation)) == (4, (C5, C5, RECEIPT_AT))
    balances = {(row["account"], row["currency"]): row["available"]
                for row in _rows(result, "account.terminal_balances")}
    assert balances == {(0, 1): 155, (0, 2): 23, (1, 1): 10}
    assert facts(cold_result(prepared, CrossActor, C4 + 20, CROSS_END)) == facts(result)


def third_collateral_wallet(*, arrival_rate="5", stale=False, missing=False, corrupt=False,
                            late_bootstrap=False, stale_after_seal=False):
    request, market = two_settlements()
    data = request.financial
    orders = data.order_bundle
    trader, donor = orders.initial_risk.profiles
    template = next(item for item in donor.collateral if item.currency == 1)
    profiles = (trader, replace(donor, collateral=(*donor.collateral, replace(template, currency=3))))
    initial, terminal = orders.initial_risk, data.risk_request
    seed = replace(data.fx[1], value=99.) if corrupt else None
    data = replace(data, currencies=(*data.currencies, data.currencies[1]), fx=(*data.fx, seed),
        opening_balances=(*data.opening_balances, (1, 3, (30, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(orders, initial_risk=replace(initial, profiles=profiles,
            frame=replace(initial.frame, fx=(*initial.frame.fx, None)))),
        risk_request=replace(terminal, profiles=profiles, frame=replace(terminal.frame, fx=(*terminal.frame.fx, None))))
    interval = market.execution_interval
    first = interval.start_ns if late_bootstrap else START + orders.scheduled_commands[0].available_at - 1
    conversion = "asset-collateral/asset-report"
    # The bootstrap supplies the policy's maximum age as well as the first
    # price. Keep it valid long enough to admit the terminal source history.
    next_fixing = interval.start_ns + MINUTE + 2 * (CROSS_END - C5)
    terminal_valid_to = interval.end_ns + 1 if stale_after_seal else START + CROSS_END + 1
    prices = [("4", first, next_fixing),
              ("4", next_fixing, interval.start_ns + 2 * MINUTE + 1),
              (arrival_rate, interval.start_ns + 2 * MINUTE + 1, terminal_valid_to)]
    if stale:
        split = interval.end_ns - 20 * SECOND
        prices[-1] = (arrival_rate, prices[-1][1], split)
        prices.append((arrival_rate, split, terminal_valid_to))
    rows = []
    for index, (rate, start, end) in enumerate(prices):
        point = row("third-collateral-fx", 0, start, end, index=index, price=rate,
                    kind="fx", role="conversion", unit="report_per_quote", clock_role="financial_assessment")
        point.update(instrument_id=conversion, available_ns=start, received_ns=start + 3)
        rows.append(point)
    source = bundle("third-collateral-source", (rows,))
    binding = PointRiskSourceBindingV1(requirement=source.request.requirements[0], native_id=3, source_id=10_830,
                                       first_event_id=830, first_revision=2)
    fx = Bar1MCollateralFXInputsV1(donor_account=1, asset_id="asset-collateral", reporting_asset_id="asset-report",
        source=source, clock_origin_ns=market.clock_origin_ns,
        risk_interval=DataIntervalV1(first, interval.end_ns), binding=binding)
    active = market.active_maintenance
    detection, arrival = active.checks
    arrival = arrival if missing else replace(arrival, causes=(*arrival.causes, 832))
    active = replace(active, maintenance=replace(detection, causes=(*detection.causes, 831)),
                     additional_checks=(arrival,))
    return replace(request, financial=data), replace(market, active_maintenance=active, collateral_fx=fx)


@pytest.mark.parametrize("case,error", (
    ("missing", "BAR1M_RISK_CAUSAL_ORDER"),
    ("stale", "BAR1M_RISK_PRICE_COVERAGE"),
    ("corrupt", "BAR1M_COLLATERAL_FX_AUTHORITY"),
    ("late_bootstrap", "BAR1M_COLLATERAL_FX_CLOCK"),
))
def test_third_collateral_wallet_refuses_unqualified_fx(case, error):
    request, market = third_collateral_wallet(**{case: True})
    with pytest.raises(ValueError, match=error):
        prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])


def test_third_collateral_wallet_binds_its_independent_opening_fx():
    request, market = third_collateral_wallet()
    prepared = prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])
    assert BAR1M_COLLATERAL_FX_CAPABILITY in prepared.request.handshake.required_capabilities
    assert prepared.metadata()["bar1m_close_v1"]["native_collateral_fx"] == (
        1, 3, "asset-collateral/asset-report", market.collateral_fx.source.fingerprint,
    )
    seed = prepared.request.financial.fx[3]
    admission = request.financial.order_bundle.scheduled_commands[0].available_at
    assert (seed.value, seed.economic_at, seed.available_at) == (4., admission - 1, admission - 1)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("rate,cash,nav,margin,lots", (
    ("5", 168, 75., 51., 10),
    ("4", 146, 81., 43.8, 6),
))
def test_third_collateral_fx_controls_pool_recovery_without_spending_donor_cash(feedback, rate, cash, nav, margin, lots):
    request, market = third_collateral_wallet(arrival_rate=rate)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=CrossActor(),
                                 feedback_policy=feedback)
    exits = [row for row in fills(result) if row["order_id"] == ARRIVAL_ORDER]
    assert [(row["fill_delta_lots"], row["fill_price_ticks"], _clock(row)) for row in exits] == (
        [] if lots == 10 else [(4, 95, (C5, C5, C5 + 20))])
    positions = {(row["account"], row["instrument"]): row["lots"]
                 for row in _rows(result, "account.terminal_positions")}
    assert positions == {(0, 0): lots, (0, 1): -10}
    balances = {(row["account"], row["currency"]): row["available"]
                for row in _rows(result, "account.terminal_balances")}
    assert balances == {(0, 1): cash, (0, 2): 23, (1, 1): 10, (1, 3): 30}
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert (pool["nav"], pool["maintenance_margin"], pool["maintenance_shortfall"]) == pytest.approx((nav, margin, 0.))
    assert facts(cold_result(prepared, CrossActor, C4 + 20, CROSS_END)) == facts(result)


def test_third_collateral_fx_expiry_after_seal_preserves_ioc_without_valuing_terminal_pool():
    request, market = third_collateral_wallet(arrival_rate="4", stale_after_seal=True)
    feedback = FEEDBACK_POLICIES[0]
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=CrossActor(),
                                 feedback_policy=feedback)
    liquidation, = [row for row in fills(result) if row["order_id"] == ARRIVAL_ORDER]
    assert (liquidation["fill_delta_lots"], _clock(liquidation)) == (4, (C5, C5, C5 + 20))
    donor, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 3]
    assert donor["available"] == 30
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["maintenance_margin"] == pytest.approx(43.8)
    assert pool["nav"] is None and pool["maintenance_shortfall"] is None
    assert facts(cold_result(prepared, CrossActor, C4 + 20, CROSS_END)) == facts(result)
