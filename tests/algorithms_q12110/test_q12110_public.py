"""Independent tiny public-route oracles, authored without executing the suite.

No mocked matching, native fallback, candidate skip or new task-output getters.
All amounts are integer BASE/QUOTE counts; clocks span 0..100 nanoseconds.
"""
import copy
from dataclasses import FrozenInstanceError, replace
import pickle

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel,
    LiquidityExecutionProfile,
)
from quantbt.core.order_algorithms import (
    AlgorithmBbo, AlgorithmBracket, AlgorithmChase, AlgorithmSlicing, AlgorithmTrailing,
    BboReference, ExecutionAlgorithmBundle, ExecutionAlgorithmObservation,
    ExecutionAlgorithmTask, ProfitTarget, TrailingDistance,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile, OrderExecutionScheduledCommand,
)


def reference(**changes):
    values = dict(same_side=False, level=1, offset_ticks=0,
                  maximum_age_ns=1000, resolve="decision")
    values.update(changes)
    return BboReference(**values)


def template(**changes):
    values = dict(command_id=100, order_id=100, task_id=77, revision_id=1,
                  action="place", account=0, symbol=0, side=1, style="limit",
                  price_ticks=100, tif="gtc", demand_unit="lots", demand_count=5,
                  reduce_only=False, post_only=False)
    values.update(changes)
    return OrderExecutionCommand(**values)


def task(policy, *, place=None, **changes):
    values = dict(policy_id=1, profile_revision=1, locus="client", starts_at=2,
                  submit_at=2, deadline_at=90, maximum_actions=32,
                  command_id_base=1000, template=template() if place is None else place,
                  policy=policy)
    values.update(changes)
    return ExecutionAlgorithmTask(**values)


def book(index, at, *, bids=((99, 10),), asks=((100, 10),), received_at=None):
    levels = tuple(LiquidityExecutionLevel(side=side, price_ticks=price, lots=lots)
                   for side, values in ((1, bids), (-1, asks)) for price, lots in values)
    return LiquidityExecutionEvent(event_id=10_000 + index, source_id=71,
        source_sequence=index, economic_at=at, available_at=at,
        received_at=at if received_at is None else received_at, kind="snapshot",
        symbol=0, epoch=1, sequence=index, levels=levels)


def opportunity(index, at, lots, *, side=1, price=100):
    return OrderExecutionOpportunity(event_id=20_000 + index, source_id=500 + index,
        source_sequence=0, economic_at=at, available_at=at, received_at=at,
        liquidity_id=index, symbol=0, side=side, price_ticks=price, lots=lots,
        role="taker", maximum_age_ns=0)


def observation(index, at, price, *, source="last", received_at=None):
    return ExecutionAlgorithmObservation(event_id=30_000 + index, source_id=700,
        source_sequence=index, economic_at=at, available_at=at,
        received_at=at if received_at is None else received_at,
        symbol=0, source=source, price_ticks=price)


def scheduled(command, at):
    return OrderExecutionScheduledCommand(command=command, event_id=40_000,
        source_id=800, source_sequence=0, economic_at=at, available_at=at, received_at=at)


def request(spec, *, books=(), opportunities=(), observations=(), retention="audit",
            decisions=(), commands=(), base=0, submit_latency=0, cancel_latency=0,
            amend_latency=0, feedback_latency=0):
    liquidity = None if not books else LiquidityExecutionBundle(
        profile=LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic",
                                         maximum_age_ns=1000, maximum_levels=10),
        events=books)
    orders = OrderExecutionBundle(
        profile=OrderExecutionProfile(revision=1, maximum_orders=32,
            maximum_reports_per_order=64, maximum_commands_per_callback=8,
            submit_latency_ns=submit_latency, cancel_latency_ns=cancel_latency,
            amend_latency_ns=amend_latency, feedback_latency_ns=feedback_latency),
        instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1,
            kind="spot", base=1, quote=0, price_quantum="1", quantity_quantum="1",
            minimum_lots=1, maximum_lots=1000, minimum_quote_notional_count=0,
            lower_price_ticks=1, upper_price_ticks=1000),),
        scheduled_commands=commands, opportunities=opportunities,
        decision_times=decisions, liquidity_bundle=liquidity,
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(spec,), observations=observations))
    price = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=1000)
    return FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        operations=(), as_of=100, reporting_currency=0, fx=(price(1.0), price(100.0)),
        opening_balances=((0, 0, (20_000, 0, 0, 0, 0, 0, 0)),
                          (0, 1, (base, 0, 0, 0, 0, 0, 0))),
        retention=retention, admission="model_proposal", order_bundle=orders)


