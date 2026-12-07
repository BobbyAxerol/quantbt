"""Public BAR1M cross-pool maintenance across the next sealed minute."""

import base64
from dataclasses import asdict, replace
from decimal import Decimal
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MExecutableQuoteV1
from quantbt.contracts.contingent import LevelSpecV1
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_hedge import BAR1M_CROSS_MARKET_CAPABILITY, hedge_order_sides, maintenance_by_side
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import (
    BAR1M_CROSS_MINUTE_CAPABILITY, BAR1M_CROSS_POOL_SECONDARY_IOC_CAPABILITY, bar1m_maintenance_detection,
)
from quantbt.planning.bar1m import ACTIVE_MAINTENANCE_CONTRACT, prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, START

from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_bar1m_active_maintenance import C2, C3, ENTRY, FX_ID, MARK_ID, RECEIPT, SECOND
from .test_oma_bar1m_close_stream import facts
from .test_oma_bar1m_coherent_cross_market import (
    HEDGE_BASE, HEDGE_ID, HEDGE_MARK, HEDGE_ORDER, CrossActor, _execute, _mandate,
    _points, _pool_oracle, _trade_tape, coherent_cross_case,
)
from .test_oma_bar1m_cross_margin import case as single_market_pool
from .test_oma_bar1m_cross_minute_maintenance import cross_minute_case
from .test_oma_bar1m_multi_close import C4
from .test_oma_bar1m_public_close import ASSETS
from .test_oma_joint_funding_risk import _clock, _rows
from .test_physical_action_partial_cancel import _order_state


C5 = C4 + MINUTE
END = C5 + 100
DETECTION_AT = C3 + 22 * SECOND
QUOTE_AT = C4 + 26 * SECOND
ARRIVAL_AT = C4 + 28 * SECOND
DETECTION_EVENT = 900
ARRIVAL_EVENT = 901
DETECTION_ORDER = 601
ARRIVAL_ORDER = 301
CAPABILITY = "bar1m_cross_pool_delayed_maintenance_v1"
CALLER = "test.bar1m.cross-pool-delayed-maintenance.v1"


def delayed_pool_case(*, path="OHLC", left=("100", "90", "90"), right=("100", "110", "110"),
                      quote_side=-1, quote_age=10 * SECOND, quote_at=QUOTE_AT, arrival_at=ARRIVAL_AT,
                      reverse=False, detection_hedge_late=False, hedge_expires_before_close=False):
    request, market = coherent_cross_case(path=path, reverse=reverse)
    component = request.financial
    orders = component.order_bundle
    task, = orders.algorithm_bundle.tasks
    # The 160 high triggers a 150 take-profit, but the 175 limit remains working.
    take_profit, = task.policy.take_profits
    policy = replace(task.policy, take_profits=(replace(take_profit, trigger=LevelSpecV1("distance_ticks", 50)),))
    orders = replace(orders, decision_times=(C3 + 19, C5 + 19), algorithm_bundle=replace(
        orders.algorithm_bundle, tasks=(replace(task, policy=policy, deadline_at=END + 10),)))
    request = replace(request, financial=replace(component, as_of=END, order_bundle=orders,
        risk_request=replace(component.risk_request, frame=replace(component.risk_request.frame, as_of=END))))

    hedge_offset = 24 if detection_hedge_late else 20
    if hedge_expires_before_close:
        # The prior hedge point is 58 seconds old when the IOC arrives.
        # The next hedge point only becomes visible at +30 s, so the
        # cursor's evidence becomes stale before the posting frontier.
        hedge_offset = 30
    hedge = _points(HEDGE_ID, right, offset=hedge_offset)

    quote = replace(_quote(95, quote_at, quote_side, 4, 95), available_at=quote_at + 2,
                    received_at=quote_at + 3, maximum_age_ns=quote_age) if quote_side else None
    quotes = () if quote is None else (Bar1MExecutableQuoteV1(event=quote, known_at=quote_at + 1,
                                                            source_record_id="pool-arrival-95"),)
    detection_causes = (MARK_ID + 1, FX_ID + 1, HEDGE_MARK + int(hedge_offset < 22))
    detection = bar1m_maintenance_detection(_mandate(DETECTION_ORDER, DETECTION_AT,
        detection_causes[::-1] if reverse else detection_causes, event_id=DETECTION_EVENT, account=0),
        arrival_event_id=ARRIVAL_EVENT, arrival_at=arrival_at)
    arrival_hedge = HEDGE_MARK + (1 if hedge_expires_before_close else 2)
    arrival_causes = (MARK_ID + 2, FX_ID + 2, arrival_hedge, DETECTION_EVENT, *(row.event.event_id for row in quotes))
    arrival = _mandate(ARRIVAL_ORDER, arrival_at, arrival_causes[::-1] if reverse else arrival_causes,
                       event_id=ARRIVAL_EVENT, account=0)
    active = replace(market.active_maintenance, point_risk=_points(market.instrument_id, left, reverse_layers=reverse),
                     maintenance=detection, additional_checks=(arrival,), executable_quotes=quotes)
    return request, replace(market, execution_interval=DataIntervalV1(START + C2, START + C5),
        execution_minutes=_trade_tape("joint-primary", market.instrument_id, ASSETS[0], 3),
        active_maintenance=active, cross_market=replace(market.cross_market, mark_points=hedge,
            execution_minutes=_trade_tape("joint-hedge", HEDGE_ID, HEDGE_BASE, 3)))


