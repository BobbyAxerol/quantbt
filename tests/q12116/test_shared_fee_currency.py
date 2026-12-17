"""Wallet-level oracles for two spot books sharing a third fee currency."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills

from .test_fee_inventory_rights import sale
from .test_native_maintenance_price_grid import _simulate
from .test_order_depth_cash_path import fee
from .test_spot_base_quote_competition import market
from .test_spot_liability_frontier import replay, view


def rates(amounts):
    return tuple(
        fee(3, amount)
        if amount > 0
        else replace(fee(3, 0), basis="native_per_lot", rate=str(amount))
        for amount in amounts
    )


def books(
    route,
    *,
    tokens=24,
    eth=(1,),
    btc=(1,),
    lots=(3, 4),
    edit="keep",
    arrival=3,
    credit="none",
    charges=(),
    delta=(),
    zero=False,
    late=None,
):
    # 12 BTC, 10 ETH, token worth 7 USD. Two independent USD books.
    raw = market(route, credit, edit, late=late)
    b = raw.order_bundle
    first = sale(10, 2, lots[0], price=3)
    first = replace(first, command=replace(first.command, symbol=1, post_only=True))
    second = sale(11, arrival, lots[1])
    commands = [first, second]
    for row in b.scheduled_commands[2:]:
        if edit == "shrink":
            row = replace(row, command=replace(row.command, price_ticks=3))
        commands.append(row)
    depth = b.liquidity_bundle
    if depth:
        depth = replace(
            depth,
            events=tuple(
                replace(
                    e,
                    aggressor_side=1,
                    price_ticks=3,
                    lots=(1 if e.available_at == 5 else 30) + int(e.available_at == 5),
                )
                if e.symbol == 1 and e.kind == "trade"
                else e
                for e in depth.events
            ),
        )
    opportunities = tuple(
        replace(q, side=-1, price_ticks=3, lots=1 if q.available_at == 5 else 30)
        if q.symbol == 1
        else q
        for q in b.opportunities
    )
    bindings = tuple(
        replace(
            rule,
            quote=0,
            maker_fees=rates(fees),
            taker_fees=rates(tuple(x for x in fees if x > 0)),
        )
        for rule, fees in zip(b.instruments, (btc, eth), strict=True)
    )
    carry = raw.carry_bundle
    if carry:
        fix, pay, *changes = carry.events
        if zero:
            pay = replace(pay, rate="0")
        pay = replace(pay, fees=charges)
        if changes:
            changes = [replace(changes[0], fees=delta)]
        carry = CarryBundle((fix, pay, *changes))
    return replace(
        raw,
        currencies=(*raw.currencies, raw.currencies[0]),
        fx=(*raw.fx[:2], replace(raw.fx[1], value=2.0), replace(raw.fx[1], value=7.0)),
        opening_balances=(*raw.opening_balances, (0, 3, (tokens, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(
            b,
            instruments=bindings,
            liquidity_bundle=depth,
            scheduled_commands=tuple(commands),
            opportunities=opportunities,
        ),
        carry_bundle=carry,
    )


def check(out, tokens, executions, *, funding=0, fees=()):
    """Rebuild each currency in native integer units with fixed reporting FX."""
    actual = [(order, price, size) for order, price, size, _ in executions]
    assert fills(out) == actual
    counts = [cost for *_, parts in executions for cost in parts]
    assert out.native.order_execution.report_fee_counts.tolist() == counts
    wallet = [20000, 12 + funding, 10, tokens]
    for currency, cost, _ in fees:
        wallet[currency] -= cost
    for order, price, lots, components in executions:
        wallet[0] += price * lots
        wallet[2 if order == 10 else 1] -= lots
        wallet[3] -= sum(components)
    money = balances(out)
    for key, amount in enumerate(wallet):
        row = money.get((0, key), (0,) * 7)
        assert min(row) >= 0
        assert row[0] + row[1] == amount and not any(row[2:])
    assert out.nav == sum(
        q * rate for q, rate in zip(wallet, (1, 100, 2, 7), strict=True)
    )
    assert all(r["received_at"] == r["available_at"] + 4 for r in reports(out))


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("edit,remaining", [("keep", 2), ("cancel", 0), ("shrink", 1)])
@pytest.mark.parametrize("funds", [-1, 0, 1])
@pytest.mark.parametrize("parts", [(2,), (1, 1)])
@pytest.mark.parametrize("cut", [5, 7, 9])
def test_partial_releases_only_unneeded_fee_reserve(
    route, edit, remaining, funds, parts, cut
):
    # One ETH sold at t5, with one or two left after an optional revision.
    # The other seller needs four units of fee collateral at t8.
    needed = 2 * (1 + remaining) + 4
    tokens = max(6, needed + funds)
    raw = books(route, tokens=tokens, eth=parts, arrival=8, edit=edit)
    allowed = tokens >= needed
    prefix = _simulate(view(raw, 8))
    held = 2 * remaining + 4 * int(allowed)
    assert balances(prefix)[0, 3][:2] == (tokens - 2 - held, held)
    executions = [(10, 3, 1, parts)]
    if allowed:
        executions.append((11, 101, 4, (1,)))
    if remaining:
        executions.append((10, 3, remaining, parts))
    check(replay(raw, cut), tokens, executions)


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("arrival", [3, 6])
@pytest.mark.parametrize("tokens", [2, 3, 4])
@pytest.mark.parametrize("cut", [4, 5, 8])
def test_maker_rebate_becomes_spendable_when_posted(route, arrival, tokens, cut):
    raw = books(route, tokens=tokens, eth=(-1,), arrival=arrival)
    admitted = tokens + int(arrival > 5) >= 4
    executions = [(10, 3, 1, (-1,))]
    if admitted:
        executions.append((11, 101, 4, (1,)))
    executions.append((10, 3, 2, (-2,)))
    check(replay(raw, cut), tokens, executions)


@pytest.mark.parametrize("tif", ["ioc", "fok"])
@pytest.mark.parametrize("arrival", [3, 6])
@pytest.mark.parametrize("tokens", [1, 2, 3])
@pytest.mark.parametrize("cut", [4, 5, 6])
def test_taker_cannot_use_a_future_maker_rebate(tif, arrival, tokens, cut):
    raw = books("depth", tokens=tokens, eth=(-1,), btc=(2,), arrival=arrival)
    b = raw.order_bundle
    first, _ = b.scheduled_commands
    take = sale(11, arrival, 1, price=99, tif=tif)
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(first, take)))
    executions = [(10, 3, 1, (-1,)), (10, 3, 2, (-2,))]
    if tokens + int(arrival > 5) >= 2:
        executions.insert(int(arrival > 5), (11, 99, 1, (2,)))
    check(replay(raw, cut), tokens, executions)


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("cut", [5, 7, 8, 10, 12])
@pytest.mark.parametrize(
    "credit,zero,btc_change,charges,delta",
    [
        ("fund", False, 3, ((2, 2, 901),), ()),
        ("debit", False, -3, ((2, 2, 901), (3, 1, 902)), ()),
        ("fund", False, 3, ((2, -2, 901), (3, 1, 902)), ()),
        ("fund", False, 3, ((1, 3, 900), (2, 2, 901)), ()),
        ("fund", True, 0, ((2, 2, 901), (3, 1, 902)), ()),
        ("fund", True, 0, ((1, 2, 900), (2, -2, 901)), ()),
        ("correct", False, 4, ((2, 2, 901),), ((2, -1, 903), (3, 1, 904))),
        ("correct", False, 4, ((3, 1, 901),), ((2, 2, 904), (1, 3, 905))),
    ],
)
def test_bill_and_revision_update_every_affected_wallet(
    route, cut, credit, zero, btc_change, charges, delta
):
    raw = books(
        route,
        tokens=60,
        lots=(20, 20),
        credit=credit,
        charges=charges,
        delta=delta,
        zero=zero,
    )
    all_costs = charges + delta
    btc = 12 + btc_change - sum(q for c, q, _ in all_costs if c == 1)
    eth = 9 - sum(q for c, q, _ in all_costs if c == 2)
    # The grant may grow after settlement. Held size never grows just
    # because more inventory has appeared, and must shrink on a debit.
    before = _simulate(view(raw, 8))
    mid = balances(before)
    held_btc = min(
        12,
        12
        + (0 if zero else (-3 if credit == "debit" else 3))
        - sum(q for c, q, _ in charges if c == 1),
        btc,
    )
    held_eth = min(9, 9 - sum(q for c, q, _ in charges if c == 2), eth)
    assert mid[0, 1][:2] == (btc - held_btc, held_btc)
    assert mid[0, 2][:2] == (eth - held_eth, held_eth)
    assert mid[0, 3][1] == held_btc + held_eth
    out = replay(raw, cut)
    check(
        out,
        60,
        [(10, 3, 1, (1,)), (11, 101, btc, (1,)), (10, 3, eth, (1,))],
        funding=btc_change,
        fees=all_costs,
    )
    clocks = out.native.order_execution.account_report_times.reshape(-1, 3).tolist()
    assert clocks.count([7, 7, 12]) == 1
    if delta:
        assert clocks.count([8, 8, 14]) == 1


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("credit", ["fund", "debit", "correct"])
@pytest.mark.parametrize("reverse", [True, False])
def test_unfunded_fee_cannot_publish_part_of_a_bill(route, credit, reverse):
    costs = ((2, 2, 801), (3, 40, 802))
    if reverse:
        costs = costs[::-1]
    revision = credit == "correct"
    raw = books(
        route,
        tokens=30,
        lots=(20, 20),
        credit=credit,
        charges=() if revision else costs,
        delta=costs if revision else (),
    )
    prefix = _simulate(view(raw, 7 if revision else 6)).native
    with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
        _simulate(view(raw, 20))
    failed = caught.value.quantbt_financial_partial
    assert failed.balance_keys.tolist() == prefix.balance_keys.tolist()
    assert failed.balance_counts.tolist() == prefix.balance_counts.tolist()
    assert failed.order_execution.original_fill_count == 1
    for key in ("account.operations", "account.terminal_reservations"):
        assert (
            failed.financial_audit_page_v1(key, 0, 64, 4096)["rows"]
            == prefix.financial_audit_page_v1(key, 0, 64, 4096)["rows"]
        )


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("cut", [5, 7, 10])
@pytest.mark.parametrize("fee_tokens", [1, 2, 3])
def test_only_released_fee_collateral_can_pay_the_bill(route, reverse, cut, fee_tokens):
    # At t6 one fee has been charged and all 21 tokens left are held.
    # Shrinking the ETH sale by two lots frees exactly two tokens.
    costs = ((2, 2, 911), (3, fee_tokens, 912))
    if reverse:
        costs = costs[::-1]
    raw = books(route, tokens=22, lots=(20, 20), credit="fund", charges=costs)
    before = _simulate(view(raw, 6))
    assert balances(before)[0, 3][:2] == (0, 21)
    if fee_tokens > 2:
        with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
            _simulate(view(raw, 20))
        assert (
            caught.value.quantbt_financial_partial.balance_counts.tolist()
            == before.native.balance_counts.tolist()
        )
        return
    assert balances(_simulate(view(raw, 7)))[0, 3][:2] == (2 - fee_tokens, 19)
    check(
        replay(raw, cut),
        22,
        [(10, 3, 1, (1,)), (11, 101, 15, (1,)), (10, 3, 7, (1,))],
        funding=3,
        fees=costs,
    )


@pytest.mark.parametrize("economic", [6, 8])
@pytest.mark.parametrize("cut", [5, 7, 9, 11])
@pytest.mark.parametrize("zero", [False, True])
def test_rebate_in_second_wallet_cannot_consume_a_past_print(economic, cut, zero):
    charges = ((2, -2, 913), (3, 1, 914))
    raw = books(
        "depth", tokens=60, lots=(20, 20), credit="fund", charges=charges, zero=zero
    )
    b = raw.order_bundle
    book = b.liquidity_bundle
    last = replace(book.events[-1], economic_at=economic)
    raw = replace(
        raw,
        order_bundle=replace(
            b, liquidity_bundle=replace(book, events=(*book.events[:-1], last))
        ),
    )
    change = 0 if zero else 3
    expected = [(10, 3, 1, (1,)), (11, 101, 12 + change, (1,))]
    if economic > 7:
        expected.append((10, 3, 11, (1,)))
    check(replay(raw, cut), 60, expected, funding=change, fees=charges)
