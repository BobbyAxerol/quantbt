"""Independent integer oracles through the existing public native endpoint."""
from dataclasses import replace

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel,
    LiquidityExecutionProfile,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionProfile, OrderExecutionScheduledCommand, OrderExecutionFee,
)


def book_event(i, at, *, kind="snapshot", levels=(), epoch=1, previous=None, received=None, **kwargs):
    return LiquidityExecutionEvent(event_id=i, source_id=71, source_sequence=i,
        economic_at=at, available_at=at, received_at=at if received is None else received,
        symbol=0, epoch=epoch, sequence=i, previous_sequence=previous,
        kind=kind, levels=tuple(LiquidityExecutionLevel(side=s, price_ticks=p, lots=q) for s, p, q in levels), **kwargs)


def place(i, at, *, lots=5, side=1, price=None, tif="gtc", post_only=False, action="place", **kwargs):
    command = OrderExecutionCommand(command_id=i, order_id=i if action == "place" else kwargs.pop("order_id"),
        action=action, **({"task_id": i, "revision_id": 1, "account": 0, "symbol": 0,
            "side": side, "style": "market" if price is None else "limit", "price_ticks": price,
            "tif": tif, "demand_unit": "lots", "demand_count": lots,
            "post_only": post_only, "reduce_only": False} if action == "place" else {}), **kwargs)
    return OrderExecutionScheduledCommand(command=command, event_id=1000 + i, source_id=1000 + i,
        source_sequence=0, economic_at=at, available_at=at, received_at=at)


def request(events, commands, *, retention="audit", fidelity="synthetic", participation=None,
            maximum_levels=10, age=100, decisions=(), balances=20000, feedback_latency=0):
    px = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=1000)
    profile = LiquidityExecutionProfile(revision=1, model_id=1, fidelity=fidelity,
        maximum_age_ns=age, maximum_levels=maximum_levels, participation_ppm=participation)
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=32,
        maximum_reports_per_order=64, maximum_commands_per_callback=8,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0,
        feedback_latency_ns=feedback_latency),
        instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
            price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=1000,
            minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000),),
        scheduled_commands=tuple(commands), decision_times=tuple(decisions),
        liquidity_bundle=LiquidityExecutionBundle(profile=profile, events=tuple(events)))
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        operations=(), as_of=100, reporting_currency=0, fx=(px(1.0), px(100.0)), marks=(),
        opening_balances=((0, 0, (balances, 0, 0, 0, 0, 0, 0)),),
        retention=retention, admission="model_proposal", order_bundle=bundle)


def run(value, strategy=None):
    endpoint = QuantBTEndpoint.event_driven(input_mode="orders" if strategy is None else "strategy",
        profile={"score": "optimize", "compact": "research", "audit": "audit"}[value.retention],
        backend="rust", accounting_backend="native_currency_v1")
    return endpoint.simulate(financial_request=value, strategy=strategy)


def fills(result):
    order = result.native.order_execution
    return [(int(ids[1]), int(price), int(q)) for ids, code, price, q in zip(
        order.report_ids.reshape(-1, 6), order.report_codes.reshape(-1, 2),
        order.report_fill_price_ticks, order.report_fill_delta_lots, strict=True) if code[0] == 3]


@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_fok_multilevel_real_prices_retention_and_shared_account(retention):
    result = run(request([book_event(1, 1, levels=((1, 99, 5), (-1, 100, 3), (-1, 101, 2)))],
        [place(10, 2, tif="fok")], retention=retention))
    output = result.native.order_execution
    assert output.original_fill_count == 2
    assert result.nav == pytest.approx(19998.0)
    assert dict(zip(output.liquidity.counter_names, output.liquidity.counters, strict=True))["lots_consumed"] == 5
    assert (output.liquidity.level_values is None) is (retention != "audit")
    if retention == "audit":
        assert fills(result) == [(10, 100, 3), (10, 101, 2)]
        for getter, dtype, width, _ in output.liquidity.array_schema:
            values = getattr(output.liquidity, getter)
            assert str(values.dtype) == dtype and len(values) % width == 0
            assert not values.flags.writeable