def secondary_ioc_case():
    request, market = delayed_pool_case(path="OLHC", quote_side=1)
    active = market.active_maintenance
    detection, arrival = active.checks
    detection = replace(detection, payload=(0, 1, *detection.payload[2:6], 105, *detection.payload[7:]))
    arrival = replace(arrival, payload=(0, 1, *arrival.payload[2:6], 105))
    quote, = active.executable_quotes
    quote = replace(quote, event=replace(quote.event, symbol=1, price_ticks=105), source_record_id="secondary-ask")
    return request, replace(market, active_maintenance=replace(
        active, maintenance=detection, additional_checks=(arrival,), executable_quotes=(quote,)))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_delayed_pool_secondary_ioc_binds_its_quote_and_bar(feedback):
    request, market = secondary_ioc_case()
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert BAR1M_CROSS_POOL_SECONDARY_IOC_CAPABILITY in prepared.request.handshake.required_capabilities
    expected, expected_actor = _execute(request, market, feedback)
    reduction, = [row for row in fills(expected) if row["order_id"] == ARRIVAL_ORDER]
    assert (reduction["side"], reduction["fill_price_ticks"], reduction["fill_delta_lots"]) == (1, 105, 4)
    assert _clock(reduction) == (C5, C5, C5 + 20)
    assert {(row["instrument"], row["lots"], row["realized_native_count"])
            for row in _rows(expected, "account.terminal_positions")} == {(0, 10, 0), (1, -6, -20)}
    assert [(row["account"], row["available"], row["reserved"])
            for row in _rows(expected, "account.terminal_balances")] == [(0, 174, 0), (1, 10, 0)]
    assert [row["count"] for row in _rows(expected, "account.fees")] == [2, 2, 2]
    assert expected.nav == pytest.approx(48)
    assert not any(row["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL" for row in reports(expected))
    assert [view[1:] for view in expected_actor.views if view[0] == C5 + 19] == [[10, -10, 196, 10]]
    secondary_bar, = [row for row in prepared.request.financial.order_bundle.liquidity_bundle.events
                      if row.symbol == 1 and row.economic_at == C5]
    trace, = [row for row in expected.native.modeled_bar_path_fills_v1()["rows"] if "maintenance" in row]
    assert trace["source_event_id"] == secondary_bar.event_id
    assert trace["report_id"] == reduction["report_id"]
    assert trace["maintenance"]["quote_event_id"] == market.active_maintenance.executable_quotes[0].event.event_id

    with Bar1MCloseStreamV1(prepared, horizon=C4) as prefix:
        actor = CrossActor()
        prefix.drain(actor)
        packet = prefix.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
        prefix.append(END, expected_generation=0)
        prefix.drain(actor)
        assert _terminal_facts(prefix.result(finalize=True)) == _terminal_facts(expected)
    owner, state = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER)
    with owner:
        actor = CrossActor(json.loads(state))
        owner.append(END, expected_generation=0)
        owner.drain(actor)
        assert actor.views == expected_actor.views
        assert _terminal_facts(owner.result(finalize=True)) == _terminal_facts(expected)


def test_delayed_pool_secondary_ioc_rejects_primary_quote():
    request, market = secondary_ioc_case()
    active = market.active_maintenance
    quote, = active.executable_quotes
    wrong_quote = replace(quote, event=replace(quote.event, symbol=0))
    with pytest.raises(ContractError, match="BAR1M_RISK_QUOTE"):
        prepare_bar1m_close(request, replace(market, active_maintenance=replace(active, executable_quotes=(wrong_quote,))),
                            feedback_policy=FEEDBACK_POLICIES[0])


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_cross_market_physical_hedge_reduces_only_quoted_side(feedback):
    request, market = secondary_ioc_case()
    component = request.financial
    orders = component.order_bundle
    short, = orders.scheduled_commands
    long_order = HEDGE_ORDER + 1
    long = _command(long_order, short.available_at, 0, 1, 1, 100)
    long = replace(long, command=replace(long.command, symbol=1))
    task, = orders.algorithm_bundle.tasks
    primary = hedge_order_sides(account=0, symbol=0, started_at=orders.started_at,
                                sides=tuple((order_id, "long") for order_id in range(ENTRY, ENTRY + task.maximum_actions)))
    secondary = hedge_order_sides(account=0, symbol=1, started_at=orders.started_at, binding_index=1,
        sides=((HEDGE_ORDER, "short"), (long_order, "long"), (DETECTION_ORDER, "short"), (ARRIVAL_ORDER, "short")))
    request = FinancialExecutionRequestV1(financial=replace(component, carry_bundle=CarryBundle((primary, secondary)),
        order_bundle=replace(orders, scheduled_commands=(short, long))))
    active = market.active_maintenance
    market = replace(market, active_maintenance=replace(active, additional_checks=(
        maintenance_by_side(active.additional_checks[0], "short"),)))
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert BAR1M_CROSS_MARKET_CAPABILITY in prepared.request.handshake.required_capabilities

    class SideReader(CrossActor):
        def on_order_event(self, context):
            self.views.append([context.received_at, *(
                context.known_position_count_by_side(0, symbol, side)
                for symbol, side in ((0, "long"), (1, "long"), (1, "short")))])

    from .test_oma_bar1m_public_close import endpoint

    actor = SideReader()
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=actor, feedback_policy=feedback)
    assert {(row["instrument"], row["position_side"], row["lots"], row["realized_native_count"])
            for row in _rows(result, "account.terminal_positions")} == {
        (0, "long", 10, 0), (1, "short", -6, -20), (1, "long", 1, 0),
    }
    assert [(row["account"], row["available"], row["reserved"])
            for row in _rows(result, "account.terminal_balances")] == [(0, 172, 0), (1, 10, 0)]
    assert [row["count"] for row in _rows(result, "account.fees")] == [2, 2, 2, 2]
    assert result.nav == pytest.approx(64)
    assert [row[1:] for row in actor.views if row[0] == C5 + 19] == [[10, 1, -10]]
    assert actor.views[-1] == [C5 + 20, 10, 1, -6]
    assert not any(row["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL" for row in reports(result))

    with Bar1MCloseStreamV1(prepared, horizon=C4) as prefix:
        reader = SideReader()
        prefix.drain(reader)
        packet = prefix.checkpoint(caller_schema=CALLER, caller_state=json.dumps(reader.views).encode())
    cold, state = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER)
    with cold:
        reader = SideReader(json.loads(state))
        cold.append(END, expected_generation=0)
        cold.drain(reader)
        assert reader.views == actor.views
        assert _terminal_facts(cold.result(finalize=True)) == _terminal_facts(result)


