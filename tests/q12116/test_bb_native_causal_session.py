"""The migrated BB order policy is tested on the actual native owner."""
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.liquidity_execution import LiquidityExecutionBundle, LiquidityExecutionProfile
from quantbt.core.order_execution import OrderExecutionFee, OrderExecutionScheduledCommand
from tests.liquidity_q12109.test_public_depth import book_event
from tests.test_mac_p09_native_reference import _limit, request
from tests.test_mac_p11_joint import _opportunity, _qualified_request
from upgrade.causal_bb_session import (
    BBNativeIntents, BBExecution, BBMarket, BBSignal, CALLER_SCHEMA, CompletedMinute, Quote, execution_bound,
)

PRICE = "0.0001"
PX = 1_000_000


def native_request(*, markets=1, times, opportunities=(), scheduled=(), carry=()):
    financial = request(horizon=40).financial
    instrument = replace(financial.order_bundle.instruments[0], price_quantum=PRICE,
                         upper_price_ticks=PX * 5, maker_fees=(), taker_fees=())
    marks = financial.marks * markets
    risk = financial.order_bundle.initial_risk
    risk = replace(risk, frame=replace(risk.frame, marks=marks))
    orders = replace(financial.order_bundle, instruments=tuple(
        replace(instrument, symbol=index, instrument=index) for index in range(markets)),
        decision_times=times, opportunities=opportunities, scheduled_commands=scheduled, initial_risk=risk)
    return _qualified_request(replace(
        financial, instruments=financial.instruments * markets, marks=marks,
        opening_balances=((0, 0, (20_000, 0, 0, 0, 0, 0, 0)),),
        carry_bundle=CarryBundle(carry),
        risk_request=replace(risk, frame=replace(risk.frame, as_of=40)), order_bundle=orders,
    ))


def source(signal, quotes, minutes=()):
    return BBMarket(0, 0, PRICE, "1", "1", (signal,), quotes, minutes, maximum_lots=100)


def book_rows(result, section):
    return result.financial_audit_page(section, 0)["rows"]


def fill_rows(result):
    return [(row["correlation_id"], row["economic_at"], row["lots"], Fraction(row["price"]))
            for row in book_rows(result, "account.operations")
            if row["kind"] == "PositionFill" and row["parent_row"] is None]


@pytest.mark.parametrize("tif", ("ioc", "fok"))
@pytest.mark.parametrize("roles,cash,expected_fees", (
    (("maker", "taker"), 45, (1, 3)),
    (("taker", "maker"), 45, (3, 1)),
    (("taker", "taker"), 45, (3,)),
))
def test_simultaneous_immediate_orders_use_their_own_fee_roles(tif, roles, cash, expected_fees):
    commands = tuple(
        replace(_limit(10_000 + symbol, side=side, lots=1, price=PX), symbol=symbol, tif=tif)
        for symbol, side in enumerate((1, -1))
    )
    opportunities = tuple(
        replace(_opportunity(1 + symbol, at=3, symbol=symbol, side=command.side, price=PX, lots=1),
                maximum_age_ns=1, role=role)
        for symbol, (command, role) in enumerate(zip(commands, roles, strict=True))
    )
    financial = native_request(markets=2, times=(2, 8), opportunities=opportunities).financial
    orders = financial.order_bundle
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    priced = tuple(replace(binding, maker_fees=(fee,), taker_fees=(replace(fee, minimum_count=3),))
                   for binding in orders.instruments)
    envelope = _qualified_request(replace(financial, order_bundle=replace(orders, instruments=priced),
                                          opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)),)))
    with NativeFinancialStreamSessionV2(envelope) as owner:
        while (view := owner.advance_orders()) is not None:
            owner.submit_orders(commands if view.received_at == 2 else ())
        result = owner.result(finalize=True)
    expected = [(command.order_id, 4, command.side, Fraction(100))
                for command in commands[:len(expected_fees)]]
    assert fill_rows(result) == expected, result.native.order_execution.report_reasons
    assert [row["count"] for row in book_rows(result, "account.fees")] == list(expected_fees)
    balance, = book_rows(result, "account.terminal_balances")
    assert (balance["available"], balance["reserved"]) == (cash - sum(expected_fees), 0)