@pytest.mark.parametrize("quantity", [6, 7, 100])
def test_fok_insufficient_depth_is_no_money_no_fill_no_depletion(quantity):
    result = run(request([book_event(1, 1, levels=((-1, 100, 3), (-1, 101, 2)))],
        [place(10, 2, tif="fok", lots=quantity)]))
    assert fills(result) == []
    assert result.nav == 20000
    assert result.native.order_execution.liquidity.counters[3] == 0
    assert result.native.order_execution.order_quantities.reshape(-1, 8)[0][6] == quantity
    assert not np.any(result.native.order_execution.reserve_counts)


def test_unchanged_new_snapshot_never_refills_shared_consumption():
    rows = ((-1, 100, 3), (-1, 101, 2))
    result = run(request([book_event(1, 1, levels=rows), book_event(2, 5, levels=rows, previous=1)],
        [place(10, 2, lots=4, tif="ioc"), place(11, 6, lots=4, tif="ioc")]))
    assert fills(result) == [(10, 100, 3), (10, 101, 1), (11, 101, 1)]
    assert result.native.order_execution.liquidity.counters[3] == 5


def test_absolute_add_replenishes_only_increment_delta_and_limits():
    result = run(request([book_event(1, 1, levels=((-1, 100, 3),)),
        book_event(2, 5, kind="absolute", levels=((-1, 100, 5),), previous=1)],
        [place(10, 2, lots=3, price=100, tif="ioc"), place(11, 6, lots=5, price=100, tif="ioc")]))
    assert fills(result) == [(10, 100, 3), (11, 100, 2)]


@pytest.mark.parametrize("maximum_levels,fidelity", [(1, "observed_l1"), (1, "synthetic"), (2, "observed_l2")])
def test_depth_cap_never_reveals_deeper_levels_after_top_consumption(maximum_levels, fidelity):
    rows = ((-1, 100, 2),) if fidelity == "observed_l1" else ((-1, 100, 2), (-1, 101, 2), (-1, 102, 2))
    result = run(request([book_event(1, 1, levels=rows)],
        [place(10, 2, lots=2, tif="ioc"), place(11, 3, lots=4, tif="ioc")],
        maximum_levels=maximum_levels, fidelity=fidelity))
    assert sum(q for _, _, q in fills(result)) == maximum_levels * 2


def test_limit_buy_never_walks_above_limit():
    result = run(request([book_event(1, 1, levels=((-1, 100, 2), (-1, 101, 3)))],
        [place(10, 2, lots=5, price=100, tif="ioc")]))
    assert fills(result) == [(10, 100, 2)]


def test_gap_blocks_fills_until_explicit_reset_new_epoch():
    result = run(request([book_event(1, 1, levels=((-1, 100, 3),)),
        book_event(3, 3, kind="absolute", levels=((-1, 100, 6),), previous=2),
        book_event(4, 6, levels=((-1, 100, 2),), epoch=2, reset=True)],
        [place(10, 4, lots=2, tif="ioc"), place(11, 7, lots=2, tif="ioc")]))
    assert fills(result) == [(11, 100, 2)]
    assert result.native.order_execution.liquidity.counters[4:] == [1, 1]


def test_passive_shared_trade_external_ahead_then_own_fifo_no_double_count():
    events = [book_event(1, 1, levels=((1, 100, 5), (-1, 101, 20))),
        book_event(2, 10, kind="trade", trade_id=99, aggressor_side=-1, price_ticks=100, lots=9, previous=1)]
    result = run(request(events, [place(10, 2, price=100, lots=2, post_only=True),
        place(11, 3, price=100, lots=3, post_only=True)]))
    assert fills(result) == [(10, 100, 2), (11, 100, 2)]
    assert result.native.order_execution.liquidity.queue_counters[:4] == [1, 3, 4, 5]
    assert result.native.order_execution.liquidity.counters[3] == 0  # Print, not a second displayed debit.


@pytest.mark.parametrize("volume,expected", [(0, 0), (9, 0), (10, 1), (100, 10)])
def test_bar_capacity_is_shared_between_both_sides_and_hidden_before_close(volume, expected):
    result = run(request([book_event(1, 10, kind="bar", price_ticks=100, lots=volume, bar_open_at=1)],
        [place(10, 5, lots=20), place(11, 11, lots=20, tif="ioc")],
        fidelity="bar_conditional", participation=100000))
    assert sum(q for _, _, q in fills(result)) == expected