def _assert_ledger(result, *, sell_lots, primary_mark, hedge_mark):
    primary, hedge = Decimal(primary_mark), Decimal(hedge_mark)
    remaining = 10 - sell_lots
    realized = sell_lots * (95 - 100)
    fee = 2 if sell_lots else 0
    cash = 200 - 2 - 2 + realized - fee
    nav = cash + 10 + remaining * (primary - 100) - 10 * (hedge - 100)
    exposure = remaining * primary + 10 * hedge
    mm = exposure * Decimal("0.01")
    _pool_oracle(result, cash=cash, lots=remaining, realized=realized, nav=float(nav), mm=float(mm),
                 headroom=float(nav - mm))
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert (pool["nav"], pool["eligible_collateral"], pool["gross_exposure"], pool["initial_margin"],
            pool["maintenance_shortfall"]) == pytest.approx(tuple(map(float, (
                2 * nav, 2 * nav, 2 * exposure, 2 * exposure * Decimal("0.05"), 2 * max(mm - nav, 0),
            ))))
    assert [(row["currency"], row["count"]) for row in _rows(result, "account.fees")] == (
        [(1, 2), (1, 2)] + ([(1, 2)] if sell_lots else []))


def _clock_events(result):
    limits = result.financial_audit_metadata()["page_limits"]
    events = {}
    start = 0
    while start is not None:
        page = result.native.financial_actual_clock_page_v2(
            "events", start, limits["page_rows"], limits["maximum_page_cells"])
        for row in page["rows"]:
            assert row["event_id"] not in events
            events[row["event_id"]] = row
        start = page["next_start"]
    return events


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("factory", (coherent_cross_case, delayed_pool_case), ids=("immediate", "delayed"))
@pytest.mark.parametrize("valid_through,next_mark,expected_hedge", (
    pytest.param(C3, "100", True, id="covers-seal"),
    pytest.param(C2 + 30 * SECOND, "100", True, id="valid-at-open"),
    pytest.param(C2 + 30 * SECOND, "145", True, id="adverse-point-after-open"),
    pytest.param(C2 - 1, "100", False, id="stale-at-open"),
))
def test_cross_pool_opening_hedge_uses_opening_risk_clock(
    feedback, factory, valid_through, next_mark, expected_hedge,
):
    request, market = factory()
    component = request.financial
    orders = component.order_bundle
    risk = orders.initial_risk
    opening_mark = component.marks[1]
    opening_mark = replace(opening_mark, maximum_age_ns=valid_through - opening_mark.economic_at)
    marks = (component.marks[0], opening_mark)
    orders = replace(orders, initial_risk=replace(risk, frame=replace(risk.frame, marks=marks)))
    report = component.risk_request
    request = replace(request, financial=replace(component, marks=marks, order_bundle=orders,
        risk_request=replace(report, frame=replace(report.frame, marks=marks))))
    future_marks = [row.payload["value"] for row in market.cross_market.mark_points.source.rows]
    future_marks[0] = next_mark
    points = _points(HEDGE_ID, future_marks)
    market = replace(market, cross_market=replace(market.cross_market, mark_points=points))
    first_point = points.source.rows[0]
    assert first_point.available_ns - points.clock_origin_ns == C2 + 20 * SECOND + 1

    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    actor = CrossActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 19) as warm:
        warm.drain(actor)
        assert actor.views[-1] == [C3 + 19, 0, 0, 200, 10]
        caller = json.dumps(actor.views).encode()
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
        warm.append(C3 + 20, expected_generation=0)
        warm.drain(actor)
        result = warm.result()
    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, restored = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=checkpoint.fingerprint,
                                               caller_schema=CALLER)
    with cold:
        assert restored == caller
        cold_actor = CrossActor(json.loads(restored))
        cold.append(C3 + 20, expected_generation=0)
        cold.drain(cold_actor)
        resumed = cold.result()
        assert facts(resumed) == facts(result)
        assert resumed.native.modeled_bar_path_fills_v1() == result.native.modeled_bar_path_fills_v1()
        assert cold_actor.views == actor.views

    accepted, outcome = [row for row in reports(result) if row["order_id"] == HEDGE_ORDER]
    assert (accepted["report_kind"], accepted["working_count"]) == (1, 10)
    assert accepted["available_at"] <= valid_through
    assert _clock(outcome) == (C3, C3, C3 + 20)
    expected = {(ENTRY, 100, 10)}
    positions = {(0, 10)}
    cash = 198
    if expected_hedge:
        assert (outcome["report_kind"], outcome["reason"]) == (3, None)
        expected.add((HEDGE_ORDER, 100, 10))
        positions.add((1, -10))
        cash = 196
        binding, = [row for row in result.native.modeled_bar_path_fills_v1()["rows"]
                    if row["report_id"] == outcome["report_id"]]
        assert (binding["bar_open_at"], binding["segment"], binding["distance_ticks"]) == (C2, 0, 0)
    else:
        assert (outcome["report_kind"], outcome["reason"], outcome["terminal_unfilled_count"]) == (
            7, "shared collateral pool valuation unavailable", 10)
    assert {(row["order_id"], row["fill_price_ticks"], row["fill_delta_lots"]) for row in fills(result)} == expected
    assert {(row["instrument"], row["lots"]) for row in _rows(result, "account.terminal_positions")} == positions
    assert [(row["account"], row["available"]) for row in _rows(result, "account.terminal_balances")
            if row["currency"] == 1] == [(0, cash), (1, 10)]
    assert [row["count"] for row in _rows(result, "account.fees")] == [2] * len(expected)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("options,terminal,sell_lots", (
    pytest.param({}, "IMMEDIATE_REMAINDER_CANCELED", 4, id="partial"),
    pytest.param({"right": ("100", "110", "100")}, None, 0, id="recovery"),
    pytest.param({"left": ("100", "90", "120"), "right": ("100", "110", "120")},
                 None, 0, id="common-shock-recovery"),
    pytest.param({"quote_side": 0}, "NO_TRADABLE_REMAINDER", 0, id="zero-depth"),
    pytest.param({"quote_side": 1}, "NO_TRADABLE_REMAINDER", 0, id="wrong-side"),
    pytest.param({"detection_hedge_late": True}, None, 0, id="healthy-at-detection"),
    pytest.param({"detection_hedge_late": True, "right": ("110", "100", "110")},
                 "IMMEDIATE_REMAINDER_CANCELED", 4, id="breach-on-prior-hedge-point"),
))
def test_public_delayed_pool_uses_cursor_valuation_and_arrival_depth(feedback, path, options, terminal, sell_lots):
    request, market = delayed_pool_case(path=path, **options)
    from _quantbt_native import _quantbt_native as native

    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert CAPABILITY in prepared.request.handshake.required_capabilities
    assert CAPABILITY in native.q121_boundary_descriptor()["required_capabilities"]
    result, actor = _execute(request, market, feedback)
    _assert_ledger(result, sell_lots=sell_lots, primary_mark=options.get("left", ("90",))[-1],
                   hedge_mark=options.get("right", ("110",))[-1])

    entries = [row for row in fills(result) if row["order_id"] != ARRIVAL_ORDER]
    assert sorted((row["order_id"], row["side"], row["fill_price_ticks"], row["fill_delta_lots"])
                  for row in entries) == [(HEDGE_ORDER, -1, 100, 10), (ENTRY, 1, 100, 10)]
    assert {_clock(row) for row in entries} == {(C3, C3, RECEIPT)}
    assert [view[1:] for view in actor.views if view[0] == RECEIPT][-1] == [10, -10, 196, 10]
    assert [view[1:] for view in actor.views if view[0] == C5 + 19] == [[10, -10, 196, 10]]

    clocks = _clock_events(result)
    assert _clock(clocks[DETECTION_EVENT]) == (DETECTION_AT,) * 3
    assert _clock(clocks[ARRIVAL_EVENT]) == (ARRIVAL_AT,) * 3
    assert clocks[DETECTION_EVENT]["dispatch_ordinal"] < clocks[ARRIVAL_EVENT]["dispatch_ordinal"]
    journal = reports(result)
    child, = [row for row in journal if row["report_kind"] == 1 and row["economic_at"] == C4]
    child_id = child["order_id"]
    assert child_id not in (ENTRY, HEDGE_ORDER, DETECTION_ORDER, ARRIVAL_ORDER)
    arrival_reports = [row for row in journal if row["order_id"] == ARRIVAL_ORDER]
    retired = [row for row in journal if row["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    assert all(row["order_id"] != DETECTION_ORDER for row in journal)
    if terminal is None:
        assert not arrival_reports and not retired
        filled, working, _, _ = _order_state(result, child_id)
        assert filled == 0 and working > 0
    else:
        end, = [row for row in arrival_reports if row["reason"] == terminal]
        assert (end["filled_count"], end["terminal_unfilled_count"]) == (sell_lots, 10 - sell_lots)
        assert _order_state(result, ARRIVAL_ORDER) == (sell_lots, 0, "Terminal", "None")
        cancel, = retired
        assert cancel["order_id"] == child_id and cancel["report_id"] < end["report_id"]
        assert _clock(cancel) == (C5, C5, C5 + 20)
    if sell_lots:
        reduction, = [row for row in fills(result) if row["order_id"] == ARRIVAL_ORDER]
        assert (reduction["side"], reduction["fill_price_ticks"], reduction["fill_delta_lots"]) == (-1, 95, 4)
        assert _clock(reduction) == (C5, C5, C5 + 20)
        assert [view[1:] for view in actor.views if view[0] == C5 + 20][-1] == [6, -10, 174, 10]
        matched, = [row for row in result.native.modeled_bar_path_fills_v1()["rows"] if "maintenance" in row]
        quote, = market.active_maintenance.executable_quotes
        assert (matched["report_id"], matched["bar_open_at"], matched["bar_close_at"], matched["path"]) == (
            reduction["report_id"], C4, C5, path)
        assert matched["maintenance"] == dict(mandate_event_id=ARRIVAL_EVENT, quote_event_id=quote.event.event_id,
            quote_source_id=quote.event.source_id, quote_source_sequence=0,
            quote_available_at=QUOTE_AT + 2, quote_received_at=QUOTE_AT + 3)
        projection = result.metadata[ACTIVE_MAINTENANCE_CONTRACT]
        source, = projection["executable_quotes"]
        assert (source["source_record_id"], source["known_at"], _clock(source["event"])) == (
            "pool-arrival-95", QUOTE_AT + 1, (QUOTE_AT, QUOTE_AT + 2, QUOTE_AT + 3))


def _terminal_facts(result):
    return dict(facts(result), modeled_fills=result.native.modeled_bar_path_fills_v1(),
                balances_by_currency=_rows(result, "account.terminal_balances"),
                clocks=_clock_events(result))


def _terminal_fingerprint(result):
    rows = _terminal_facts(result)
    rows["balances"] = sorted(rows["balances"].items())
    return sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def _finish(owner, actor, generation):
    owner.append(END, expected_generation=generation)
    owner.drain(actor)
    return owner.result(finalize=True)


def detached_reader():
    import quantbt
    from _quantbt_native import _quantbt_native as native

    record = json.load(sys.stdin)
    assert str(Path(quantbt.__file__).resolve()) == record["core"]
    assert str(Path(native.__file__).resolve()) == record["native"]
    request, market = delayed_pool_case(path="OLHC")
    prepared = prepare_bar1m_close(request, market, feedback_policy=record["feedback"])
    packet = Bar1MCloseCheckpointV1.from_manifest(record["manifest"], base64.b64decode(record["packet"], validate=True))
    cold, caller = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=record["seal"], caller_schema=CALLER)
    with cold:
        inherited = 2 if packet.progress.horizon == C4 else 3
        actor = CrossActor(json.loads(caller))
        result = _finish(cold, actor, packet.progress.generation)
        work = cold.continuation_work()
        assert work["restored"] and work["inherited_nonzero_fills"] == inherited
        assert work["physical_suffix"].original_nonzero_fills == 3 - inherited
        _assert_ledger(result, sell_lots=4, primary_mark="90", hedge_mark="110")
        assert actor.views == record["views"]
        assert _terminal_fingerprint(result) == record["terminal_fingerprint"]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", (C4, C5 + 19), ids=("pending-arrival", "pending-client-receipt"))
def test_delayed_pool_warm_and_detached_restore_post_and_publish_once(feedback, cutoff):
    import quantbt
    from _quantbt_native import _quantbt_native as native

    request, market = delayed_pool_case(path="OLHC")
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    expected, expected_actor = _execute(request, market, feedback)
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = CrossActor()
        warm.drain(actor)
        initial = warm.result()
        assert [row["order_id"] for row in fills(initial) if row["order_id"] == ARRIVAL_ORDER] == (
            [] if cutoff == C4 else [ARRIVAL_ORDER])
        assert not any(view[0] >= C5 + 20 for view in actor.views)
        assert _rows(initial, "account.fees") == _rows(expected, "account.fees")[:2 if cutoff == C4 else 3]
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
        admission = warm.append(END, expected_generation=0)
        assert admission["generation"] == 1
        assert warm.append(END, expected_generation=0) == admission
        with pytest.raises(ValueError, match="conflicting admission retry witness"):
            warm.append(END - 1, expected_generation=0)
        assert warm.state()["generation"] == 1
        warm.drain(actor)
        assert _terminal_facts(warm.result(finalize=True)) == _terminal_facts(expected)
        assert actor.views == expected_actor.views

    altered = prepare_bar1m_close(*delayed_pool_case(path="OLHC", right=("100", "110", "100")),
                                  feedback_policy=feedback)
    with pytest.raises(ValueError, match="seal, plan or caller codec mismatch"):
        Bar1MCloseStreamV1.restore(altered, checkpoint, expected_sha256=checkpoint.fingerprint, caller_schema=CALLER)

    record = dict(manifest=checkpoint.manifest(), seal=checkpoint.fingerprint, feedback=feedback,
                  packet=base64.b64encode(checkpoint.packet).decode("ascii"), views=expected_actor.views,
                  terminal_fingerprint=_terminal_fingerprint(expected), core=str(Path(quantbt.__file__).resolve()),
                  native=str(Path(native.__file__).resolve()))
    admitted = [str(Path(record[field]).parents[1]) for field in ("core", "native")]
    child_path = list(dict.fromkeys([*admitted, *sys.path]))
    entry = f"import sys; sys.path[:] = {child_path!r}; from {__name__} import detached_reader; detached_reader()"
    worker = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", entry], input=json.dumps(record),
                            text=True, capture_output=True, timeout=45, check=False)
    assert worker.returncode == 0, worker.stderr


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_future_cohorts_and_source_order_do_not_change_sealed_prefix(feedback):
    prepared_plans = [prepare_bar1m_close(*delayed_pool_case(**options), feedback_policy=feedback) for options in (
        {}, {"reverse": True}, {"left": ("100", "90", "120"), "right": ("100", "110", "120")},
    )]
    assert prepared_plans[0].plan.plan_fingerprint != prepared_plans[2].plan.plan_fingerprint
    prefixes = []
    for prepared in prepared_plans:
        with Bar1MCloseStreamV1(prepared, horizon=C4) as owner:
            actor = CrossActor()
            owner.drain(actor)
            result = owner.result()
            _assert_ledger(result, sell_lots=0, primary_mark="90", hedge_mark="110")
            assert ARRIVAL_EVENT not in _clock_events(result)
            sources = result.metadata[ACTIVE_MAINTENANCE_CONTRACT]
            assert not sources["executable_quotes"]
            prefixes.append((actor.views, _rows(result, "account.cash_postings"),
                             _rows(result, "account.terminal_positions"),
                             sorted((row["event_id"], row["value"], row["revision"], row["source_sequence"],
                                     _clock(row), row["known_utc_ns"]) for row in sources["point_events"])))
    assert prefixes[0] == prefixes[1] == prefixes[2]