def run(request, market, *, resume=False, slices=1, interval=1):
    policy = BBExecution(maker_timeout_ns=5, signal_lifetime_ns=20, quote_age_ns=20, child_interval_ns=interval,
                         maximum_slices=slices)
    actor = BBNativeIntents((market,), policy)
    owner = actor.open(request)
    commands = []
    try:
        while (step := actor.advance(owner)) is not None:
            at, batch = step
            commands.extend((at, item) for item in batch)
            if resume and batch and batch[0].action == "cancel":
                packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=actor.snapshot_state())
                owner.close()
                actor = BBNativeIntents((market,), policy)
                owner = actor.restore(request, packet)
        return commands, owner.result(finalize=True)
    finally:
        owner.close()


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("maker_fill", (0, 10))
@pytest.mark.parametrize("executable_at_arrival", (True, False), ids=("fresh-depth", "late-depth"))
def test_bb_timeout_respects_cancel_ack_late_partials_and_earlier_extreme(side, maker_fill, executable_at_arrival):
    last, late_extreme = PX + side * 10_000, PX + side * 100_000
    fallback = 1_010_101 if side > 0 else 989_901
    market = source(BBSignal(1, 2, side, 50_000, 45_000), (
        Quote(1, 1, 2, PX, PX, PX),
        Quote(7, 7, 7, late_extreme, late_extreme, late_extreme),
        Quote(11, 11, 11, last, last, last),
    ))
    opportunity = _opportunity(2, at=14 if executable_at_arrival else 16,
                               symbol=0, side=side, price=fallback, lots=80)
    opportunities = (replace(opportunity, maximum_age_ns=2),)
    if maker_fill:
        opportunities = (replace(_opportunity(1, at=9, symbol=0, side=side, price=PX, lots=maker_fill),
                                 role="maker"), *opportunities)
    envelope = native_request(times=(3, 8, 13, 26), opportunities=opportunities)
    expected = [(10_002, 15, side * (80-maker_fill), Fraction(fallback, 10_000))] if executable_at_arrival else []
    if maker_fill:
        expected.insert(0, (10_000, 9, side * maker_fill, Fraction(100)))
    for resume in (False, True):
        commands, result = run(envelope, market, resume=resume)
        assert [(at, row.action, row.demand_count) for at, row in commands] == [
            (3, "place", 80), (8, "cancel", None), (13, "place", 80-maker_fill),
        ]
        assert commands[0][1].post_only and commands[2][1].tif == "ioc"
        assert fill_rows(result) == expected
        positions = book_rows(result, "account.terminal_positions")
        expected_lots = 80 if executable_at_arrival else maker_fill
        assert sum(row["lots"] for row in positions) == side * expected_lots


@pytest.mark.parametrize("use_book", (False, True), ids=("opportunity", "observed-l2"))
def test_bb_uses_received_not_committed_nav_when_another_symbol_mark_is_late(use_book):
    opening = OrderExecutionScheduledCommand(
        command=replace(_limit(700, side=1, lots=20, price=PX), symbol=1),
        event_id=700, source_id=701, source_sequence=0, economic_at=1, available_at=1, received_at=1,
    )
    market = source(BBSignal(10, 11, 1, 200_000), (Quote(10, 10, 11, PX, PX, PX),))
    disjoint = (_opportunity(1, at=4, symbol=1, side=1, price=PX, lots=20),)
    decisions = []
    for mark in ("100", "200"):
        scheduled, opportunities = opening, disjoint
        if use_book:
            scheduled = replace(opening, command=replace(opening.command, tif="ioc"))
            opportunities = ()
        envelope = native_request(markets=2, times=(12, 22, 25), scheduled=(scheduled,), opportunities=opportunities,
            carry=(CarryEvent(800, "mark", (1, 1000), 8, 8, 801, 0, reference=mark, received_at=22),))
        if use_book:
            financial = envelope.financial
            liquidity = LiquidityExecutionBundle(profile=LiquidityExecutionProfile(
                revision=1, model_id=1, fidelity="observed_l2", maximum_age_ns=100,
            ), events=(replace(book_event(1, 2, levels=((1, PX-1, 20), (-1, PX, 20))), symbol=1),))
            envelope = _qualified_request(replace(financial, order_bundle=replace(
                financial.order_bundle, liquidity_bundle=liquidity)))
        actor = BBNativeIntents((market,))
        with actor.open(envelope) as owner:
            while (view := owner.advance_orders()) is not None:
                if view.received_at == 12:
                    if use_book:
                        with pytest.raises(ValueError, match="unsupported MAC native capital resource profile"):
                            owner.capital_resources_at_pending_decision(view.decision_id, view.event_id, include_received=True)
                    else:
                        payload = owner.capital_resources_at_pending_decision(view.decision_id, view.event_id, include_received=True)
                        assert payload["nav"] == (20_000. if mark == "100" else 22_000.)
                    assert owner.received_nav_at_pending_decision(view.decision_id, view.event_id) == 20_000.
                    with pytest.raises(ValueError, match="current healthy pending decision"):
                        owner.received_nav_at_pending_decision(view.decision_id, view.event_id + 1)
                if view.received_at == 25:
                    assert owner.received_nav_at_pending_decision(view.decision_id, view.event_id) == (
                        20_000. if mark == "100" else 22_000.)
                owner.submit_orders(())
        commands, _ = run(envelope, market)
        decisions.append(commands[0])
    assert decisions[0] == decisions[1]
    assert decisions[0][0] == 12 and decisions[0][1].demand_count == 20