def test_stale_book_does_not_fill_and_independent_runs_reset_depletion():
    value = request([book_event(1, 1, levels=((-1, 100, 5),))], [place(10, 5, tif="ioc")], age=1)
    assert fills(run(value)) == []
    fresh = replace(value, order_bundle=replace(value.order_bundle,
        scheduled_commands=(place(10, 2, tif="ioc"),)))
    assert fills(run(fresh)) == fills(run(fresh)) == [(10, 100, 5)]


def test_received_source_only_view_future_mutation_and_delayed_book_receipt():
    class Observe:
        def __init__(self): self.rows = []
        def on_order_event(self, context):
            raw = context.observations
            self.rows.append((context.received_at, raw.known_liquidity_keys.tolist(),
                raw.known_liquidity_values.tolist(), raw.known_liquidity_valid.tolist()))
            assert not raw.known_liquidity_values.flags.writeable
            assert not hasattr(raw, "known_liquidity_consumed_lots")
    first = book_event(1, 1, levels=((-1, 100, 5),), received=20)
    future = book_event(2, 40, levels=((-1, 100, 10),), previous=1)
    value = request([first, future], [place(10, 2, tif="ioc")], decisions=(0, 10, 21, 50))
    a, b = Observe(), Observe()
    run(value, a)
    changed = replace(value, order_bundle=replace(value.order_bundle,
        liquidity_bundle=replace(value.order_bundle.liquidity_bundle,
            events=(first, replace(future, levels=(LiquidityExecutionLevel(side=-1, price_ticks=100, lots=100),))))))
    run(changed, b)
    assert [row for row in a.rows if row[0] < 40] == [row for row in b.rows if row[0] < 40]
    assert all(not row[1] for row in a.rows if row[0] < 20)
    observed = next(row for row in a.rows if row[0] == 21)
    assert observed[2] == [100, 5, 1]  # Original source size, NOT remaining 0.


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_actual_per_level_fees_are_separate_and_never_spread_double_charge(mode):
    value = request([book_event(1, 1, levels=((-1, 100, 3), (-1, 101, 2)))], [place(10, 2, tif="fok")])
    instrument = replace(value.order_bundle.instruments[0],
        taker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1),))
    value = replace(value, order_bundle=replace(value.order_bundle, instruments=(instrument,),
        profile=replace(value.order_bundle.profile, report_mode=mode)))
    result = run(value)
    assert fills(result) == [(10, 100, 3), (10, 101, 2)]
    assert result.nav == 19996  # Depth cost 2, two actual fee counts, no extra slippage.
    fees = result.native.order_execution.report_fee_counts
    assert fees.tolist() == [1, 1]


def test_failed_currency_admission_keeps_book_and_actual_balances():
    value = request([book_event(1, 1, levels=((-1, 100, 3), (-1, 101, 2)))],
        [place(10, 2, tif="fok")], balances=100)
    result = run(value)
    assert fills(result) == [] and result.nav == 100
    assert result.native.order_execution.liquidity.counters[3] == 0
    assert result.native.order_execution.reserve_counts.tolist() == []


def test_effective_cancel_before_print_prevents_fill_but_pending_cancel_does_not():
    events = [book_event(1, 1, levels=((1, 100, 5), (-1, 101, 10))),
        book_event(2, 10, kind="trade", trade_id=99, aggressor_side=-1, price_ticks=100, lots=10, previous=1)]
    commands = [place(10, 2, price=100, lots=2, post_only=True), place(20, 5, action="cancel", order_id=10)]
    value = request(events, commands)
    assert fills(run(value)) == []
    delayed = replace(value, order_bundle=replace(value.order_bundle,
        profile=replace(value.order_bundle.profile, cancel_latency_ns=20)))
    assert fills(run(delayed)) == [(10, 100, 2)]


def test_public_legacy_wheel_missing_liquidity_capability_fails_closed(monkeypatch):
    import quantbt.core.financial_replay as replay
    import _quantbt_native as native
    value = request([book_event(1, 1, levels=((-1, 100, 3),))], [])
    monkeypatch.delattr(native, "LIQUIDITY_EXECUTION_SCHEMA_VERSION")
    with pytest.raises(RuntimeError, match="liquidity-execution schema"):
        replay.native_financial_module(value)