@pytest.mark.parametrize("options,error", (
    ({"quote_age": 1}, "BAR1M_RISK_QUOTE_CLOCK"),
    ({"quote_at": ARRIVAL_AT + 1}, "BAR1M_RISK_QUOTE_CLOCK"),
    ({"arrival_at": C4}, "BAR1M_RISK_DELAY"),
), ids=("stale-quote", "future-quote", "arrival-at-seal"))
def test_delayed_pool_rejects_invalid_clocks(options, error):
    with pytest.raises(ValueError, match=error):
        prepare_bar1m_close(*delayed_pool_case(**options), feedback_policy=FEEDBACK_POLICIES[0])


def test_delayed_pool_refuses_posting_when_hedge_mark_expires_after_arrival():
    feedback = FEEDBACK_POLICIES[0]
    request, market = delayed_pool_case(right=("110", "110", "110"), hedge_expires_before_close=True)
    prepare_bar1m_close(request, market, feedback_policy=feedback)
    with pytest.raises(ValueError, match="MODELED_BAR_PATH_EXECUTION_TERMINAL") as fault:
        _execute(request, market, feedback)
    native = fault.value.quantbt_financial_partial
    partial = SimpleNamespace(native=native)
    assert native.order_execution.original_fill_count == 2
    assert {row["order_id"] for row in fills(partial)} == {ENTRY, HEDGE_ORDER}
    assert all(row["order_id"] != ARRIVAL_ORDER and row["reason"] != "MODELED_BAR_MAINTENANCE_CANCEL"
               for row in reports(partial))
    assert not any("maintenance" in row for row in native.modeled_bar_path_fills_v1()["rows"])

    # The same breach and quote can post when the hedge point covers close.
    covered, _ = _execute(*delayed_pool_case(right=("110", "110", "110"), detection_hedge_late=True), feedback)
    _assert_ledger(covered, sell_lots=4, primary_mark="90", hedge_mark="110")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_delayed_pool_keeps_working_protection_when_ioc_capacity_is_exhausted(feedback):
    request, market = delayed_pool_case()
    component = request.financial
    orders = component.order_bundle
    # Two filled entries and one working take-profit occupy all retained slots.
    orders = replace(orders, profile=replace(orders.profile, maximum_orders=3))
    request = replace(request, financial=replace(component, order_bundle=orders))
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)

    actor = CrossActor()
    with Bar1MCloseStreamV1(prepared, horizon=C5 + 19) as owner:
        owner.drain(actor)
        assert actor.views[-1] == [C5 + 19, 10, -10, 196, 10]
        owner.append(C5 + 20, expected_generation=0)
        with pytest.raises(ValueError, match="MODELED_BAR_PATH_EXECUTION_TERMINAL") as fault:
            owner.drain(actor)

    partial = SimpleNamespace(native=fault.value.quantbt_financial_partial)
    journal = reports(partial)
    child, = [row for row in journal if row["report_kind"] == 1 and row["economic_at"] == C4]
    assert {row["order_id"] for row in journal} == {ENTRY, HEDGE_ORDER, child["order_id"]}
    filled, working, _, pending = _order_state(partial, child["order_id"])
    assert (filled, working, pending) == (0, 4, "None")
    assert {row["order_id"] for row in fills(partial)} == {ENTRY, HEDGE_ORDER}
    assert all(row["order_id"] != ARRIVAL_ORDER and row["reason"] != "MODELED_BAR_MAINTENANCE_CANCEL"
               for row in journal)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_delayed_pool_uses_one_spare_slot_for_the_ioc(feedback):
    request, market = delayed_pool_case()
    component = request.financial
    orders = component.order_bundle
    orders = replace(orders, profile=replace(orders.profile, maximum_orders=4))
    request = replace(request, financial=replace(component, order_bundle=orders))
    result, _ = _execute(request, market, feedback)
    _assert_ledger(result, sell_lots=4, primary_mark="90", hedge_mark="110")

    journal = reports(result)
    child, = [row for row in journal if row["report_kind"] == 1 and row["economic_at"] == C4]
    retired, = [row for row in journal if row["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    accepted, filled = [row for row in journal if row["order_id"] == ARRIVAL_ORDER]
    assert retired["order_id"] == child["order_id"]
    assert (retired["report_kind"], accepted["report_kind"], filled["report_kind"]) == (7, 1, 3)
    assert retired["report_id"] < accepted["report_id"] < filled["report_id"]
    assert [_clock(row) for row in (retired, accepted, filled)] == [(C5, C5, C5 + 20)] * 3
    assert (filled["fill_price_ticks"], filled["fill_delta_lots"]) == (95, 4)


@pytest.mark.parametrize("account", (0, 1), ids=("trader", "donor"))
@pytest.mark.parametrize("last_eligible", (ARRIVAL_AT - 1, C5 - 1), ids=("before-arrival", "before-seal"))
def test_delayed_pool_rejects_a_stale_member_policy_before_opening(account, last_eligible):
    request, market = delayed_pool_case()
    component = request.financial
    orders = component.order_bundle
    profiles = tuple(replace(rule, maximum_age_ns=last_eligible - rule.effective_at)
                     if rule.account == account else rule for rule in orders.initial_risk.profiles)
    orders = replace(orders, initial_risk=replace(orders.initial_risk, profiles=profiles))
    request = replace(request, financial=replace(component, order_bundle=orders,
        risk_request=replace(component.risk_request, profiles=profiles)))

    with pytest.raises(ValueError, match="BAR1M_RISK_POLICY_COVERAGE"):
        prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])

    profiles = tuple(replace(rule, maximum_age_ns=C5 - rule.effective_at)
                     if rule.account == account else rule for rule in profiles)
    orders = replace(orders, initial_risk=replace(orders.initial_risk, profiles=profiles))
    request = replace(request, financial=replace(component, order_bundle=orders,
        risk_request=replace(component.risk_request, profiles=profiles)))
    prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])


