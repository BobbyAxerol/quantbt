"""Late print lots compete with real holds, without erasing the FIFO remainder."""

from dataclasses import replace
from itertools import product

import pytest

from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from .test_depth_definition_epoch import _audited
from .test_fee_inventory_rights import charged, trade
from .test_native_maintenance_price_grid import _simulate
from .test_reserve_release_priority import wallet
from .test_same_tick_reserve_competition import race, replay


def frontier(style, size, *, at=8, clock=7, fee=0, edit=None, split=False, base=False):
    # Eight units, four held by #12 after #10 releases. At t8, #15
    # reserves two on a different instrument. The first print qualifies
    # before its sweep. #14 is another account behind #12 at the same price.
    kind = "fok" if style == "full" else style
    raw = race((1,), (kind,), fee, False)
    b = raw.order_bundle
    first, other, _ = b.liquidity_bundle.events
    if style == "full":
        other = replace(
            other, levels=(replace(other.levels[0], lots=2), *other.levels[1:])
        )
    commands = list(b.scheduled_commands)
    if base:
        # Base fee one per fill. The ordinary two-lot sell holds four.
        # Each account has enough for its own initial split-fill reserve.
        raw = replace(
            raw,
            opening_balances=(
                (0, 0, (20000, 0, 0, 0, 0, 0, 0)),
                (1, 1, (4, 0, 0, 0, 0, 0, 0)),
                (0, 1, (12, 0, 0, 0, 0, 0, 0)),
            ),
        )
        rule = charged(
            replace(
                raw,
                order_bundle=replace(
                    b,
                    instruments=b.instruments[:1],
                    scheduled_commands=tuple(commands[:-1]),
                    liquidity_bundle=replace(b.liquidity_bundle, events=(first,)),
                ),
            ),
            1,
            1,
        ).order_bundle.instruments[0]
        b = replace(b, instruments=(rule, replace(rule, symbol=1)))
        commands[1] = replace(
            commands[1], command=replace(commands[1].command, demand_count=12)
        )
    if edit:
        fields = (
            dict(revision_id=2, demand_count=7, demand_unit="lots", price_ticks=101)
            if edit == "amend"
            else {}
        )
        commands.append(place(21, 10, action=edit, order_id=12, **fields))
    prints = [replace(trade(2, at, 1, size), economic_at=clock)]
    if split:
        prints.append(replace(trade(3, at, 1, 1), economic_at=clock))
    n = 2 + len(prints)
    prints.extend([trade(n, 12, 1, 1), trade(n + 1, 13, 1, 15)])
    return replace(
        raw,
        order_bundle=replace(
            b,
            scheduled_commands=tuple(commands),
            liquidity_bundle=replace(
                b.liquidity_bundle, events=(first, other, *prints)
            ),
        ),
    )


def check(out, expected, fee, *, held=0, opening=8, peer=2, base=False):
    # Independent debit of both wallets, one fee per execution.
    cash = [20000, 0]
    stock = [opening, peer]
    assert fills(out) == [(oid, 99 if oid == 15 else 101, n) for _, oid, n in expected]
    assert [r["economic_at"] for r in reports(out) if r["report_kind"] == 3] == [
        t for t, _, _ in expected
    ]
    assert all(r["received_at"] == r["economic_at"] + 4 for r in reports(out))
    assert out.native.order_execution.report_fee_counts.tolist() == [fee] * len(
        expected
    )
    for _, oid, n in expected:
        owner = int(oid == 14)
        stock[owner] -= n + int(base) * fee
        cash[owner] += n * (99 if oid == 15 else 101) - int(not base) * fee
        assert min(stock) >= 0
    for owner in (0, 1):
        assert wallet(out, owner, 0) == (cash[owner], 0)
        locked = 0 if owner else held
        assert wallet(out, owner, 1) == (stock[owner] - locked, locked)
    assert out.nav == sum(cash) + 100 * sum(stock)


def oracle(style, size, at):
    # Broker phases at a tie: admit, execute qualified print, then sweep.
    # Before t8 a partial maker re-reserves all leaves, so #15 cannot enter.
    took = 0 if at < 8 else {"miss": 0, "fok": 0, "ioc": 1, "full": 2, "gtc": 1}[style]
    held = int(style == "gtc" and at >= 8)
    stock = 8 - took - held
    first = min(size - 1, 6 if at == 8 else 8 if at < 8 else stock)
    second = min(size - 1 - first, 2)
    rows = [(at, 12, first), (at, 14, second)]
    rows.insert(0 if at > 8 else 2, (8, 15, took))
    # Only new prints at t12 and t13 may use returned inventory.
    left = stock - first
    rival = 2 - second
    rows.extend(
        [
            (12, 12, min(1, left)),
            (12, 14, int(not left and rival > 0)),
            (13, 12, max(0, left - 1)),
            (13, 14, max(0, rival - int(not left))),
        ]
    )
    return [r for r in rows if r[2]], held