@pytest.mark.parametrize("unit,budget,expected", [("quote_notional", 250, 2), ("quote_fee_inclusive", 250, 2)])
def test_quote_fok_respects_native_budget_and_explicit_unspendable_dust(unit, budget, expected):
    scheduled = place(10, 2, tif="fok", price=100)
    scheduled = replace(scheduled, command=replace(scheduled.command, demand_unit=unit, demand_count=budget))
    result = run(request([book_event(1, 1, levels=((-1, 100, 10),))], [scheduled]))
    assert fills(result) == [(10, 100, expected)]
    quantities = result.native.order_execution.order_quantities.reshape(-1, 8)[0]
    assert (quantities[2], quantities[4], quantities[6]) == (200, 0, 50)


def test_fok_cannot_use_inaccessible_tail_even_if_full_display_exists():
    value = request([book_event(1, 1, levels=((-1, 100, 2), (-1, 101, 3)))],
        [place(10, 2, lots=5, tif="fok")], maximum_levels=1)
    result = run(value)
    assert fills(result) == []
    assert result.native.order_execution.liquidity.counters[3] == 0


def test_client_bar_observation_cannot_read_final_volume_before_close():
    class Observe:
        def __init__(self): self.rows = []
        def on_order_event(self, context):
            self.rows.append((context.received_at, context.observations.known_liquidity_values.tolist()))
    strategy = Observe()
    value = request([book_event(1, 10, kind="bar", price_ticks=100, lots=100, bar_open_at=1)],
        [], fidelity="bar_conditional", participation=100000, decisions=(5, 11))
    run(value, strategy)
    assert strategy.rows[0] == (5, [])
    assert strategy.rows[-1] == (11, [100, 10, 10, 100, 10, 10])


def test_two_symbol_received_view_never_joins_near_future_second_leg_quote():
    class Observe:
        def __init__(self): self.rows = []
        def on_order_event(self, context):
            self.rows.append((context.received_at, context.observations.known_liquidity_keys.tolist()))
    first = book_event(1, 1, levels=((-1, 100, 5),))
    second = replace(book_event(2, 40, levels=((1, 99, 5),)), symbol=1, source_id=72)
    value = request([first], [], decisions=(39, 41))
    value = replace(value, order_bundle=replace(value.order_bundle,
        instruments=value.order_bundle.instruments + (replace(value.order_bundle.instruments[0], symbol=1),),
        liquidity_bundle=replace(value.order_bundle.liquidity_bundle, events=(first, second))))
    strategy = Observe()
    run(value, strategy)
    early = next(row for row in strategy.rows if row[0] == 39)
    late = next(row for row in strategy.rows if row[0] == 41)
    assert np.array(early[1]).reshape(-1, 3)[:, 0].tolist() == [0]
    assert np.array(late[1]).reshape(-1, 3)[:, 0].tolist() == [0, 1]


def test_resting_limit_needs_passive_print_not_later_taker_walk():
    value = request([book_event(1, 1, levels=((1, 100, 5), (-1, 101, 5))),
        book_event(2, 5, levels=((1, 98, 5), (-1, 99, 5)), previous=1)],
        [place(10, 2, price=100, lots=2)])
    assert fills(run(value)) == []


def test_amended_limit_unknown_new_queue_price_cannot_fill_old_price_print():
    amendment = OrderExecutionCommand(command_id=20, order_id=10, action="amend", revision_id=2,
        demand_unit="lots", demand_count=2, price_ticks=99)
    scheduled = OrderExecutionScheduledCommand(command=amendment, event_id=1020, source_id=1020,
        source_sequence=0, economic_at=5, available_at=5, received_at=5)
    value = request([book_event(1, 1, levels=((1, 100, 5), (-1, 101, 5))),
        book_event(2, 6, kind="trade", trade_id=100, aggressor_side=-1, price_ticks=100, lots=10, previous=1)],
        [place(10, 2, price=100, lots=2), scheduled])
    assert fills(run(value)) == []


