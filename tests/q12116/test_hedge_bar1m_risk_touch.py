"""Point eligibility uses the modeled BAR1M visit while ledger posts at close."""

from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts.contingent import LevelSpecV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import maintenance_check
from quantbt.planning.bar1m import prepare_bar1m_close

from tests.contracts.test_oma_minute_resolution import bundle
from . import test_hedge_bar1m as hedge

TOUCH = hedge.C3 + 16 * hedge.SECOND
RECHECK = 301
SECOND_MARK = 401
SECOND_FX = 501


def _points(market, *, earlier=False, next_mark="100", delay_kind=None):
    active = market.active_maintenance
    points = active.point_risk
    groups = {}
    for row in points.source.rows:
        group = groups.setdefault(row.kind, [])
        values = row.to_dict()
        if earlier or delay_kind is not None:
            for field in ("event_ns", "effective_from_ns", "effective_to_ns",
                          "known_ns", "available_ns", "received_ns"):
                values[field] -= 10 * hedge.SECOND
        if group:
            if row.kind == "mark":
                values["payload"]["value"] = next_mark
            if row.kind == delay_kind:
                # Coverage and value are unchanged. This update only arrives
                # after its predecessor expires and the resting order touches.
                for field in ("available_ns", "received_ns"):
                    values[field] += 10 * hedge.SECOND
        group.append(values)
    source = bundle("bar1m-touch-risk-points", tuple(groups.values()))
    points = replace(points, source=source, risk_interval=source.request.interval)
    return replace(market, active_maintenance=replace(active, point_risk=points))


def _case(*, earlier=False, delay_kind=None, recheck=False):
    data, market = hedge.cover_case(volume="3")
    orders = data.order_bundle
    bracket, = orders.algorithm_bundle.tasks
    target, = bracket.policy.take_profits
    trigger_ticks, limit_ticks = (30, 35) if recheck else (11, 12)
    target = replace(target, trigger=LevelSpecV1("distance_ticks", trigger_ticks),
                     limit=LevelSpecV1("distance_ticks", limit_ticks))
    bracket = replace(bracket, policy=replace(bracket.policy, take_profits=(target,)))
    sides = ((hedge.SHORT, "short"), (hedge.COVER, "long"), (hedge.REDUCTION, "long"))
    if recheck:
        sides += ((RECHECK, "long"),)
    setup = hedge.hedge_order_sides(account=0, symbol=0, started_at=orders.started_at,
        sides=(*sides, *(
            (order, "long") for order in range(hedge.ENTRY, hedge.ENTRY + bracket.maximum_actions))))
    orders = replace(orders, algorithm_bundle=replace(orders.algorithm_bundle, tasks=(bracket,)))
    data = replace(data, carry_bundle=replace(data.carry_bundle, events=(setup,)), order_bundle=orders)
    bars = [row.to_dict() for row in market.execution_minutes.rows]
    bars[1]["payload"]["high"] = "115"
    market = replace(market, execution_minutes=hedge.derivative_bundle("bar1m-touch-risk-depth", (bars,)))
    market = _points(market, earlier=earlier, next_mark="40" if recheck else "100", delay_kind=delay_kind)
    if recheck:
        # Before the fills at tick 112 the 40 mark creates a deficit.
        # The reduction retires it before this exact-cursor check.
        data = replace(data, opening_balances=((0, 1, (150, *hedge.ZERO[1:])),))
        mandate = maintenance_check(
            event_id=601, source_id=10_600, source_sequence=1, at=TOUCH,
            account=0, symbol=0, order_id=RECHECK, task_id=RECHECK, command_id=RECHECK,
            maximum_lots=10, limit_ticks=83, causes=(SECOND_MARK, SECOND_FX),
        )
        mandate = hedge.maintenance_by_side(mandate, "long")
        active = market.active_maintenance
        market = replace(market, active_maintenance=replace(active, additional_checks=(mandate,)))
    sell = replace(hedge.place(hedge.COVER, 0, lots=2, side=-1, price=112).command, reduce_only=True)
    schedule = ((hedge.ORDINARY_AT, hedge.place(hedge.SHORT, 0, lots=6, side=-1, price=110).command),
                (hedge.COVER_FIRST, sell))
    decisions = tuple(sorted({*orders.decision_times, *(at for at, _ in schedule)}))
    component = replace(data, order_bundle=replace(data.order_bundle, decision_times=decisions))
    return FinancialExecutionRequestV1(financial=component), market, schedule


def _run_with_checkpoint(request, market, schedule, feedback):
    actor = hedge.CoverActor(schedule)
    baseline = hedge.endpoint().simulate(financial_request=request, market_inputs=market,
                                         strategy=actor, feedback_policy=feedback)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    warm_actor = hedge.CoverActor(schedule)
    with Bar1MCloseStreamV1(prepared, horizon=hedge.C3 + 25) as warm:
        warm.drain(warm_actor)
        prefix = warm.result()
        caller = json.dumps(sorted(warm_actor.submitted)).encode()
        checkpoint = warm.checkpoint(caller_schema=hedge.CALLER, caller_state=caller)
        warm.append(hedge.END, expected_generation=0)
        warm.drain(warm_actor)
        continued = warm.result(finalize=True)
        assert hedge.facts(continued) == hedge.facts(baseline)
        assert continued.native.modeled_bar_path_fills_v1() == baseline.native.modeled_bar_path_fills_v1()
        assert warm_actor.submitted == actor.submitted
    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, restored = Bar1MCloseStreamV1.restore(prepared, packet,
        expected_sha256=checkpoint.fingerprint, caller_schema=hedge.CALLER)
    with cold:
        assert restored == caller
        cold_actor = hedge.CoverActor(schedule, json.loads(restored))
        cold.append(hedge.END, expected_generation=0)
        cold.drain(cold_actor)
        result = cold.result(finalize=True)
        assert hedge.facts(result) == hedge.facts(baseline)
        assert result.native.modeled_bar_path_fills_v1() == baseline.native.modeled_bar_path_fills_v1()
        assert cold_actor.submitted == actor.submitted
    accepted, = [row for row in hedge.reports(prefix) if row["order_id"] == hedge.COVER]
    assert (accepted["report_kind"], accepted["working_count"]) == (1, 2)
    return baseline