def test_current_incomplete_minute_cannot_change_execution_bound():
    past = tuple(CompletedMinute(t, t, PX + (-1)**t * 1000, "100000") for t in range(-22, -1))
    quote = Quote(0, 0, 0, PX, PX, PX)
    market = source(BBSignal(-2, -1, 1, 50_000), (quote,), past)
    policy = BBExecution(maximum_slices=5)
    future = replace(market, minutes=(*past, CompletedMinute(60, 60, PX + 100_000, "10000000")))
    delayed = replace(market, minutes=(*past, CompletedMinute(-1, 30, PX * 2, "1")))
    values = [execution_bound(row, policy, at=1, quote=quote, side=1, lots=80)
              for row in (market, future, delayed)]
    assert values[0] == values[1] == values[2]
    assert values[0][0] >= 1_000_100


def test_after_fill_receipt_transient_touch_is_kept_when_price_reverts_before_wake():
    signal = BBSignal(1, 2, 1, 50_000, 45_000)
    market = source(signal, (
        Quote(1, 1, 2, PX, PX, PX), Quote(11, 11, 11, PX + 10_000, PX + 10_000, PX + 10_000),
        Quote(16, 16, 16, PX + 100_000, PX + 100_000, PX + 100_000),  # before entry receipt
        Quote(19, 19, 19, PX + 100_000, PX + 100_000, PX + 100_000),
        Quote(20, 20, 20, PX + 15_000, PX + 15_000, PX + 15_000),
    ))
    depth = (
        replace(_opportunity(2, at=14, symbol=0, side=1, price=1_010_101, lots=80), maximum_age_ns=2),
        replace(_opportunity(3, at=22, symbol=0, side=-1, price=1_015_000, lots=80), maximum_age_ns=2),
    )
    envelope = native_request(times=(3, 8, 13, 21, 26), opportunities=depth)
    commands, result = run(envelope, market, resume=True)
    assert [(at, row.side, row.reduce_only) for at, row in commands if row.action == "place"] == [
        (3, 1, False), (13, 1, False), (21, -1, True),
    ]
    assert fill_rows(result) == [
        (10_002, 15, 80, Fraction(1_010_101, 10_000)), (10_003, 23, -80, Fraction("101.5")),
    ]
    untouched = replace(market, quotes=tuple(row for row in market.quotes if row.economic_at != 19))
    commands, result = run(envelope, untouched)
    assert not any(row.reduce_only for _, row in commands)
    assert [row[1:3] for row in fill_rows(result)] == [(15, 80)]


def test_adaptive_fallback_children_spend_only_actual_lots_across_ioc_receipts():
    history = tuple(CompletedMinute(at, at, PX, "100000") for at in range(-22, 0))
    market = source(BBSignal(1, 2, 1, 50_000), (
        Quote(1, 1, 2, PX, PX, PX), Quote(11, 11, 11, PX, PX, PX),
    ), history)
    depth = tuple(replace(_opportunity(i+1, at=at, symbol=0, side=1, price=PX, lots=lots),
                          maximum_age_ns=2)
                  for i, (at, lots) in enumerate(((14, 10), (19, 30), (24, 30), (29, 80))))
    envelope = native_request(times=(3, 8, 13, 30), opportunities=depth)
    commands, result = run(envelope, market, resume=True, slices=3)
    assert [(at, row.demand_count) for at, row in commands if row.action == "place"] == [
        (3, 80), (13, 26), (18, 35), (23, 40),
    ]
    assert [(row[1], row[2]) for row in fill_rows(result)] == [(15, 10), (20, 30), (25, 30)]
    assert book_rows(result, "account.terminal_positions")[0]["lots"] == 70


