"""Two independent bracket owners and a cross-close hedge maintenance latch."""
from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts.bar1m import Bar1MExecutableQuoteV1
from quantbt.contracts.contingent import LevelSpecV1
from quantbt.contracts.data import DataIntervalV1
from tests.contracts.test_oma_minute_resolution import MINUTE, bundle
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_hedge import (
    BAR1M_DELAY_CAPABILITY, BAR1M_DUAL_BRACKET_CAPABILITY, hedge_order_sides, maintenance_by_side,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import bar1m_maintenance_detection, maintenance_check
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import task, template

from .test_hedge_bar1m import (
    C2, C3, END, ENTRY, REDUCTION, SECOND, ZERO, HedgeActor, _rows, endpoint, facts, fills,
    maintenance_inputs, scenario, simulate,
)
from .test_oma_bar1m_active_maintenance import (
    ASSETS, FX_ID, MANDATE_AT, MANDATE_ID, MARK_ID, QUOTE_AT, _clock,
    _quote, active_request, derivative_bundle,
)

SHORT_PARENT = 200
LATER = REDUCTION + 1
CALLER = "test.hedge_bar1m_extension"


class ObserveOnly:
    def on_order_event(self, context):
        pass


def bracket_case(path):
    base = active_request().financial
    book = base.order_bundle
    long, = book.algorithm_bundle.tasks
    profit, = long.policy.take_profits
    long_policy = replace(long.policy, stop=LevelSpecV1("distance_ticks", 20),
                          stop_limit=LevelSpecV1("distance_ticks", 22),
                          take_profits=(replace(profit, limit=LevelSpecV1("distance_ticks", 7)),))
    long = replace(long, policy=long_policy)
    short_policy = replace(long.policy, stop=LevelSpecV1("distance_ticks", 8),
                           stop_limit=LevelSpecV1("distance_ticks", 10))
    short = task(short_policy, place=template(order_id=SHORT_PARENT, task_id=78, side=-1,
        price_ticks=110, demand_count=5), policy_id=2, command_id_base=2000, locus="native",
        starts_at=long.starts_at, submit_at=long.submit_at, deadline_at=long.deadline_at,
        maximum_actions=long.maximum_actions)
    bindings = tuple((row.template.order_id + index, side) for row, side in ((long, "long"), (short, "short"))
                     for index in range(row.maximum_actions))
    setup = hedge_order_sides(account=0, symbol=0, started_at=book.started_at,
                             sides=(*bindings, (REDUCTION, "long")))
    base = replace(base, carry_bundle=CarryBundle((setup,)), opening_balances=((0, 1, (1000, *ZERO[1:])),),
                   order_bundle=replace(book, algorithm_bundle=replace(book.algorithm_bundle, tasks=(long, short))))
    market = maintenance_inputs(depth=0, first_mark="100", future_mark="100", future_high="115")
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    bars[0]["payload"].update(high="125", volume="40")
    active = market.active_maintenance
    return FinancialExecutionRequestV1(financial=base), replace(
        market, modeled_path=path, execution_minutes=derivative_bundle("hedge-two-brackets", (bars,), assets=ASSETS),
        active_maintenance=replace(active, maintenance=maintenance_by_side(active.maintenance, "long")),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,long_exit", (("OHLC", 4), ("OLHC", 10)))
def test_shared_agenda_uses_each_brackets_direction_and_lineage(feedback, path, long_exit):
    root, market = bracket_case(path)
    assert BAR1M_DUAL_BRACKET_CAPABILITY in root.handshake.required_capabilities
    result = endpoint().simulate(financial_request=root, market_inputs=market, strategy=ObserveOnly(),
                                 feedback_policy=feedback)
    rows = fills(result)
    expected = {ENTRY: 10, ENTRY + 1: long_exit, SHORT_PARENT: 5, SHORT_PARENT + 1: 5}
    if path == "OHLC":
        expected[ENTRY + 2] = 6
    assert {row["order_id"]: row["fill_delta_lots"] for row in rows} == expected
    side_lineage = {row["report_id"]: row["protection"]["authorization_report_id"]
                    for row in result.native.modeled_bar_path_fills_v1()["rows"] if "protection" in row}
    entries = {row["order_id"]: row["report_id"] for row in rows}
    assert side_lineage[entries[ENTRY + 1]] == entries[ENTRY]
    assert side_lineage[entries[SHORT_PARENT + 1]] == entries[SHORT_PARENT]
    assert {(row["position_side"], row["lots"]) for row in _rows(result, "account.terminal_positions")} == {
        ("long", 0), ("short", 0),
    }


def append_minute(market):
    def shift(value, *, bar=False):
        row = value.to_dict()
        row["record_id"] += "-next"
        for field in ("event_ns", "effective_from_ns", "effective_to_ns", "known_ns", "available_ns", "received_ns"):
            if row.get(field) is not None:
                row[field] += MINUTE
        if bar:
            for field in ("open_ns", "close_ns"):
                row["payload"][field] += MINUTE
        return row

    bars = market.execution_minutes.rows
    extension = shift(bars[-1], bar=True)
    rows = [row.to_dict() for row in bars]
    rows[-1]["effective_to_ns"] = extension["effective_from_ns"]
    trades = derivative_bundle("delayed-hedge-three-trade-minutes", ([*rows, extension],))
    points = market.active_maintenance.point_risk
    groups = []
    for requirement in points.source.request.requirements:
        series = [row for row in points.source.rows if row.kind == requirement.kind]
        groups.append([*(row.to_dict() for row in series), shift(series[-1])])
    source = bundle("delayed-hedge-three-risk-minutes", groups)
    points = replace(points, source=source,
        risk_interval=DataIntervalV1(points.risk_interval.start_ns, points.risk_interval.end_ns + MINUTE),
        bindings=tuple(replace(binding, requirement=requirement) for binding, requirement in
                       zip(points.bindings, source.request.requirements, strict=True)))
    return replace(market, execution_minutes=trades,
        execution_interval=DataIntervalV1(market.execution_interval.start_ns, market.execution_interval.end_ns + MINUTE),
        active_maintenance=replace(market.active_maintenance, point_risk=points))


def delayed_case(*, future_mark="65", wrong_side=False, minutes=1):
    request, _ = scenario(with_funding=False)
    base = request.financial
    if minutes == 2:
        book = base.order_bundle
        campaign, = book.algorithm_bundle.tasks
        algorithm = replace(book.algorithm_bundle, tasks=(replace(campaign, deadline_at=campaign.deadline_at + MINUTE),))
        policies = tuple(replace(policy, maximum_age_ns=policy.maximum_age_ns + MINUTE)
                         for policy in book.initial_risk.profiles)
        base = replace(base, as_of=base.as_of + MINUTE,
                       order_bundle=replace(book, algorithm_bundle=algorithm,
                                            initial_risk=replace(book.initial_risk, profiles=policies)),
                       risk_request=replace(base.risk_request, profiles=policies,
                                            frame=replace(base.risk_request.frame, as_of=base.as_of + MINUTE)))
    later_at = MANDATE_AT + minutes * MINUTE
    marker, = base.carry_bundle.events
    marker = replace(marker, payload=(*marker.payload, LATER, 2 if wrong_side else 1))
    request = FinancialExecutionRequestV1(financial=replace(base, carry_bundle=CarryBundle((marker,))))
    market = maintenance_inputs(depth=0, future_mark=future_mark, future_high="110")
    if minutes == 2:
        market = append_minute(market)
    active = market.active_maintenance
    detection = bar1m_maintenance_detection(active.maintenance, arrival_event_id=MANDATE_ID + 1, arrival_at=later_at)
    at = QUOTE_AT + minutes * MINUTE
    quote = _quote(2, at, -1, 2, 83)
    quote = replace(quote, available_at=at + 2, received_at=at + 3, maximum_age_ns=2 * SECOND)
    arrival = maintenance_check(
        event_id=MANDATE_ID + 1, source_id=active.maintenance.source_id, source_sequence=1, at=later_at,
        account=0, symbol=0, order_id=LATER, task_id=LATER, command_id=LATER, maximum_lots=2, limit_ticks=83,
        causes=(detection.event_id, MARK_ID + minutes, FX_ID + minutes, quote.event_id),
    )
    return request, replace(market, active_maintenance=replace(
        active, maintenance=detection, additional_checks=(maintenance_by_side(arrival, "long"),),
        executable_quotes=(Bar1MExecutableQuoteV1(event=quote, known_at=at + 1,
                                                 source_record_id="hedge-next-minute-2-at-83"),),
    ))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("future_mark,lots", (("65", 8), ("100", 10)))
def test_delayed_hedge_ioc_requires_arrival_breach_and_exact_side(feedback, future_mark, lots):
    request, market = delayed_case(future_mark=future_mark)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert BAR1M_DELAY_CAPABILITY in prepared.request.handshake.required_capabilities
    expected, expected_actor = simulate(request, market, feedback)
    by_side = {row["position_side"]: row["lots"] for row in _rows(expected, "account.terminal_positions")}
    assert by_side == {"long": lots, "short": -6}
    exits = [row for row in fills(expected) if row["order_id"] == LATER]
    if lots == 8:
        exit_fill, = exits
        assert (exit_fill["fill_delta_lots"], exit_fill["fill_price_ticks"]) == (2, 83)
        assert _clock(exit_fill) == (C3 + 60 * SECOND, C3 + 60 * SECOND, C3 + 60 * SECOND + 20)
    else:
        assert exits == []
    actor = HedgeActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as warm:
        warm.drain(actor)
        packet = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, Bar1MCloseCheckpointV1.from_manifest(packet.manifest(), packet.packet),
        expected_sha256=packet.fingerprint, caller_schema=CALLER,
    )
    with cold:
        actor = HedgeActor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert facts(cold.result(finalize=True)) == facts(expected)
        assert actor.views == expected_actor.views


def test_delayed_hedge_refuses_a_swapped_arrival_side():
    request, market = delayed_case(wrong_side=True)
    with pytest.raises(ValueError, match="detection and IOC must target the same bound side"):
        prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])



def test_hedge_latch_survives_an_intermediate_minute_and_only_uses_arrival_depth():
    request, market = delayed_case(minutes=2)
    result, _ = simulate(request, market, FEEDBACK_POLICIES[0])
    exit_fill, = [row for row in fills(result) if row["order_id"] == LATER]
    close = C3 + 2 * MINUTE
    assert _clock(exit_fill) == (close, close, close + 20)
    assert (exit_fill["fill_delta_lots"], exit_fill["fill_price_ticks"]) == (2, 83)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_both_bracket_owners_restore_before_client_publication(feedback):
    root, market = bracket_case("OHLC")
    prepared = prepare_bar1m_close(root, market, feedback_policy=feedback)
    actor = ObserveOnly()
    whole = endpoint().simulate(financial_request=root, market_inputs=market, strategy=actor,
                                feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as warm:
        warm.drain(actor)
        packet = warm.checkpoint(caller_schema=CALLER, caller_state=b"two brackets")
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(whole)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER,
    )
    assert caller == b"two brackets"
    with cold:
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert facts(cold.result(finalize=True)) == facts(whole)