def _assert_matched(result, *, cash):
    fills = hedge.fills(result)
    first, second, ordinary, owned = fills
    assert [(row["order_id"], row["fill_price_ticks"], row["fill_delta_lots"])
            for row in (first, second, ordinary)] == [
        (hedge.ENTRY, 100, 10), (hedge.SHORT, 110, 6), (hedge.COVER, 112, 2)]
    assert (owned["order_id"], owned["fill_price_ticks"], owned["fill_delta_lots"]) == (101, 112, 1)
    assert [hedge._clock(row) for row in fills[2:]] == [(hedge.C4, hedge.C4, hedge.C4 + 20)] * 2
    audit = result.native.modeled_bar_path_fills_v1()["rows"][2:]
    assert [(row["report_id"], row["segment"], row["distance_ticks"]) for row in audit] == [
        (ordinary["report_id"], 0, 12), (owned["report_id"], 0, 12)]
    assert "protection" not in audit[0]
    assert audit[1]["protection"]["trigger_price_ticks"] == 111
    assert len({row["operation_id"] for row in audit}) == 2
    assert {(row["position_side"], row["lots"], row["realized_native_count"])
            for row in hedge._rows(result, "account.terminal_positions")} == {("long", 7, 36), ("short", -6, 0)}
    wallet, = hedge._rows(result, "account.terminal_balances")
    assert (wallet["available"], wallet["reserved"], wallet["principal"]) == (cash, 0, 0)
    assert [row["count"] for row in hedge._rows(result, "account.fees")] == [2, 2, 2, 2]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("earlier", (False, True), ids=("point-after-touch", "point-before-touch"))
def test_bar1m_standing_and_bracket_share_touch_with_current_mark_and_fx(feedback, earlier):
    request, market, schedule = _case(earlier=earlier)
    points = market.active_maintenance.point_risk
    for kind in ("mark", "fx"):
        old, new = (row for row in points.source.rows if row.kind == kind)
        origin = points.clock_origin_ns
        assert old.payload == new.payload
        if earlier:
            assert new.available_ns - origin < TOUCH < hedge.C4 < new.effective_to_ns - origin
        else:
            assert old.available_ns - origin < TOUCH < old.effective_to_ns - origin < hedge.C4
            assert new.available_ns - origin > TOUCH
    result = _run_with_checkpoint(request, market, schedule, feedback)
    _assert_matched(result, cash=1028)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("kind", ("mark", "fx"))
def test_bar1m_genuinely_stale_touch_cannot_use_the_later_point(feedback, kind):
    request, market, schedule = _case(delay_kind=kind)
    points = market.active_maintenance.point_risk
    old, new = (row for row in points.source.rows if row.kind == kind)
    origin = points.clock_origin_ns
    assert old.effective_to_ns == new.effective_from_ns
    assert old.effective_to_ns - origin < TOUCH < new.available_ns - origin < hedge.C4
    ready, = (row for row in points.source.rows
              if row.kind != kind and row.available_ns - origin <= TOUCH < row.effective_to_ns - origin)
    assert ready.effective_from_ns == new.effective_from_ns
    result = _run_with_checkpoint(request, market, schedule, feedback)
    ordinary, = [row for row in hedge.reports(result) if row["order_id"] == hedge.COVER and row["report_kind"] != 1]
    assert (ordinary["report_kind"], ordinary["reason"], ordinary["terminal_unfilled_count"],
            hedge._clock(ordinary)) == (
        7, "order risk valuation/profile unavailable", 2, (hedge.C4, hedge.C4, hedge.C4 + 20))
    assert all(row["order_id"] != hedge.COVER for row in hedge.fills(result))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_bar1m_touch_reductions_precede_maintenance_at_the_same_cursor(feedback):
    request, market, schedule = _case(earlier=True, recheck=True)
    result = _run_with_checkpoint(request, market, schedule, feedback)
    fills = hedge.fills(result)
    assert [(row["order_id"], row["fill_price_ticks"], row["fill_delta_lots"]) for row in fills] == [
        (hedge.ENTRY, 100, 10), (hedge.SHORT, 110, 6), (hedge.COVER, 112, 2)]
    assert hedge._clock(fills[-1]) == (hedge.C4, hedge.C4, hedge.C4 + 20)
    assert {(row["position_side"], row["lots"], row["realized_native_count"])
            for row in hedge._rows(result, "account.terminal_positions")} == {("long", 8, 24), ("short", -6, 0)}
    wallet, = hedge._rows(result, "account.terminal_balances")
    assert (wallet["available"], wallet["reserved"], wallet["principal"]) == (168, 0, 0)
    assert [row["count"] for row in hedge._rows(result, "account.fees")] == [2, 2, 2]
    assert all(row["order_id"] != RECHECK for row in hedge.reports(result))
