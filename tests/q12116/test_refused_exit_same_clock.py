"""An exit that the instrument rules always refuse is sent once, not until the clock runs out.

Spot, zero latency, no fees. A bracket buys five at 100 (t5). Last prints 110 at
t8 and 97 at t20; bids of five at 97 stand at t13 and t25. The price band is
80..120, so a target limited at 130 or a stop limited at 70 can never be placed.
"""

from dataclasses import fields, replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialReplayRequest
from quantbt.core.order_algorithms import AlgorithmBracket, ProfitTarget
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.order_execution_rules import OrderExecutionDefinition
from tests.algorithms_q12110.test_q12110_public import (
    balances, fills, observation, opportunity, reports, request, run, scheduled, task, template,
)

LOCI = pytest.mark.parametrize("locus", ["native", "client"])
# At the default max_microstep of 64 the unfixed engine failed from 23 up.
BUDGETS = pytest.mark.parametrize("budget", [4, 8, 22, 23, 32, 256])
ENTRY = [[5, 1, 100, 5]]


def build(locus, budget, *, target=130, target_lots=5, stop=97, stop_limit=None, seen=((8, 110), (20, 97)),
          entry=((5, 5),), offers=((13, 97, 5), (25, 97, 5)), blocker=None, microstep=64, maximum_lots=1000, base=0):
    policy = AlgorithmBracket(activation="incremental", oco="fill", source="last", stop_ticks=stop, stop_limit_ticks=stop_limit,
                              take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=target, lots=target_lots),))
    spec = task(policy, place=template(price_ticks=100, demand_count=5), starts_at=2, submit_at=2, locus=locus, maximum_actions=budget)
    rows = [opportunity(i, at, lots) for i, (at, lots) in enumerate(entry, 1)]
    rows += [opportunity(10 + i, at, lots, side=-1, price=price) for i, (at, price, lots) in enumerate(offers)]
    commands = () if blocker is None else (
        scheduled(template(order_id=900, command_id=9000, task_id=900, side=-1, price_ticks=119, demand_count=5), 6),
        replace(scheduled(OrderExecutionCommand(command_id=9001, action="cancel", order_id=900), blocker), event_id=40_001, source_sequence=1))
    value = request(spec, opportunities=tuple(sorted(rows, key=lambda row: row.available_at)), commands=commands, base=base,
                    observations=tuple(observation(i, at, price) for i, (at, price) in enumerate(seen, 1)))
    kept = {f.name: getattr(value, f.name) for f in fields(value) if f.init}
    book = value.order_bundle
    kept["order_bundle"] = replace(book, profile=replace(book.profile, maximum_orders=512),
                                   instruments=(replace(book.instruments[0], lower_price_ticks=80, upper_price_ticks=120, maximum_lots=maximum_lots),))
    kept["carry_bundle"] = CarryBundle((), max_microstep=microstep)
    return FinancialReplayRequest(**kept)


def changed(raw, at, heard_at=None, microstep=0, **binding):
    """The same request with one more instrument definition at `at`."""
    book = raw.order_bundle
    known = book.definition_events
    event = OrderExecutionDefinition(event_id=40_002 + len(known), source_id=90, source_sequence=len(known), economic_at=at,
                                     available_at=at, received_at=at if heard_at is None else heard_at, microstep=microstep,
                                     binding=replace(book.instruments[0], definition_revision=2 + len(known), **binding),
                                     display_alias="NEXT", price_tick_multiple=1)
    return replace(raw, order_bundle=replace(book, definition_events=(*known, event)))


def delayed(raw, submit, feedback):
    book = raw.order_bundle
    return replace(raw, order_bundle=replace(book, profile=replace(book.profile, submit_latency_ns=submit, feedback_latency_ns=feedback)))


def view(result):
    names = dict(dict(result.native.order_execution.enum_schema)["report_kind"])
    refused = [[row["economic_at"], row["reason"]] for row in reports(result) if names[row["report_kind"]] == "Rejected"]
    done = [[row["economic_at"], row["side"], row["fill_price_ticks"], row["fill_delta_lots"]] for row in fills(result)]
    money = balances(result)
    return done, refused, int(sum(money[0, 0][:3])), int(sum(money.get((0, 1), (0,))[:3]))


def state(result):
    return result.summary(include_completion=True)["algorithms"]["tasks"][0]


@BUDGETS
@LOCI
def test_a_refused_target_is_sent_once_and_the_stop_still_exits(locus, budget):
    done, refused, quote, base = view(run(build(locus, budget)))
    assert refused == [[8, "PRICE_BAND"]]
    assert done == ENTRY + [[25, -1, 97, 5]]
    assert (quote, base) == (20_000 - 500 + 485, 0)