def endpoint(retention="audit", *, strategy=False):
    return QuantBTEndpoint.event_driven(
        input_mode="strategy" if strategy else "orders",
        profile={"score": "optimize", "compact": "research", "audit": "audit"}[retention],
        backend="rust", accounting_backend="native_currency_v1")


def run(value, strategy=None):
    return endpoint(value.retention, strategy=strategy is not None).simulate(
        financial_request=value, strategy=strategy)


def rows(output, getter, valid=None):
    _, _, width, names = next(item for item in output.array_schema if item[0] == getter)
    values = getattr(output, getter)
    assert values is not None, f"audit fixture requires {getter}"
    values = values.reshape(-1, width)
    masks = None if valid is None else getattr(output, valid).reshape(-1, width)
    return [dict(zip(names, (value.item() if masks is None or masks[index, column] else None
                            for column, value in enumerate(row)), strict=True))
            for index, row in enumerate(values)]


def joined(output, groups):
    tables = [rows(output, getter, valid) for getter, valid in groups]
    result = []
    for aligned in zip(*tables, strict=True):
        combined = {}
        for row in aligned:
            combined.update(row)
        result.append(combined)
    return result


def orders(result):
    output = result.native.order_execution
    return joined(output, (("order_ids", "order_ids_valid"),
        ("order_quantities", "order_quantities_valid"),
        ("order_terms", "order_terms_valid"), ("order_codes", "order_codes_valid"),
        ("order_sides", None), ("order_flags", None)))


def commands(result):
    output = result.native.order_execution
    return joined(output, (("command_ids", "command_ids_valid"),
        ("command_times", "command_times_valid"), ("command_counts", "command_counts_valid"),
        ("command_codes", "command_codes_valid"), ("command_sides", "command_sides_valid"),
        ("command_flags", "command_flags_valid")))


def reports(result):
    output = result.native.order_execution
    result_rows = joined(output, (("report_ids", "report_ids_valid"),
        ("report_times", None), ("report_quantities", "report_quantities_valid"),
        ("report_codes", "report_codes_valid"), ("report_sides", "report_sides_valid"),
        ("report_fill_delta_lots", None),
        ("report_fill_price_ticks", "report_fill_price_valid")))
    for row, reason in zip(result_rows, output.report_reasons, strict=True):
        row["reason"] = reason
    return result_rows


def fills(result, *, side=None):
    return [row for row in reports(result)
            if row["report_kind"] == 3 and (side is None or row["side"] == side)]


def balances(result):
    native = result.native
    return {tuple(int(value) for value in key): tuple(int(value) for value in counts)
            for key, counts in zip(native.balance_keys.reshape(-1, 2),
                                   native.balance_counts.reshape(-1, 7), strict=True)}


def assert_finances(result, *, quote, base):
    counts = balances(result)
    assert sum(counts.get((0, 0), (0,) * 7)[:3]) == quote
    assert sum(counts.get((0, 1), (0,) * 7)[:3]) == base
    assert all(row[3:] == (0, 0, 0, 0) for row in counts.values())
    assert result.nav == quote + 100 * base


def market_slicing(*, twap=False, child=2, seed=None):
    return AlgorithmSlicing(child_count=child, minimum_child_count=1,
                            cadence_ns=10, twap=twap, random_seed=seed)


def protection(*, source="last", activation="incremental", limit=None, profits=()):
    return AlgorithmBracket(activation=activation, oco="fill", source=source,
                            stop_ticks=95, stop_limit_ticks=limit, take_profits=profits)