@pytest.mark.parametrize("mutation,error", (
    (lambda row: replace(row, causes=tuple(cause for cause in row.causes if cause != FX_ID + 2)), "BAR1M_RISK_CAUSAL_ORDER"),
    (lambda row: replace(row, causes=tuple(cause for cause in row.causes if cause != HEDGE_MARK + 2)), "BAR1M_RISK_CAUSAL_ORDER"),
    (lambda row: replace(row, causes=tuple(cause for cause in row.causes if cause != DETECTION_EVENT)), "BAR1M_RISK_DELAY"),
    (lambda row: replace(row, payload=(1, *row.payload[1:])), "BAR1M_RISK_DELAY"),
    (lambda row: replace(row, payload=(row.payload[0], 1, *row.payload[2:])), "BAR1M_RISK_DELAY"),
    (lambda row: replace(row, event_id=DETECTION_EVENT), "BAR1M_RISK_IDENTITY"),
), ids=("missing-fx-cause", "missing-hedge-cause", "foreign-link", "wrong-account", "wrong-symbol", "duplicate-id"))
def test_delayed_pool_rejects_invalid_authority(mutation, error):
    request, market = delayed_pool_case()
    active = market.active_maintenance
    arrival, = active.additional_checks
    with pytest.raises(ValueError, match=error):
        bad = replace(market, active_maintenance=replace(active, additional_checks=(mutation(arrival),)))
        prepare_bar1m_close(request, bad, feedback_policy=FEEDBACK_POLICIES[0])