@BUDGETS
@LOCI
def test_a_refused_stop_ends_the_task_and_keeps_the_position(locus, budget):
    result = run(build(locus, budget, stop_limit=70, seen=((8, 97),)))
    done, refused, quote, base = view(result)
    assert refused == [[8, "PRICE_BAND"]] and done == ENTRY and (quote, base) == (19_500, 5)
    assert state(result)["reason"] == "REFUSED_CHILD_REMAINDER"


@pytest.mark.parametrize("budget", [5, 8, 22, 23, 32, 256])
@LOCI
def test_a_refused_stop_leaves_the_working_target_alone(locus, budget):
    # Entry, target and stop need five actions: one stays reserved to cancel the target.
    # Two lots rest at 111 from t8; the stop for the other three is refused at t20.
    rows = [(25, 111, 2)]
    done, refused, quote, base = view(run(build(locus, budget, target=111, target_lots=2, stop_limit=70, offers=rows)))
    assert refused == [[20, "PRICE_BAND"]]
    assert done == ENTRY + [[25, -1, 111, 2]] and (quote, base) == (19_500 + 222, 3)


@pytest.mark.parametrize("budget", [4, 32])
@pytest.mark.parametrize("heard_at", [20, 40])
@LOCI
def test_a_new_definition_makes_the_refused_target_a_new_proposal(locus, heard_at, budget):
    """The band widens to 150 at t20. The next price wakes the task and 130 is accepted.

    A Client that hears of it at t40 still holds the order at t30 and sends it at t45.
    """
    raw = build(locus, budget, seen=((8, 110), (30, 111), (45, 112)), offers=((35, 131, 5), (50, 131, 5)))
    book = raw.order_bundle
    wide = replace(book.instruments[0], definition_revision=2, upper_price_ticks=150)
    change = OrderExecutionDefinition(event_id=40_002, source_id=90, source_sequence=0, economic_at=20, available_at=20,
                                      received_at=heard_at, binding=wide, display_alias="WIDE", price_tick_multiple=1)
    done, refused, quote, base = view(run(replace(raw, order_bundle=replace(book, definition_events=(change,)))))
    assert refused == [[8, "PRICE_BAND"]]
    sold_at = 50 if locus == "client" and heard_at == 40 else 35
    assert done == ENTRY + [[sold_at, -1, 131, 5]] and (quote, base) == (20_000 - 500 + 655, 0)


@pytest.mark.parametrize("budget", [8, 16, 32])
@pytest.mark.parametrize("latency", [(0, 0), (2, 3), (3, 1)])
@pytest.mark.parametrize("parts", [(2, 3), (2, 2), (1, 1, 3)])
@LOCI
def test_exits_in_flight_together_do_not_send_each_other_again(locus, parts, latency, budget):
    """Only targets sent before the first refusal comes back are refused, whatever their size."""
    entry = tuple((9 + i, lots) for i, lots in enumerate(parts))
    raw = build(locus, budget, entry=entry, seen=((7, 110), (60, 97)), offers=((70, 97, 5),))
    profile = replace(raw.order_bundle.profile, submit_latency_ns=latency[0], feedback_latency_ns=latency[1])
    done, refused, quote, base = view(run(replace(raw, order_bundle=replace(raw.order_bundle, profile=profile))))
    lots = sum(parts)
    assert len(refused) == (1 if latency == (0, 0) or locus == "native" else len(parts))
    assert {reason for _, reason in refused} == {"PRICE_BAND"}
    assert done[-1] == [70, -1, 97, lots] and (quote, base) == (20_000 - 3 * lots, 0)


@LOCI
def test_more_lots_do_not_make_a_price_acceptable(locus):
    done, refused, _, base = view(run(build(locus, 32, entry=((5, 2), (12, 3)), seen=((8, 110),))))
    assert refused == [[8, "PRICE_BAND"]]
    assert done == [[5, 1, 100, 2], [12, 1, 100, 3]] and base == 5


@pytest.mark.parametrize("budget,microstep", [(8, 64), (22, 64), (32, 1024)])
def test_a_refusal_that_can_clear_keeps_the_bounded_retry(budget, microstep):
    # Order 900 holds all five lots at t8, so the stop has no free inventory.
    result = run(build("client", budget, seen=((8, 97), (24, 97)), blocker=20, microstep=microstep))
    done, refused, quote, base = view(result)
    assert refused == [[8, "REDUCE_ONLY_NO_INVENTORY"]] * (budget - 2)
    assert done == ENTRY and (quote, base) == (19_500, 5)
    assert state(result)["reason"] == "MAXIMUM_ACTIONS"