def test_cancel_effective_boundary_wins_before_same_timestamp_passive_execution():
    value = request([book_event(1, 1, levels=((1, 100, 5), (-1, 101, 5))),
        book_event(2, 10, kind="trade", trade_id=100, aggressor_side=-1, price_ticks=100, lots=10, previous=1)],
        [place(10, 2, price=100, lots=2), place(20, 5, action="cancel", order_id=10)])
    value = replace(value, order_bundle=replace(value.order_bundle,
        profile=replace(value.order_bundle.profile, cancel_latency_ns=5)))
    assert fills(run(value)) == []


def test_bar_close_capacity_cannot_be_spent_by_new_order_after_close():
    value = request([book_event(1, 10, kind="bar", price_ticks=100, lots=100, bar_open_at=1)],
        [place(10, 11, lots=5, tif="ioc")], fidelity="bar_conditional", participation=100000)
    assert fills(run(value)) == []


@pytest.mark.parametrize("input_mode", ("orders", "strategy"))
@pytest.mark.parametrize("transport", ("component", "envelope"))
def test_delayed_native_bar_availability_refuses_before_import(input_mode, transport, monkeypatch):
    import builtins

    from quantbt.contracts._shared import ContractError
    from quantbt.core.financial_transport import FinancialExecutionRequestV1

    first = replace(book_event(1, 10, kind="bar", price_ticks=100, lots=100,
                               bar_open_at=1, received=17), available_at=16)
    second = book_event(2, 20, kind="bar", price_ticks=100, lots=50,
                        bar_open_at=10, received=24, previous=1)
    raw = request((first, second), (place(10, 12, price=100, lots=2),),
                  fidelity="bar_conditional", participation=100000)
    value = FinancialExecutionRequestV1(financial=raw) if transport == "envelope" else raw
    assert (first.economic_at, first.available_at, first.received_at) == (10, 16, 17)

    original_import = builtins.__import__

    def watch_import(name, *args, **kwargs):
        if name == "_quantbt_native":
            pytest.fail("unsupported native bar clock reached the extension import")
        return original_import(name, *args, **kwargs)

    class NeverCalled:
        def on_order_event(self, context):
            pytest.fail("an unsupported bar clock reached the strategy")

    monkeypatch.setattr(builtins, "__import__", watch_import)
    endpoint = QuantBTEndpoint.event_driven(input_mode=input_mode, profile="audit",
                                            backend="rust", accounting_backend="native_currency_v1")
    strategy = NeverCalled() if input_mode == "strategy" else None
    with pytest.raises(ContractError, match="UNSUPPORTED_BAR_CLOSE_AVAILABILITY"):
        endpoint.simulate(financial_request=value, strategy=strategy)
    assert endpoint.result is None


def test_contiguous_close_bars_accept_delayed_receipt_without_reusing_closed_capacity():
    class Observe:
        def __init__(self):
            self.liquidity = {}

        def on_order_event(self, context):
            self.liquidity[context.received_at] = context.observations.known_liquidity_values.tolist()

    first = book_event(1, 10, kind="bar", price_ticks=100, lots=100, bar_open_at=1, received=13)
    second = book_event(2, 20, kind="bar", price_ticks=101, lots=50, bar_open_at=10, received=23, previous=1)
    raw = request((first, second), (place(10, 5, price=101, lots=2), place(11, 12, price=101, lots=3)),
                  fidelity="bar_conditional", participation=100000, feedback_latency=7,
                  decisions=(9, 12, 14, 19, 22, 24, 30))
    strategy = Observe()
    result = run(raw, strategy)
    assert strategy.liquidity[12] == []
    assert strategy.liquidity[14] == strategy.liquidity[22] == [100, 10, 10, 100, 10, 10]
    assert strategy.liquidity[24] == [101, 5, 20, 101, 5, 20]
    assert fills(result) == [(10, 100, 2), (11, 101, 3)]
    native = result.native.order_execution
    observed = [(int(ids[1]), int(times[0]), int(times[2])) for ids, times, codes in zip(
        native.report_ids.reshape(-1, 6), native.report_times.reshape(-1, 3),
        native.report_codes.reshape(-1, 2), strict=True) if codes[0] == 3]
    assert observed == [(10, 10, 17), (11, 20, 27)]