def test_delayed_pool_retains_same_minute_and_single_market_guards():
    feedback = FEEDBACK_POLICIES[0]
    request, market = delayed_pool_case(arrival_at=C3 + 28 * SECOND, quote_side=0)
    active = market.active_maintenance
    ordinary = replace(active.maintenance, kind="order_maintenance_ioc_v1", payload=active.maintenance.payload[:7])
    arrival, = active.additional_checks
    scoped = replace(arrival, causes=(MARK_ID + 1, FX_ID + 1, HEDGE_MARK + 1, DETECTION_EVENT))
    with pytest.raises(ValueError, match="BAR1M_RISK_DELAY"):
        prepare_bar1m_close(request, replace(market, active_maintenance=replace(
            active, maintenance=ordinary, additional_checks=(scoped,))), feedback_policy=feedback)

    pooled_request, _ = single_market_pool()
    isolated_request, isolated_market = cross_minute_case()
    component = isolated_request.financial
    pooled = pooled_request.financial
    orders = replace(component.order_bundle, initial_risk=pooled.order_bundle.initial_risk)
    pooled_request = replace(pooled_request, financial=replace(pooled, order_bundle=orders))
    with pytest.raises(ContractError, match="BAR1M_CROSS_MARGIN_SCOPE"):
        prepare_bar1m_close(pooled_request, replace(isolated_market, cross_margin_pool_id=market.cross_margin_pool_id),
                            feedback_policy=feedback)