def test_a_retry_budget_above_the_clock_limit_is_an_explicit_error():
    with pytest.raises(ValueError, match="generated order causal batch"):
        run(build("client", 32, seen=((8, 97), (24, 97)), blocker=20))


@pytest.mark.parametrize("feedback", [0, 10])
@pytest.mark.parametrize("narrow,wide,limit,reason", [
    ({}, {"lower_price_ticks": 60}, 70, "PRICE_BAND"),
    ({"maximum_lots": 4}, {"maximum_lots": 1000}, None, "QUANTITY_MAXIMUM"),
    ({"minimum_lots": 6}, {"minimum_lots": 1}, None, "QUANTITY_MINIMUM"),
    ({"upper_price_ticks": None}, {"upper_price_ticks": 120}, None, "UNBOUNDED_ORDER_PRICE"),
])
@LOCI
def test_a_refused_stop_waits_only_for_rules_its_actor_does_not_know(locus, narrow, wide, limit, reason, feedback):
    """The rules narrow at t7, refuse the stop at t16 and widen at t20. A refusal read at t26 is already out of date.

    A refusal read at once ends the task: no other child is left and nothing says that the rules will change.
    """
    raw = delayed(build(locus, 8, stop_limit=limit, seen=((16, 97),), offers=((30, 97, 5),)), 0, feedback)
    raw = changed(changed(raw, 7, **narrow), 20, **wide)
    result = run(raw)
    done, refused, quote, base = view(result)
    assert refused == [[16, reason]]
    if locus == "client" and feedback:
        assert done == ENTRY + [[30, -1, 97, 5]] and (quote, base) == (19_985, 0)
    else:
        ended = "MINIMUM_CHILD_REMAINDER" if reason == "QUANTITY_MINIMUM" else "REFUSED_CHILD_REMAINDER"
        assert done == ENTRY and (quote, base) == (19_500, 5) and state(result)["reason"] == ended


@BUDGETS
@LOCI
def test_a_market_stop_without_an_upper_band_is_sent_once(locus, budget):
    raw = build(locus, budget, seen=((8, 97),))
    book = raw.order_bundle
    open_ended = replace(book.instruments[0], upper_price_ticks=None)
    result = run(replace(raw, order_bundle=replace(book, instruments=(open_ended,))))
    done, refused, quote, base = view(result)
    assert refused == [[8, "UNBOUNDED_ORDER_PRICE"]] and done == ENTRY and (quote, base) == (19_500, 5)
    assert state(result)["reason"] == "REFUSED_CHILD_REMAINDER"


@pytest.mark.parametrize("budget", [4, 32])
@LOCI
def test_rules_that_change_later_in_the_refusal_nanosecond_release_the_target(locus, budget):
    raw = build(locus, budget, seen=((8, 110), (30, 111)), offers=((35, 131, 5),))
    done, refused, quote, base = view(run(changed(raw, 8, microstep=10, upper_price_ticks=150)))
    assert refused == [[8, "PRICE_BAND"]]
    assert done == ENTRY + [[35, -1, 131, 5]] and (quote, base) == (20_155, 0)


@pytest.mark.parametrize("budget,repeats", [(4, 1), (8, 9)])
@LOCI
def test_a_definition_that_repeats_the_rules_does_not_release_a_refused_target(locus, budget, repeats):
    """Each new definition cancels nothing here and changes no rule, so the stop keeps its action."""
    prices = [(8 + 4 * i, 110 + i) for i in range(repeats + 1)]
    raw = build(locus, budget, seen=(*prices, (60, 97)), offers=((70, 97, 5),))
    for i in range(repeats):
        raw = changed(raw, 10 + 4 * i)
    done, refused, quote, base = view(run(raw))
    assert refused == [[8, "PRICE_BAND"]]
    assert done == ENTRY + [[70, -1, 97, 5]] and (quote, base) == (19_985, 0)


@LOCI
def test_rules_that_return_after_a_change_are_judged_again(locus):
    """80..120, then 80..125, then 80..120: the third definition is a change, so 130 is refused once more."""
    raw = build(locus, 8, seen=((8, 110), (30, 111), (35, 112), (60, 97)), offers=((70, 97, 5),))
    raw = changed(raw, 10, upper_price_ticks=125)
    done, refused, quote, base = view(run(changed(raw, 20)))
    assert refused == [[8, "PRICE_BAND"], [30, "PRICE_BAND"]]
    assert done == ENTRY + [[70, -1, 97, 5]] and (quote, base) == (19_985, 0)