@pytest.mark.parametrize("level", [1, 3, 7])
@pytest.mark.parametrize("side,same_side", [(1, True), (1, False), (-1, True), (-1, False)])
def test_bbo_maps_general_level_and_relation_to_an_accepted_limit(side, same_side, level):
    bids = tuple((99 - 2 * index, 10) for index in range(8))
    asks = tuple((100 + 2 * index, 10) for index in range(8))
    selected = bids if (side == 1) == same_side else asks
    expected = selected[level - 1][0]
    spec = task(AlgorithmBbo(reference=reference(same_side=same_side, level=level)),
                place=template(side=side))
    result = run(request(spec, books=(book(1, 1, bids=bids, asks=asks),),
                         base=5 if side == -1 else 0))
    accepted = [row for row in reports(result) if row["report_kind"] == 1]
    assert len(accepted) == 1 and accepted[0]["accepted_count"] == 5
    order = next(row for row in orders(result) if row["order_id"] == accepted[0]["order_id"])
    assert order["price_ticks"] == expected and order["style"] == 1
    assert order["task_id"] == 77
    if same_side:
        assert fills(result) == []
    else:
        actual = fills(result)
        assert sum(row["fill_delta_lots"] for row in actual) == 5
        assert {row["fill_price_ticks"] for row in actual} == ({100} if side == 1 else {99})


@pytest.mark.parametrize("resolve,locus,submit_at,latency,expected", [
    ("decision", "client", 5, 0, 100),
    ("refresh", "client", 5, 0, 110),
    ("arrival", "native", 2, 3, 110),
])
def test_bbo_resolve_clocks_select_decision_submit_or_actual_arrival_book(
        resolve, locus, submit_at, latency, expected):
    spec = task(AlgorithmBbo(reference=reference(resolve=resolve)),
                locus=locus, submit_at=submit_at)
    result = run(request(spec, submit_latency=latency, books=(
        book(1, 1), book(2, 4, bids=((109, 10),), asks=((110, 10),)))))
    accepted = [row for row in reports(result) if row["report_kind"] == 1]
    assert len(accepted) == 1
    assert accepted[0]["economic_at"] == 5
    assert orders(result)[0]["price_ticks"] == expected
    assert [row["price_ticks"] for row in commands(result) if row["command_kind"] == 0] == [expected]


@pytest.mark.parametrize("ref", [reference(level=2), reference(maximum_age_ns=0)],
                         ids=["missing-level", "stale-at-decision"])
def test_unavailable_bbo_reference_cannot_create_an_accepted_child_or_fill(ref):
    result = run(request(task(AlgorithmBbo(reference=ref)), books=(book(1, 1),)))
    assert fills(result) == []
    assert not [row for row in reports(result) if row["report_kind"] == 1]
    assert not [row for row in commands(result) if row["command_kind"] == 0]
    assert_finances(result, quote=20_000, base=0)


def test_bbo_signed_tick_offset_changes_limit_not_actual_better_execution_price():
    result = run(request(task(AlgorithmBbo(reference=reference(offset_ticks=2))),
                         books=(book(1, 1),)))
    assert orders(result)[0]["price_ticks"] == 102
    assert [(row["fill_price_ticks"], row["fill_delta_lots"]) for row in fills(result)] == [(100, 5)]
    assert_finances(result, quote=19_500, base=5)


@pytest.mark.parametrize("twap", [False, True], ids=["visible-slicing", "twap"])
def test_two_lot_children_complete_five_actual_lots_on_sparse_opportunities(twap):
    spec = task(market_slicing(twap=twap), place=template(style="market", price_ticks=None))
    result = run(request(spec, opportunities=(opportunity(1, 3, 2),
        opportunity(2, 20, 2), opportunity(3, 40, 1))))
    actual = fills(result)
    assert [(row["economic_at"], row["fill_delta_lots"]) for row in actual] == [(3, 2), (20, 2), (40, 1)]
    assert sum(row["actual_fill_lots"] for row in orders(result)) == 5
    placed = [row for row in commands(result) if row["command_kind"] == 0]
    assert all(1 <= row["demand_count"] <= 2 for row in placed)
    assert_finances(result, quote=19_500, base=5)


def test_child_acceptance_without_liquidity_does_not_turn_one_actual_lot_into_five():
    spec = task(market_slicing(), place=template(style="market", price_ticks=None))
    result = run(request(spec, opportunities=(opportunity(1, 3, 1),)))
    assert sum(row["fill_delta_lots"] for row in fills(result)) == 1
    assert sum(row["actual_fill_lots"] for row in orders(result)) == 1
    assert any(row["accepted_count"] == 2 for row in reports(result) if row["report_kind"] == 1)
    assert_finances(result, quote=19_900, base=1)


