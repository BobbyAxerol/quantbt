"""C1.4 modeled intraminute GTC arrival on the public cash-spot route."""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.liquidity_execution import MODELED_BAR_PATH_SUFFIX_CAPABILITY
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports
from tests.contracts.test_oma_minute_resolution import bundle
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, resume_actor
from tests.q12116.test_oma_bar1m_modeled_path import cash_spot_request, range_inputs
from tests.q12116.test_oma_bar1m_multi_close import C4, END, fill_facts
from tests.q12116.test_oma_bar1m_public_close import ASSETS, Actor, C2, C3, endpoint


SECOND = 1_000_000_000
EARLY = C2 + 10*SECOND
LATE = C2 + 25*SECOND
PRE_RECEIPT = C3+19
RECEIPT = C3+20
ZERO = (0, 0, 0, 0, 0, 0, 0)


def suffix_market(path="OHLC", *, open_price="100", high="110", volume="1"):
    market = range_inputs(path)
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    bars[0]["payload"].update(open=open_price, high=high, volume=volume)
    # A later flat minute cannot give the first-minute orders another chance.
    bars[1]["payload"].update(high="100", low="100", volume="0")
    return replace(market, modeled_arrival_policy="equal_thirds_v1",
                   execution_minutes=bundle("modeled-suffix", (bars,), assets=ASSETS))


def suffix_request(*arrival_times, quote=20_000):
    request = cash_spot_request()
    component = request.financial
    return replace(request, financial=replace(
        component, opening_balances=((0, 0, (quote, *ZERO[1:])), (0, 1, (1, *ZERO[1:]))),
        order_bundle=replace(component.order_bundle,
            decision_times=tuple(sorted({*(at-1 for at in arrival_times), PRE_RECEIPT, C4+19})))))


class TimedActor(Actor):
    def __init__(self, *timed_commands):
        super().__init__()
        self.schedule = {arrival-1: command for arrival, command in timed_commands}

    def on_order_event(self, context):
        assert context.observations.known_liquidity_values.size == 0
        at = context.received_at
        first_at_clock = not self.trace or self.trace[-1][0] != at
        signal = context.parent_bar_close("ETH")
        self.trace.append((at, None if signal is None else signal.selected.value, context.known_balance_count(0, 0)))
        if first_at_clock and at in self.schedule:
            context.submit(self.schedule[at])
            self.submitted = True


def sell_actor(arrival, price=108):
    return TimedActor((arrival, place(30, 0, side=-1, price=price, lots=1).command))