def test_actual_frozen_signal_graph_and_native_intent_conserve_prefix():
    from upgrade.bb_frozen_signals import bind_frozen_bb_signals

    frozen = Path("/home/bobby/pool_alpha/quantbt/upgrade/alphas/v2_1_q130_standalone_1h_antichase_okx")
    if not frozen.is_dir():
        pytest.skip("local frozen BB strategy was not supplied")
    t = np.arange(260)
    close = 100. + .015*t + (t % 2)*.8
    close[240] += 8.
    open_ = np.r_[close[0], close[:-1]]
    volume = np.full(t.shape, 100.)
    volume[240] = 2000.
    idx = pd.date_range("2026-01-01T01:00Z", periods=len(t), freq="1h").as_unit("ns")
    data = pd.DataFrame(dict(open=open_, high=np.maximum(close, open_)+.1, low=np.minimum(close, open_)-.1,
                             close=close, volume=volume, is_final=True), index=idx)
    receipts = list(map(int, idx.asi8))
    receipts[239] = receipts[241]
    signal_rows = bind_frozen_bb_signals(frozen, data, received_at_ns=receipts, label="close", price_quantum=PRICE)
    entry, = (row for row in signal_rows if row.side and row.closes_at == idx[240].value)
    assert entry.side == 1 and entry.received_at == idx[241].value
    changed = data.copy()
    changed.iloc[241:, :5] = np.column_stack((np.full((len(changed)-241, 4), 1_000.),
                                             np.full(len(changed)-241, 10_000.)))
    revised = bind_frozen_bb_signals(frozen, changed, received_at_ns=receipts, label="close", price_quantum=PRICE)
    assert [row for row in revised if row.closes_at <= idx[240].value] == [
        row for row in signal_rows if row.closes_at <= idx[240].value
    ]
    open_axis = data.set_axis(idx - pd.Timedelta("1h"))
    assert bind_frozen_bb_signals(frozen, open_axis, received_at_ns=receipts, label="open", price_quantum=PRICE) == signal_rows

    local = replace(entry, closes_at=1, received_at=2)
    inputs = source(local, (Quote(1, 1, 2, PX, PX, PX),))
    native = native_request(times=(3, 8))
    commands, _ = run(native, inputs)
    assert commands[0][0] == 3
    assert commands[0][1].demand_count == min(100, int(Fraction(400 * 10_000, entry.stop_ticks)))


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("gap", (False, True))
@pytest.mark.parametrize("resume", (False, True))
def test_bb_partial_entry_stop_preempts_next_child(side, gap, resume):
    history = tuple(CompletedMinute(at, at, PX, "100000") for at in range(-22, 0))
    mark = PX - side * 200_000 if gap else PX
    direction = -side if gap else side
    depth = tuple(
        replace(_opportunity(seq, at=at, symbol=0, side=sign, price=price, lots=qty), maximum_age_ns=2)
        for seq, at, sign, price, qty in ((1, 14, side, PX, 10), (2, 22, direction, mark, 40))
    )
    envelope = native_request(times=(3, 8, 13, 21, 26, 31), opportunities=depth)
    for future in (PX, PX + side * 150_000):
        market = source(BBSignal(1, 2, side, 50_000), (
            Quote(1, 1, 2, PX, PX, PX), Quote(11, 11, 11, PX, PX, PX),
            Quote(19, 19, 19, mark, mark, mark), Quote(25, 25, 25, future, future, future),
        ), history)
        commands, result = run(envelope, market, resume=resume, slices=3, interval=8)
        prefix = [(at, row.side, row.demand_count, row.reduce_only)
                  for at, row in commands if at < 25 and row.action == "place"]
        assert prefix == [(3, side, 80, False), (13, side, 26, False),
                          (21, direction, 10 if gap else 35, gap)]
        assert [row[1:] for row in fill_rows(result)] == [
            (15, side * 10, Fraction(100)),
            (23, direction * (10 if gap else 35), Fraction(mark, 10_000)),
        ]