def test_pre_detection_prefix_rejects_old_native_before_create(monkeypatch):
    prepared = prepare_bar1m_close(*delayed_pool_case(), feedback_policy=FEEDBACK_POLICIES[0])
    handshake = prepared.request.handshake
    descriptor = replace(handshake, required_capabilities=tuple(
        cap for cap in handshake.required_capabilities if cap != CAPABILITY))
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(q121_boundary_descriptor=lambda: asdict(descriptor)))
    with pytest.raises(ContractError, match=f"MISSING_NATIVE_CAPABILITY.*{CAPABILITY}"):
        Bar1MCloseStreamV1(prepared, horizon=C2)


@pytest.mark.skipif(os.environ.get("QUANTBT_NEXT07_RELEASED_NATIVE") != "1",
                    reason="requires the separately installed public 0.4.5 wheel")
def test_released_native_rejects_delayed_pool_before_owner(monkeypatch):
    from _quantbt_native import _quantbt_native as native
    from quantbt.backends import bar1m_stream_adapter

    assert version("quantbt-native") == native.version() == "0.4.5"
    assert "site-packages" in Path(native.__file__).resolve().parts
    capabilities = native.q121_boundary_descriptor()["required_capabilities"]
    assert BAR1M_CROSS_MINUTE_CAPABILITY in capabilities
    assert MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY in capabilities
    assert CAPABILITY not in capabilities

    def unexpected(*args, **kwargs):
        pytest.fail("predecessor ELF reached native owner creation")

    monkeypatch.setattr(bar1m_stream_adapter, "NativeFinancialStreamSessionV2", unexpected)
    prepared = prepare_bar1m_close(*delayed_pool_case(), feedback_policy=FEEDBACK_POLICIES[0])
    with pytest.raises(ContractError, match=f"MISSING_NATIVE_CAPABILITY.*{CAPABILITY}"):
        Bar1MCloseStreamV1(prepared, horizon=C2)