def sell_fill(price=108):
    return [(30, C3, C3, RECEIPT, price, 1)]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,arrival,cursor", (
    ("OHLC", EARLY, (0, 8)),
    ("OHLC", LATE, None),
    ("OLHC", LATE, (1, 18)),
))
def test_intraminute_arrival_uses_only_the_remaining_path(feedback, path, arrival, cursor):
    actor = sell_actor(arrival)
    result = endpoint().simulate(financial_request=suffix_request(arrival), market_inputs=suffix_market(path),
                                 strategy=actor, feedback_policy=feedback)
    assert [(row["order_id"], row["requested_at"]) for row in commands(result)] == [(30, arrival-1)]
    accepted, = [row for row in reports(result) if row["report_kind"] == 1]
    assert (accepted["economic_at"], accepted["available_at"], accepted["received_at"]) == (C3, C3, RECEIPT)
    assert next(quote for at, _, quote in actor.trace if at == PRE_RECEIPT) == 20_000
    projection = result.metadata["bar1m_close_v1"]
    assert (projection["modeled_arrival_policy"], projection["clock_model"], projection["intraminute_path"]) == (
        "equal_thirds_v1", "MODELED_EQUAL_THIRDS_AT_CLOSE", path)
    touches = result.native.modeled_bar_path_fills_v1()["rows"]
    if cursor is None:
        assert fill_facts(result) == [] and touches == []
        assert balances(result)[(0, 1)] == (0, 1, *ZERO[2:])
        return
    assert fill_facts(result) == sell_fill()
    touch, = touches
    assert (touch["segment"], touch["distance_ticks"]) == cursor
    assert (touch["modeled_arrival_at"], touch["source_event_id"], touch["source_sequence"],
            touch["bar_open_at"], touch["bar_close_at"], touch["price_ticks"]) == (arrival, 1, 1, C2, C3, 108)
    assert balances(result)[(0, 0)] == (20_108, *ZERO[1:])
    assert result.nav == 20_108


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_order_arriving_at_open_cannot_consume_the_open_tick(feedback):
    market = suffix_market(open_price="110")
    for arrival in (C2-1, C2):
        result = endpoint().simulate(financial_request=suffix_request(arrival), market_inputs=market,
                                     strategy=sell_actor(arrival, price=110), feedback_policy=feedback)
        if arrival == C2-1:
            assert fill_facts(result) == sell_fill(110)
            touch, = result.native.modeled_bar_path_fills_v1()["rows"]
            assert (touch["segment"], touch["distance_ticks"]) == (0, 0)
        else:
            assert fill_facts(result) == []
            assert balances(result)[(0, 1)] == (0, 1, *ZERO[2:])


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_an_earlier_modeled_sell_can_fund_later_cash_admission(feedback):
    opening_sell = (C2-1, place(31, 0, side=-1, price=105, lots=1).command)
    later_buy = (LATE, place(32, 0, price=95, lots=1).command)
    request = suffix_request(opening_sell[0], later_buy[0], quote=0)
    funded_actor, unfunded_actor = (TimedActor(opening_sell, later_buy) for _ in range(2))
    funded = endpoint().simulate(financial_request=request, market_inputs=suffix_market(volume="2"),
                                 strategy=funded_actor, feedback_policy=feedback)
    unfunded = endpoint().simulate(financial_request=request, market_inputs=suffix_market(high="104", volume="2"),
                                   strategy=unfunded_actor, feedback_policy=feedback)
    assert [row for row in funded_actor.trace if row[0] < RECEIPT] == [
        row for row in unfunded_actor.trace if row[0] < RECEIPT]
    assert next(quote for at, _, quote in funded_actor.trace if at == PRE_RECEIPT) == 0
    assert fill_facts(funded) == [(31, C3, C3, RECEIPT, 105, 1), (32, C3, C3, RECEIPT, 95, 1)]
    assert fill_facts(unfunded) == []
    accepted, = [row for row in reports(funded) if row["order_id"] == 32 and row["report_kind"] == 1]
    rejected, = [row for row in reports(unfunded) if row["order_id"] == 32 and row["report_kind"] == 2]
    assert [(row["economic_at"], row["available_at"], row["received_at"])
            for row in (accepted, rejected)] == [(C3, C3, RECEIPT), (C3, C3, RECEIPT)]
    assert rejected["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
    assert balances(funded) == {(0, 0): (10, *ZERO[1:]), (0, 1): (1, *ZERO[1:])}
    assert balances(unfunded).get((0, 0), ZERO) == ZERO
    assert balances(unfunded)[(0, 1)] == (0, 1, *ZERO[2:])
    assert (funded.nav, unfunded.nav) == (110, 100)
    sell, buy = funded.native.modeled_bar_path_fills_v1()["rows"]
    assert "modeled_arrival_at" not in sell
    assert buy["modeled_arrival_at"] == LATE


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_checkpoint_restores_pending_arrival_and_then_held_receipt(feedback):
    request, market = suffix_request(EARLY), suffix_market()
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert MODELED_BAR_PATH_SUFFIX_CAPABILITY in prepared.request.handshake.required_capabilities
    liquidity = prepared.request.financial.order_bundle.liquidity_bundle
    assert [event.available_at for event in liquidity.events] == [C3, C4]
    whole_actor = sell_actor(EARLY)
    whole = endpoint().simulate(financial_request=request, market_inputs=market, strategy=whole_actor,
                                feedback_policy=feedback)
    actor = sell_actor(EARLY)
    checkpoints = []
    with Bar1MCloseStreamV1(prepared, horizon=EARLY) as warm:
        for generation, cutoff in enumerate((EARLY, PRE_RECEIPT)):
            if generation:
                warm.append(cutoff, expected_generation=generation-1)
            warm.drain(actor)
            prefix = warm.result()
            assert actor.submitted
            assert [(row["order_id"], row["requested_at"]) for row in commands(prefix)] == [(30, EARLY-1)]
            assert fill_facts(prefix) == sell_fill()[:generation]
            if generation:
                assert actor.trace[-1] == (PRE_RECEIPT, None, 20_000)
                assert balances(prefix)[(0, 0)] == (20_108, *ZERO[1:])
            else:
                assert reports(prefix) == []
                assert balances(prefix)[(0, 1)] == (1, *ZERO[1:])
            caller = actor_bytes(actor)
            checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
            assert (checkpoint.progress.generation, checkpoint.progress.horizon) == (generation, cutoff)
            checkpoints.append((checkpoint, caller, warm.state()))
        warm.append(END, expected_generation=1)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(whole)
    assert actor.trace == whole_actor.trace
    assert fill_facts(whole) == sell_fill()

    for generation, (checkpoint, caller, state) in enumerate(checkpoints):
        packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
        cold, restored = Bar1MCloseStreamV1.restore(prepared, packet,
            expected_sha256=checkpoint.fingerprint, caller_schema=CALLER)
        with cold:
            assert restored == caller and cold.state() == state
            assert cold.continuation_work()["inherited_nonzero_fills"] == generation
            assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 0
            saved = resume_actor(restored)
            actor = sell_actor(EARLY)
            actor.trace, actor.submitted = saved.trace, saved.submitted
            cold.append(END, expected_generation=generation)
            cold.drain(actor)
            result = cold.result(finalize=True)
            assert facts(result) == facts(whole)
            assert result.native.modeled_bar_path_fills_v1() == whole.native.modeled_bar_path_fills_v1()
            assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 1 - generation
            assert actor.trace == whole_actor.trace


def _with_clock_budget(request, **limits):
    component = request.financial
    return replace(request, financial=replace(component, order_bundle=replace(component.order_bundle, **limits)))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_zero_capacity_still_admits_without_scheduling_a_touch(feedback):
    # At C3 the source, match dispatcher and admission consume three slots.
    # With zero executable volume, no candidate touch can consume a fourth.
    request = _with_clock_budget(suffix_request(EARLY), max_events_per_timestamp=3)
    traces = []
    for high in ("110", "104"):
        actor = sell_actor(EARLY)
        result = endpoint().simulate(financial_request=request, market_inputs=suffix_market(high=high, volume="0"),
                                     strategy=actor, feedback_policy=feedback)
        accepted, = reports(result)
        assert (accepted["order_id"], accepted["report_kind"], accepted["economic_at"],
                accepted["available_at"], accepted["received_at"]) == (30, 1, C3, C3, RECEIPT)
        assert fill_facts(result) == []
        assert result.native.modeled_bar_path_fills_v1()["rows"] == []
        assert balances(result) == {(0, 0): (20_000, *ZERO[1:]), (0, 1): (0, 1, *ZERO[2:])}
        assert result.nav == 20_100
        traces.append(actor.trace)
    assert traces[0] == traces[1]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_arrival_at_close_belongs_to_the_exclusive_next_open(feedback):
    request, market = suffix_request(C3), suffix_market()
    for next_open in ("110", "100"):
        bars = [source.to_dict() for source in market.execution_minutes.rows]
        bars[1]["payload"].update(open=next_open, high="110", low="90", volume="1")
        modeled = replace(market, execution_minutes=bundle("modeled-suffix", (bars,), assets=ASSETS))
        actor = sell_actor(C3, price=110)
        result = endpoint().simulate(financial_request=request, market_inputs=modeled,
                                     strategy=actor, feedback_policy=feedback)
        command, = commands(result)
        assert (command["order_id"], command["requested_at"]) == (30, C3-1)
        accepted, = [row for row in reports(result) if row["report_kind"] == 1]
        assert (accepted["economic_at"], accepted["available_at"], accepted["received_at"]) == (C4, C4, C4+20)
        assert all(quote == 20_000 for at, _, quote in actor.trace if at < C4+20)
        touches = result.native.modeled_bar_path_fills_v1()["rows"]
        if next_open == "110":
            # C3 already completed and C4's Open is its only 110 touch.
            assert fill_facts(result) == [] and touches == []
            assert balances(result)[(0, 1)] == (0, 1, *ZERO[2:])
        else:
            assert fill_facts(result) == [(30, C4, C4, C4+20, 110, 1)]
            touch, = touches
            assert (touch["modeled_arrival_at"], touch["source_event_id"], touch["source_sequence"],
                    touch["bar_open_at"], touch["bar_close_at"], touch["segment"], touch["distance_ticks"]) == (
                        C3, 2, 2, C3, C4, 0, 10)
            assert balances(result)[(0, 0)] == (20_110, *ZERO[1:])
            assert result.nav == 20_110


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("maximum_events, accepts", ((15, False), (20, True)))
def test_private_clock_budget_does_not_surface_in_the_prepublication_submit(feedback, maximum_events, accepts):
    # Retain the full two-minute request so the future C4 input and timer stay
    # in the graph. At C3+19 the hit arm holds 15 nodes and the miss arm 13.
    request = _with_clock_budget(suffix_request(EARLY, PRE_RECEIPT+1), maximum_events=maximum_events)
    early_sell = place(30, 0, side=-1, price=108, lots=1).command
    timer_buy = place(31, 0, price=95, lots=1).command
    traces = []
    for high in ("110", "104"):
        prepared = prepare_bar1m_close(request, suffix_market(high=high), feedback_policy=feedback)
        with NativeFinancialStreamSessionV2(prepared.request, feedback_policy=feedback) as owner:
            trace = []
            while (view := owner.advance_orders()) is not None:
                at = view.received_at
                trace.append((at, view.known_balance_count(0, 0, 0), view.received_report_count))
                if at == PRE_RECEIPT:
                    assert view.known_balance_count(0, 0, 0) == 20_000
                    # Valid Place shape, sufficient previously known cash, and
                    # the same receive frontier independent of the hidden bar.
                    if accepts:
                        owner.submit_orders((timer_buy,))
                    else:
                        with pytest.raises(ValueError, match="MODELED_BAR_PATH_SUFFIX_PUBLIC_SUBMISSION_CAPACITY") as exc:
                            owner.submit_orders((timer_buy,))
                        assert getattr(exc.value, "quantbt_financial_partial", None) is None
                        with pytest.raises(RuntimeError, match="failed callback partial requires"):
                            owner.result()
                    break
                owner.submit_orders((early_sell,) if at == EARLY-1 else ())
            else:
                pytest.fail("C3+19 timer was suppressed before the common publication")
            traces.append(trace)
    assert traces[0] == traces[1]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("max_microstep, accepts", ((2, False), (4, True)))
def test_zero_latency_close_submit_uses_public_microstep_budget(feedback, max_microstep, accepts):
    # With no queued intraminute arrival, H110 schedules a private touch and
    # H104 does not. A zero-latency command at C3 needs the same public bound
    # even if sealed delivery has already drained the private touch.
    entry_time = C2-2
    request = suffix_request()
    profile = replace(request.financial.order_bundle.profile, submit_latency_ns=0)
    request = _with_clock_budget(request, profile=profile, max_microstep=max_microstep,
                                 decision_times=(entry_time, C3, PRE_RECEIPT, C4+19))
    preopen_sell = place(30, 0, side=-1, price=108, lots=1).command
    close_buy = place(31, 0, price=95, lots=1).command
    traces = []
    for high in ("110", "104"):
        prepared = prepare_bar1m_close(request, suffix_market(high=high), feedback_policy=feedback)
        with NativeFinancialStreamSessionV2(prepared.request, feedback_policy=feedback) as owner:
            trace = []
            while (view := owner.advance_orders()) is not None:
                at = view.received_at
                quote = view.known_balance_count(0, 0, 0)
                reserved_base = view.known_balance_count(0, 1, 1)
                trace.append((at, quote, reserved_base, view.received_report_count))
                if at == C3:
                    assert (quote, reserved_base) == (20_000, 1)
                    if accepts:
                        owner.submit_orders((close_buy,))
                    else:
                        with pytest.raises(ValueError, match="MODELED_BAR_PATH_SUFFIX_PUBLIC_SUBMISSION_CAPACITY") as exc:
                            owner.submit_orders((close_buy,))
                        assert getattr(exc.value, "quantbt_financial_partial", None) is None
                        with pytest.raises(RuntimeError, match="failed callback partial requires"):
                            owner.result()
                    break
                owner.submit_orders((preopen_sell,) if at == entry_time else ())
            else:
                pytest.fail("C3 timer was suppressed before publication")
            traces.append(trace)
    assert traces[0] == traces[1]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_prepublication_strategy_failure_has_no_exchange_truth_partial(feedback):
    class AbortAtTimer(TimedActor):
        def on_order_event(self, context):
            super().on_order_event(context)
            if context.received_at == PRE_RECEIPT:
                raise RuntimeError("strategy timer abort")

    traces = []
    for high in ("110", "104"):
        actor = AbortAtTimer((EARLY, place(30, 0, side=-1, price=108, lots=1).command))
        with pytest.raises(RuntimeError, match="strategy timer abort") as exc:
            endpoint().simulate(financial_request=suffix_request(EARLY),
                                market_inputs=suffix_market(high=high),
                                strategy=actor, feedback_policy=feedback)
        assert getattr(exc.value, "quantbt_financial_partial", None) is None
        traces.append(actor.trace)
    assert traces[0] == traces[1]