def test_cancel_pending_old_child_late_fill_does_not_restore_its_target_twice():
    result = run(request(task(market_slicing()), cancel_latency=4, feedback_latency=2,
        opportunities=(opportunity(1, 3, 1), opportunity(2, 14, 1),
                       opportunity(3, 29, 2), opportunity(4, 50, 1))))
    actual = fills(result)
    assert [(row["economic_at"], row["fill_delta_lots"]) for row in actual] == [
        (3, 1), (14, 1), (29, 2), (50, 1)]
    assert actual[0]["order_id"] == actual[1]["order_id"]
    old_order = actual[0]["order_id"]
    cancels = [row for row in commands(result)
               if row["order_id"] == old_order and row["command_kind"] == 1]
    assert cancels and cancels[0]["requested_at"] <= 14 < cancels[0]["requested_at"] + 4
    replacements = [row for row in commands(result)
                    if row["command_kind"] == 0 and row["order_id"] != old_order]
    assert replacements and min(row["requested_at"] for row in replacements) >= 16
    assert sum(row["actual_fill_lots"] for row in orders(result)) == 5
    assert_finances(result, quote=19_500, base=5)


def test_seeded_visible_children_are_repeatable_without_changing_total_actual_demand():
    spec = task(market_slicing(seed=7), place=template(style="market", price_ticks=None))
    value = request(spec, books=(book(1, 1, asks=((100, 5),)),))
    first, second = run(value), run(value)
    assert commands(first) == commands(second)
    assert fills(first) == fills(second)
    assert sum(row["fill_delta_lots"] for row in fills(first)) == 5
    assert_finances(first, quote=19_500, base=5)


def test_chase_deadline_cancels_honest_remainder_without_implicit_market_order():
    policy = AlgorithmChase(reference=reference(same_side=True), cadence_ns=5,
                            max_attempts=3, max_distance_ticks=20)
    result = run(request(task(policy, place=template(post_only=True), deadline_at=12), books=(
        book(1, 1, asks=((101, 10),)),
        book(2, 4, bids=((100, 10),), asks=((102, 10),)),
        book(3, 6, bids=((101, 10),), asks=((103, 10),)))))
    placed = [row for row in commands(result) if row["command_kind"] == 0]
    assert placed and all(row["style"] == 1 and row["post_only"] for row in placed)
    assert any(row["command_kind"] == 1 for row in commands(result))
    assert all(row["working"] == 0 for row in orders(result))
    assert fills(result) == []
    assert_finances(result, quote=20_000, base=0)


def test_chase_post_only_rejected_amendment_retains_previous_accepted_revision():
    policy = AlgorithmChase(reference=reference(same_side=True), cadence_ns=5,
                            max_attempts=2, max_distance_ticks=20)
    result = run(request(task(policy, place=template(post_only=True), deadline_at=12),
        submit_latency=3, amend_latency=3, books=(
            book(1, 1, asks=((101, 10),)),
            book(2, 6, bids=((100, 10),), asks=((102, 10),)),
            book(3, 9, bids=((98, 10),), asks=((99, 10),)))))
    amendments = [row for row in commands(result) if row["command_kind"] == 2]
    assert amendments and amendments[0]["price_ticks"] == 100
    rejected = [row for row in reports(result)
                if row["command_id"] == amendments[0]["command_id"] and row["report_kind"] == 2]
    assert rejected and rejected[0]["reason"] == "POST_ONLY_WOULD_TAKE"
    old = next(row for row in orders(result) if row["order_id"] == amendments[0]["order_id"])
    initial = next(row for row in reports(result)
                   if row["order_id"] == old["order_id"] and row["report_kind"] == 1)
    assert old["price_ticks"] == 99 and old["revision_id"] == initial["revision_id"]
    assert fills(result) == []
    assert_finances(result, quote=20_000, base=0)