def test_apf_reads_the_committed_fill_at_the_client_cutoff(monkeypatch):
    from quantbt import QuantBTEndpoint
    from quantbt.core.financial_actual_clock import METADATA_KEY
    from quantbt.diagnostics.apf import EvidenceError, reconcile_execution
    from quantbt.diagnostics.quick_native_cash import native_closed_action
    from tests.apf_q12114.test_bridge import bindings, event, evidence

    result, _ = _execute(*delayed_pool_case(), FEEDBACK_POLICIES[0])
    _assert_ledger(result, sell_lots=4, primary_mark="90", hedge_mark="110")

    def unexpected(*args, **kwargs):
        pytest.fail("retained evidence consumer invoked the execution owner")

    monkeypatch.setattr(QuantBTEndpoint, "simulate", unexpected)
    clock = result.metadata[METADATA_KEY]
    clock.validate_native(result.native)
    fill, = (row for row in fills(result) if row["order_id"] == ARRIVAL_ORDER)
    receipt_at = C5 + 20
    assert _clock(fill) == (C5, C5, receipt_at)
    observed = event(
        event_id=str(fill["report_id"]), instrument_id="linear-0", quantity_unit="lots",
        economic_at_ns=fill["economic_at"], available_at_ns=fill["received_at"],
        quantity=fill["side"] * fill["fill_delta_lots"], fill_price=fill["fill_price_ticks"],
        fee=None, funding=None, borrow=None, reward=None, nav=None,
    )
    expected = dict(observed, economic_at_ns=C5, available_at_ns=receipt_at, quantity=-4, fill_price=95)
    scope = bindings(scope_id="next07-bar1m-cross-pool", currency="1", risk_numeraire="0",
                     execution_fidelity="MODELED_BAR1M_CROSS_POOL_DELAYED")
    planned = evidence("observed_intent_execution", events=[expected], available_at_ns=receipt_at, bindings=scope)
    retained = evidence("observed_record", events=[observed], available_at_ns=receipt_at, bindings=scope,
                        artifact_refs=[clock.identity])
    early = reconcile_execution(planned, retained, mode="observed_intent_execution", asof_ns=receipt_at - 1).data
    ready = reconcile_execution(planned, retained, mode="observed_intent_execution", asof_ns=receipt_at).data
    assert early["observed_events_retained"] == 0
    assert early["blockers"] == ["EVIDENCE_VINTAGE_NOT_AVAILABLE"]
    assert ready["observed_events_retained"] == 1
    assert ready["discrepancies"] == []
    assert not ready["claims"]["financial_reconciliation"]
    with pytest.raises(EvidenceError, match="original audited V4 owned-spot package result required"):
        native_closed_action(result, manifest={}, points=(), reporting=None)