@pytest.mark.parametrize("style", ["miss", "fok", "ioc", "full", "gtc"])
@pytest.mark.parametrize("size", [6, 7, 8, 9, 10])
@pytest.mark.parametrize("at", [7, 8, 9])
@pytest.mark.parametrize("cut,fee", list(product((7, 8, 12), (0, 1))))
def test_only_a_later_print_can_spend_released_base(style, size, at, cut, fee):
    out = replay(frontier(style, size, at=at, fee=fee), cut)
    expected, held = oracle(style, size, at)
    check(out, expected, fee, held=held)
    assert all(row["working"] == 0 for row in orders(out) if row["order_id"] == 12)


@pytest.mark.parametrize("style", ["fok", "miss", "ioc", "full"])
@pytest.mark.parametrize("cut", [7, 8, 10, 12])
def test_two_qualified_prints_do_not_use_pending_capacity(style, cut):
    out = replay(frontier(style, 7, fee=1, split=True), cut)
    expected, _ = oracle(style, 8, 8)
    check(out, expected, 1)


@pytest.mark.parametrize("style", ["miss", "fok", "ioc"])
@pytest.mark.parametrize("edit", ["cancel", "amend"])
@pytest.mark.parametrize("cut", [7, 8, 10, 12])
def test_confirmed_remainder_accepts_edit_before_client_fill(style, edit, cut):
    out = replay(frontier(style, 7, edit=edit, fee=1), cut)
    rows = [r for r in reports(out) if r["order_id"] == 12 and r["economic_at"] == 10]
    assert [r["report_kind"] for r in rows] == [7 if edit == "cancel" else 9]
    expected = [(8, 12, 6)]
    if style == "ioc":
        expected.append((8, 15, 1))
    if edit == "amend":
        expected.extend([(12, 12, 1), (13, 14, 2)])
    else:
        expected.extend([(12, 14, 1), (13, 14, 1)])
    check(out, expected, 1)


@pytest.mark.parametrize("style", ["miss", "fok", "ioc", "full"])
@pytest.mark.parametrize("clock", [4, 5, 6, 7, 8])
def test_growth_cutoff_and_pending_hold_are_independent(style, clock):
    raw = frontier(style, 8, clock=clock)
    out = replay(raw, 8)
    if clock == 4:
        # #12 grew at t5. The old trade cannot clear even external depth.
        took = {"miss": 0, "fok": 0, "ioc": 1, "full": 2}[style]
        expected = ([(8, 15, took)] if took else []) + [(13, 12, 8 - took), (13, 14, 2)]
    elif clock == 5:
        # Only #12 is in the qualified prefix. No retroactive peer fill.
        expected, _ = oracle(style, 7, 8)
    else:
        expected, _ = oracle(style, 8, 8)
    check(out, expected, 0)


@pytest.mark.parametrize("style", ["miss", "fok", "ioc", "full"])
def test_temporary_hold_does_not_report_a_false_terminal(style):
    out = _simulate(_audited(frontier(style, 7), 8))
    maker = next(r for r in orders(out) if r["order_id"] == 12)
    assert maker["filled"] == 6
    assert maker["working"] == (0 if style == "full" else 2)
    assert wallet(out, 0, 1) == ({"miss": 2, "fok": 2, "ioc": 1, "full": 0}[style], 0)


@pytest.mark.parametrize("style", ["miss", "fok", "ioc", "full"])
@pytest.mark.parametrize("cut", [7, 8, 12])
def test_base_fee_and_split_fill_hold_have_different_debits(style, cut):
    out = replay(frontier(style, 8, base=True), cut)
    expected = [(8, 12, 7)]
    took = {"miss": 0, "fok": 0, "ioc": 1, "full": 2}[style]
    if took:
        expected.append((8, 15, took))
    # Four units are returned if #15 misses. One minimum consumes a
    # unit on each of the two later one-lot executions.
    if took < 2:
        expected.append((12, 12, 1))
    else:
        expected.append((12, 14, 1))
    if not took:
        expected.append((13, 12, 1))
    expected.append((13, 14, 1 if took == 2 else 2))
    check(out, expected, 1, opening=12, peer=4, base=True)