@pytest.mark.parametrize("source", ["last", "mark", "index"])
def test_partial_entry_protects_only_three_actual_lots_not_ten_requested(source):
    spec = task(protection(source=source),
                place=template(style="market", price_ticks=None, demand_count=10))
    result = run(request(spec, opportunities=(opportunity(1, 3, 3),
        opportunity(2, 6, 10, side=-1, price=90)),
        observations=(observation(1, 5, 90, source=source),)))
    assert sum(row["fill_delta_lots"] for row in fills(result, side=1)) == 3
    assert [(row["fill_price_ticks"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(90, 3)]
    exits = [row for row in commands(result) if row["command_kind"] == 0 and row["side"] == -1]
    assert exits and all(row["demand_count"] == 3 and row["reduce_only"] for row in exits)
    assert_finances(result, quote=19_970, base=0)


def test_full_or_cancel_protection_waits_for_partial_parent_cancel_ack():
    cancel = OrderExecutionCommand(command_id=9000, action="cancel", order_id=100)
    spec = task(protection(activation="full_or_cancel"),
                place=template(style="market", price_ticks=None, demand_count=10))
    result = run(request(spec, commands=(scheduled(cancel, 6),),
        opportunities=(opportunity(1, 3, 3), opportunity(2, 9, 3, side=-1, price=90)),
        observations=(observation(1, 4, 90), observation(2, 8, 90))))
    exits = [row for row in commands(result) if row["command_kind"] == 0 and row["side"] == -1]
    assert exits and all(row["requested_at"] >= 6 and row["demand_count"] == 3 for row in exits)
    assert [(row["economic_at"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(9, 3)]
    assert_finances(result, quote=19_970, base=0)


def test_stop_limit_gap_triggers_a_real_limit_but_does_not_fill_at_the_stop():
    spec = task(protection(limit=94), place=template(style="market", price_ticks=None))
    result = run(request(spec, opportunities=(opportunity(1, 3, 5),
        opportunity(2, 6, 5, side=-1, price=90)), observations=(observation(1, 5, 90),)))
    exits = [row for row in commands(result) if row["command_kind"] == 0 and row["side"] == -1]
    assert exits and all(row["style"] == 1 and row["price_ticks"] == 94 for row in exits)
    assert fills(result, side=-1) == []
    assert_finances(result, quote=19_500, base=5)


@pytest.mark.parametrize("other_source", ["mark", "index"])
def test_unselected_trigger_source_cannot_execute_last_price_protection(other_source):
    spec = task(protection(source="last"), place=template(style="market", price_ticks=None))
    result = run(request(spec, opportunities=(opportunity(1, 3, 5),
        opportunity(2, 6, 5, side=-1, price=90)),
        observations=(observation(1, 5, 90, source=other_source),)))
    assert fills(result, side=-1) == []
    assert not [row for row in commands(result) if row["command_kind"] == 0 and row["side"] == -1]
    assert_finances(result, quote=19_500, base=5)


def test_split_profit_targets_exit_two_then_three_lots_without_overselling():
    profits = (ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=2),
               ProfitTarget(trigger_ticks=120, limit_ticks=120, lots=3))
    spec = task(protection(profits=profits), place=template(style="market", price_ticks=None))
    result = run(request(spec, opportunities=(opportunity(1, 3, 5),
        opportunity(2, 6, 2, side=-1, price=110), opportunity(3, 9, 3, side=-1, price=120)),
        observations=(observation(1, 5, 110), observation(2, 8, 120))))
    assert [(row["fill_price_ticks"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(110, 2), (120, 3)]
    assert all(row["reduce_only"] for row in orders(result) if row["side"] == -1)
    assert_finances(result, quote=20_080, base=0)


def test_ordered_trailing_100_110_105_executes_only_after_the_downward_crossing():
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5))
    spec = task(policy, place=template(style="market", price_ticks=None))
    result = run(request(spec, opportunities=(opportunity(1, 3, 5),
        opportunity(2, 7, 5, side=-1, price=104)), observations=(
            observation(1, 4, 100), observation(2, 5, 110), observation(3, 6, 105))))
    exits = [row for row in commands(result) if row["command_kind"] == 0 and row["side"] == -1]
    assert exits and all(row["requested_at"] >= 6 for row in exits)
    assert [(row["economic_at"], row["fill_price_ticks"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(7, 104, 5)]
    assert_finances(result, quote=20_020, base=0)


def test_later_high_cannot_raise_the_stop_before_an_earlier_low_observation():
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=15))
    result = run(request(task(policy, place=template(style="market", price_ticks=None)),
        opportunities=(opportunity(1, 3, 5), opportunity(2, 7, 5, side=-1, price=90)),
        observations=(observation(1, 4, 100), observation(2, 5, 90), observation(3, 6, 110))))
    # At the low, the stop is 85. The later high raises it to 95, not retroactively.
    assert fills(result, side=-1) == []
    assert not [row for row in commands(result) if row["command_kind"] == 0 and row["side"] == -1]
    assert_finances(result, quote=19_500, base=5)


def test_trailing_stop_limit_gap_remains_unfilled_without_compatible_liquidity():
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5),
                               stop_limit_offset_ticks=1)
    result = run(request(task(policy, place=template(style="market", price_ticks=None)),
        opportunities=(opportunity(1, 3, 5), opportunity(2, 7, 5, side=-1, price=90)),
        observations=(observation(1, 4, 100), observation(2, 6, 90))))
    exits = [row for row in commands(result) if row["command_kind"] == 0 and row["side"] == -1]
    assert exits and all(row["price_ticks"] == 94 and row["style"] == 1 for row in exits)
    assert fills(result, side=-1) == []
    assert_finances(result, quote=19_500, base=5)


def test_trailing_activation_threshold_does_not_create_early_protection_fills():
    policy = AlgorithmTrailing(source="last", activation_ticks=110,
                               distance=TrailingDistance(kind="ticks", value=5))
    result = run(request(task(policy, place=template(style="market", price_ticks=None)),
        opportunities=(opportunity(1, 3, 5), opportunity(2, 7, 5, side=-1, price=90),
                       opportunity(3, 22, 5, side=-1, price=104)),
        observations=(observation(1, 4, 100), observation(2, 5, 105), observation(3, 6, 100),
                      observation(4, 20, 110), observation(5, 21, 105))))
    assert [(row["economic_at"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(22, 5)]
    assert_finances(result, quote=20_020, base=0)


class ReceivedBalances:
    def __init__(self):
        self.rows = []

    def on_order_event(self, context):
        self.rows.append((context.received_at, context.known_balance_count(0, 1)))


def delayed_fill_request():
    return request(task(market_slicing(child=5), place=template(style="market", price_ticks=None)),
                   opportunities=(opportunity(1, 10, 5),), feedback_latency=2,
                   decisions=(9, 11, 12, 13))


def test_public_callbacks_cannot_know_a_fill_at_ten_before_receipt_at_twelve():
    strategy = ReceivedBalances()
    result = run(delayed_fill_request(), strategy)
    assert (11, 0) in strategy.rows
    assert all(known == 0 for at, known in strategy.rows if at < 12)
    assert any(at >= 12 and known == 5 for at, known in strategy.rows)
    actual = fills(result)
    assert len(actual) == 1 and actual[0]["economic_at"] == 10 and actual[0]["received_at"] == 12
    assert_finances(result, quote=19_500, base=5)


def test_future_execution_price_mutation_cannot_change_earlier_client_knowledge():
    value = delayed_fill_request()
    changed = replace(value, order_bundle=replace(value.order_bundle,
        opportunities=(replace(value.order_bundle.opportunities[0], price_ticks=101),)))
    first, second = ReceivedBalances(), ReceivedBalances()
    baseline, mutation = run(value, first), run(changed, second)
    assert [row for row in first.rows if row[0] < 12] == [row for row in second.rows if row[0] < 12]
    assert_finances(baseline, quote=19_500, base=5)
    assert_finances(mutation, quote=19_495, base=5)


def test_callback_failure_discards_new_intent_without_erasing_committed_algorithm_fill():
    class Broken(ReceivedBalances):
        def on_order_event(self, context):
            super().on_order_event(context)
            if context.known_balance_count(0, 1) == 5:
                context.submit(template(command_id=9000, order_id=9000, task_id=9000))
                raise RuntimeError("q12110 deliberate callback fault")

    with pytest.raises(RuntimeError, match="deliberate callback fault") as raised:
        run(delayed_fill_request(), Broken())
    partial = raised.value.quantbt_financial_partial
    assert partial.status == "INCOMPLETE"
    output = partial.order_execution
    assert output.original_fill_count == 1
    assert 9000 not in output.command_ids.reshape(-1, 4)[:, 0].tolist()
    counts = {tuple(key): tuple(count) for key, count in zip(
        partial.balance_keys.reshape(-1, 2), partial.balance_counts.reshape(-1, 7), strict=True)}
    assert sum(counts[(0, 1)][:3]) == 5


@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_retention_changes_detail_not_actual_fills_balances_or_nav(retention):
    spec = task(market_slicing(), place=template(style="market", price_ticks=None))
    value = request(spec, books=(book(1, 1, asks=((100, 5),)),))
    baseline = run(value)
    result = run(replace(value, retention=retention))
    assert balances(result) == balances(baseline)
    assert_finances(result, quote=19_500, base=5)
    assert result.native.order_execution.original_fill_count == 3
    assert orders(result) == orders(baseline)
    output = result.native.order_execution
    assert output.reports_available is (retention == "audit")
    assert (output.report_ids is None) is (retention != "audit")
    for getter in ("order_ids", "order_quantities", "order_terms", "command_ids"):
        assert not getattr(output, getter).flags.writeable


def test_public_request_roundtrip_keeps_nested_inputs_frozen_and_finances_identical():
    value = request(task(AlgorithmBbo(reference=reference())), books=(book(1, 1),))
    original = value.order_bundle.algorithm_bundle
    restored = pickle.loads(pickle.dumps(copy.deepcopy(value)))
    assert restored == value and restored.order_bundle.algorithm_bundle == original
    with pytest.raises(FrozenInstanceError):
        restored.order_bundle.algorithm_bundle.tasks[0].template.demand_count = 6
    with pytest.raises(FrozenInstanceError):
        restored.order_bundle.liquidity_bundle.events[0].levels[0].lots = 99
    result = run(restored)
    assert_finances(result, quote=19_500, base=5)
    assert value.order_bundle.algorithm_bundle is original


def test_public_financial_route_rejects_mixed_bar_inputs_before_execution():
    value = request(task(AlgorithmBbo(reference=reference())), books=(book(1, 1),))
    with pytest.raises(ValueError, match="mixed"):
        endpoint().simulate(financial_request=value, data=[])


def test_public_profile_requires_matching_financial_retention():
    value = request(task(AlgorithmBbo(reference=reference())), books=(book(1, 1),))
    with pytest.raises(ValueError, match="retention"):
        endpoint("score").simulate(financial_request=value)


def test_embedded_algorithms_cannot_mix_depth_with_synthetic_opportunity_budgets():
    with pytest.raises(ValueError, match="mix"):
        request(task(AlgorithmBbo(reference=reference())), books=(book(1, 1),),
                opportunities=(opportunity(1, 3, 5),))


def test_embedded_algorithm_reserved_order_range_rejects_an_external_place():
    value = request(task(AlgorithmBbo(reference=reference())), books=(book(1, 1),))
    collision = template(command_id=9000, order_id=132, task_id=9000)
    with pytest.raises(ValueError, match="overlaps algorithm child range"):
        replace(value.order_bundle, scheduled_commands=(scheduled(collision, 3),))


@pytest.mark.parametrize("order_id", [100, 132], ids=["range-start", "range-end"])
def test_external_amend_is_rejected_but_cancel_is_admitted_for_reserved_children(order_id):
    value = request(task(AlgorithmBbo(reference=reference())), books=(book(1, 1),))
    amendment = OrderExecutionCommand(command_id=9000, action="amend", order_id=order_id,
        revision_id=2, demand_unit="lots", demand_count=5, price_ticks=101)
    with pytest.raises(ValueError, match="policy owns revisions"):
        replace(value.order_bundle, scheduled_commands=(scheduled(amendment, 3),))
    cancel = OrderExecutionCommand(command_id=9000, action="cancel", order_id=order_id)
    admitted = replace(value.order_bundle, scheduled_commands=(scheduled(cancel, 3),))
    assert admitted.scheduled_commands[0].command is cancel


@pytest.mark.parametrize("cash,second,expected", [
    (1999, 100, []), (2000, 100, [(3, 2, 100)]),
    (2200, 100, [(3, 2, 100), (20, 2, 100), (40, 1, 100)]),
    (2200, 750, [(3, 2, 100), (20, 2, 750)]),
])
def test_twap_spot_rechecks_child_reserve_before_later_opportunity(cash, second, expected):
    # The market child reserves its size at the instrument upper bound (1000).
    # At 2200 the second child can arrive. Its cost decides whether the last can.
    from dataclasses import replace

    spec = task(market_slicing(twap=True), place=template(style="market", price_ticks=None))
    replay = request(spec, opportunities=(
        opportunity(1, 3, 2), opportunity(2, 20, 2, price=second), opportunity(3, 40, 1)))
    result = run(replace(replay, opening_balances=(
        (0, 0, (cash, 0, 0, 0, 0, 0, 0)), replay.opening_balances[1])))
    assert [(row["economic_at"], row["fill_delta_lots"], row["fill_price_ticks"])
            for row in fills(result)] == expected
    assert_finances(result, quote=cash - sum(q*p for _, q, p in expected),
                     base=sum(q for _, q, _ in expected))
