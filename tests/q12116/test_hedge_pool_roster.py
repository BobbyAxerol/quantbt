"""Two physical traders authorize orders independently in one gross pool."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_hedge import (
    POOL_ROSTER_CAPABILITY, funding_entitlement_by_side, hedge_order_sides, maintenance_by_side,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.risk import CollateralSchedule, CollateralTier

from .test_hedge_cross_pool import _pool, pooled
from .test_hedge_order_lifecycle import fills, hedge_case, run_hedge
from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_joint_funding_risk import _rows
from .test_physical_action_durable_receipts import _advance

TRADER = 7
LONG, SHORT, CLOSE = 201, 202, 203


def root(*, two_settlements=True, horizon=40, cash=30_000, fees_cash=None, funding=False, liquidation=False):
    base = pooled(hedge_case(horizon=horizon, cash=7_000 if liquidation else 100_000).financial,
                  donor=4_000 if liquidation else cash)
    book = base.order_bundle
    physical = book.instruments[0]
    symbol = int(two_settlements)
    long_price, short_price = (50, 60) if two_settlements else (100, 110)
    orders = (
        _command(LONG, 12, TRADER, 1, 4, long_price),
        _command(SHORT, 16, TRADER, -1, 2, short_price),
    )
    depth = (_quote(11, 13, 1, 4, long_price), _quote(12, 17, -1, 2, short_price))
    book = replace(book,
        scheduled_commands=(*book.scheduled_commands, *(replace(row, command=replace(row.command, symbol=symbol))
                                                         for row in orders if row.available_at <= horizon)),
        opportunities=(*book.opportunities, *(replace(row, symbol=symbol) for row in depth
                                             if row.available_at <= horizon)))
    setups = base.carry_bundle.events + (hedge_order_sides(
        account=TRADER, symbol=symbol, started_at=0, binding_index=1,
        sides=((LONG, "long"), (SHORT, "short")) + (((CLOSE, "long"),) if liquidation else ()),
    ),)
    ledger = base.instruments
    currencies = base.currencies
    fx, marks = base.fx, base.marks
    balances = base.opening_balances
    funding_events = ()
    if two_settlements:
        fee = replace(physical.maker_fees[0], currency=1)
        book = replace(book, instruments=(*book.instruments, replace(physical, symbol=1, instrument=1,
                                                                     maker_fees=(fee,), taker_fees=(fee,))))
        ledger = (*ledger, replace(ledger[0], settlement=1))
        currencies = currencies * 2
        fx = (*fx, replace(fx[0], value=2.))
        marks = (*marks, replace(marks[0], value=55.))
        balances = (balances[0], (TRADER, 1, balances[1][2]))
        if fees_cash is not None:
            balances += ((TRADER, 0, (fees_cash, 0, 0, 0, 0, 0, 0)),)
    profiles = tuple(replace(profile, collateral=tuple(CollateralSchedule(
        currency, (CollateralTier(None, 1.),)) for currency in range(len(currencies))))
        for profile in book.initial_risk.profiles)
    risk = replace(book.initial_risk, profiles=profiles,
                   frame=replace(book.initial_risk.frame, fx=fx, marks=marks))
    book = replace(book, initial_risk=risk)
    if funding:
        pairs = []
        for account, instrument, side, fixing, reference in (
            (0, 0, "long", 501, "100"), (TRADER, symbol, "short", 503, "50"),
        ):
            entitled = funding_entitlement_by_side(
                CarryEvent(fixing, "funding_entitlement", (account, instrument, 97), 20, 20,
                           fixing + 100, 0, reference=reference), side)
            paid = CarryEvent(fixing + 1, "funding_payment", (fixing,), 21, 21, fixing + 100, 1,
                             rate="0.01", received_at=24, causes=(fixing,))
            pairs.extend((entitled, paid))
        funding_events = tuple(row for row in pairs if row.available_at <= horizon)
    terminal_marks = marks
    if liquidation:
        mark_nodes = tuple(CarryEvent(551 + i, "mark", (i, 100), 21, 21, 651 + i, 0, reference=str(mark))
                           for i, mark in enumerate((60, 20)))
        mandate = maintenance_by_side(maintenance_check(
            event_id=559, source_id=659, source_sequence=1, at=22, account=TRADER, symbol=symbol,
            order_id=CLOSE, task_id=CLOSE, command_id=CLOSE, maximum_lots=1, limit_ticks=40,
            causes=tuple(row.event_id for row in mark_nodes),
        ), "long")
        quote = replace(_quote(13, 22, -1, 1, 40), symbol=symbol)
        funding_events += (*mark_nodes, mandate)
        book = replace(book, opportunities=(*book.opportunities, quote))
        terminal_marks = tuple(replace(mark, value=float(row.reference), available_at=21, economic_at=21)
                      for mark, row in zip(marks, mark_nodes, strict=True))
    final_risk = replace(risk, frame=replace(risk.frame, as_of=horizon, marks=terminal_marks))
    return FinancialExecutionRequestV1(financial=replace(
        base, currencies=currencies, instruments=ledger, fx=fx, marks=marks, opening_balances=balances,
        risk_request=final_risk, order_bundle=book, carry_bundle=CarryBundle((*setups, *funding_events)),
    ))


def positions(result):
    return [(row["account"], row["instrument"], row["position_side"], row["lots"])
            for row in _rows(result, "account.terminal_positions")]


def cash(result):
    return {(row["account"], row["currency"]): row["available"]
            for row in _rows(result, "account.terminal_balances")}


@pytest.mark.parametrize("two_settlements,nav,gross", ((False, 1406., 2310.), (True, 1734., 2340.)))
def test_multiple_pool_traders_retain_own_legs_fees_and_risk(two_settlements, nav, gross):
    request = root(two_settlements=two_settlements)
    assert POOL_ROSTER_CAPABILITY in request.handshake.required_capabilities
    result = run_hedge(request)
    symbol = int(two_settlements)
    assert positions(result) == [(0, 0, "long", 10), (0, 0, "short", -6),
                                 (TRADER, symbol, "long", 4), (TRADER, symbol, "short", -2)]
    assert cash(result) == {(0, 0): 99_800, (TRADER, symbol): 29_800}
    view = _pool(result)
    assert (view["nav"], view["gross_exposure"], view["initial_margin"], view["maintenance_margin"]
            ) == pytest.approx((nav, gross, .05 * gross, .01 * gross))


def test_pool_cannot_pay_a_traders_fee_from_the_wrong_currency():
    result = run_hedge(root(cash=0, fees_cash=30_000))
    assert positions(result) == [(0, 0, "long", 10), (0, 0, "short", -6)]
    assert cash(result)[TRADER, 0] == 30_000
    assert all(row["order_id"] not in (LONG, SHORT) for row in fills(result))


def test_distinct_wallets_can_post_same_clock_funding_and_cold_restore():
    first, end = root(horizon=20, funding=True), root(funding=True)
    caller_schema = "test.hedge_pool_roster"
    with NativeFinancialStreamSessionV2(first) as stream:
        _advance(stream)
        packet = stream.checkpoint(caller_schema=caller_schema, caller_state=b"both sides fixed")
        stream.append(end, expected_generation=0)
        _advance(stream)
        warm = stream.result(finalize=True)
    cold_stream, caller = NativeFinancialStreamSessionV2.restore(
        first, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=caller_schema,
    )
    assert caller == b"both sides fixed"
    with cold_stream:
        cold_stream.append(end, expected_generation=0)
        _advance(cold_stream)
        cold = cold_stream.result(finalize=True)
    for result in (warm, cold, run_hedge(end)):
        assert cash(result) == {(0, 0): 98_800, (TRADER, 1): 29_900}
        assert sorted(row["amount"] for row in _rows(result, "carry.funding_payments")) == [-1000, 100]
    assert _pool(warm) == _pool(cold)


def test_pool_maintenance_binds_the_second_trader_and_preserves_the_opposing_leg():
    result = run_hedge(root(liquidation=True))
    assert [(row["order_id"], row["fill_delta_lots"]) for row in fills(result)][-1] == (CLOSE, 1)
    assert positions(result) == [(0, 0, "long", 10), (0, 0, "short", -6),
                                 (TRADER, 1, "long", 3), (TRADER, 1, "short", -2)]
    assert cash(result) == {(0, 0): 6_800, (TRADER, 1): 2_700}


def test_roster_refuses_alias_and_wrong_trader():
    request = root()
    base = request.financial
    primary, secondary = base.carry_bundle.events
    wrong = replace(secondary, payload=(TRADER, 1, 101, 1))
    with pytest.raises(ContractError, match="duplicate hedge order ID"):
        FinancialExecutionRequestV1(financial=replace(base, carry_bundle=CarryBundle((primary, wrong))))

    commands = list(base.order_bundle.scheduled_commands)
    commands[2] = replace(commands[2], command=replace(commands[2].command, account=0))
    modified = replace(base, order_bundle=replace(base.order_bundle, scheduled_commands=tuple(commands)))
    with pytest.raises(ValueError, match="HEDGE_ORDER_DIRECTION"):
        run_hedge(FinancialExecutionRequestV1(financial=modified))