def test_queue_reset_keeps_unknown_price_unfilled_without_poisoning_valid_new_epoch():
    value = request([book_event(1, 1, levels=((1, 99, 5), (-1, 101, 5))),
        book_event(2, 3, kind="gap", previous=1),
        book_event(3, 6, epoch=2, levels=((1, 100, 5), (-1, 101, 5)), reset=True),
        book_event(4, 7, epoch=2, kind="trade", trade_id=100, aggressor_side=-1, price_ticks=100, lots=10, previous=3)],
        [place(10, 2, price=99, lots=2)])
    assert fills(run(value)) == []


def test_two_same_timestamp_prints_keep_individual_budget_in_execution_phase():
    value = request([book_event(1, 1, levels=((1, 100, 5), (-1, 101, 5))),
        book_event(2, 10, kind="trade", trade_id=100, aggressor_side=-1, price_ticks=100, lots=7, previous=1),
        book_event(3, 10, kind="trade", trade_id=101, aggressor_side=-1, price_ticks=100, lots=2, previous=2)],
        [place(10, 2, price=100, lots=2), place(11, 3, price=100, lots=3)])
    assert fills(run(value)) == [(10, 100, 2), (11, 100, 2)]


def test_new_same_timestamp_order_cannot_get_old_print_or_external_ahead_credit():
    class PlaceAtTen:
        sent = False
        def on_order_event(self, context):
            if not self.sent and context.received_at >= 10:
                context.submit(place(10, 10, price=100, lots=2).command)
                self.sent = True
    value = request([book_event(1, 1, levels=((1, 100, 5), (-1, 101, 5))),
        book_event(2, 10, kind="trade", trade_id=100, aggressor_side=-1, price_ticks=100, lots=7, previous=1),
        book_event(3, 11, kind="trade", trade_id=101, aggressor_side=-1, price_ticks=100, lots=5, previous=2),
        book_event(4, 12, kind="trade", trade_id=102, aggressor_side=-1, price_ticks=100, lots=2, previous=3)],
        [], decisions=(10,))
    result = run(value, PlaceAtTen())
    assert fills(result) == [(10, 100, 2)]
    output = result.native.order_execution
    actual_times = [int(t[0]) for code, t in zip(output.report_codes.reshape(-1, 2),
        output.report_times.reshape(-1, 3), strict=True) if code[0] == 3]
    assert actual_times == [12]


def test_callback_failure_keeps_committed_facts_and_new_run_has_no_depletion_leak():
    class Broken:
        def on_order_event(self, context):
            if context.known_balance_count(0, 1) > 0:
                context.submit(place(20, context.received_at, lots=1).command)
                raise RuntimeError("registered callback fault")
    value = request([book_event(1, 1, levels=((-1, 100, 5),))],
        [place(10, 2, lots=5, tif="ioc")], decisions=(0, 3))
    with pytest.raises(RuntimeError, match="registered callback fault") as error:
        run(value, Broken())
    partial = error.value.quantbt_financial_partial
    assert partial.status == "INCOMPLETE"
    assert partial.order_execution.original_fill_count == 1
    assert partial.order_execution.command_count == 1  # Failed staged command not submitted.
    assert partial.order_execution.liquidity.counters[3] == 5
    assert fills(run(value)) == [(10, 100, 5)]


@pytest.mark.parametrize("tif", ["fok", "ioc", "gtc"])
@pytest.mark.parametrize("minimum", [300, 301])
def test_sell_minimum_uses_limit_before_price_improvement(tif, minimum):
    book = book_event(1, 1, levels=((1, 110, 1), (1, 100, 2), (-1, 120, 2)))
    raw = request([book], [place(10, 5, side=-1, price=100, lots=3, tif=tif)])
    instrument = replace(raw.order_bundle.instruments[0], minimum_quote_notional_count=minimum,
                         upper_price_ticks=200)
    out = run(replace(raw, order_bundle=replace(raw.order_bundle, instruments=(instrument,)),
                      opening_balances=raw.opening_balances + ((0, 1, (3, 0, 0, 0, 0, 0, 0)),)))
    assert fills(out) == ([(10, 110, 1), (10, 100, 2)] if minimum == 300 else [])
    assert out.nav == (20310 if minimum == 300 else 20300)
