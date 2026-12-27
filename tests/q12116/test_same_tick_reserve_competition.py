"""FIFO depends on settled effects, even across overlapping symbol sweeps."""

from dataclasses import replace
from itertools import product

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from .test_depth_definition_epoch import _audited
from .test_fee_inventory_rights import charged, sale, trade
from .test_modeled_immediate_match_frontier import _command, _quote
from .test_native_maintenance_price_grid import _simulate
from .test_oma_matching_constraints import grouped_book
from .test_oma_ordinary_margin import gross
from .test_oma_risk_recovery import cancel
from .test_order_funding_collisions import restart
from .test_reserve_release_priority import LEVELS, wallet
from .test_same_tick_feedback import reconcile
from .test_shared_owned_orders import fills as owner_fills, plan, wallets


def replay(raw, cut):
    full = _audited(raw, 20)
    warm = _simulate(full)
    cold = restart(_audited(raw, cut), full)
    assert reports(cold) == reports(warm)
    assert balances(cold) == balances(warm)
    assert cold.nav == warm.nav
    return cold


def race(symbols, styles, fee, split, *, release=False, stagger=0):
    # #12 has priority over #14 after #10 returns four units to the wallet.
    peer = sale(14, 6, 2)
    initial = [
        place(10, 2, lots=4, side=-1, price=102, post_only=True),
        sale(12, 3, 8),
        place(11, 5, action="cancel", order_id=10),
        replace(peer, command=replace(peer.command, account=1)),
    ]
    cmds = initial.copy()
    for j, (symbol, style) in enumerate(zip(symbols, styles, strict=True)):
        row = place(
            15 + j,
            8 + j * stagger,
            lots=2,
            side=-1,
            price=100 if style == "miss" else 99,
            tif="ioc" if style == "miss" else style,
        )
        cmds.append(replace(row, command=replace(row.command, symbol=symbol)))
    if release:
        cmds.append(place(19, 10, action="cancel", order_id=15 + styles.index("gtc")))
    prints = [trade(2, 11, 1, 2), trade(3, 11, 1, 1)] if split else [trade(2, 11, 1, 3)]
    raw = charged(
        request(
            [book_event(1, 1, levels=LEVELS), *prints], initial, feedback_latency=4
        ),
        0,
        fee,
        opening=8,
    )
    b = raw.order_bundle
    book = b.liquidity_bundle
    alt = replace(
        book_event(51, 1, levels=LEVELS),
        source_id=72,
        source_sequence=1,
        sequence=1,
        symbol=1,
    )
    b = replace(
        b,
        instruments=(*b.instruments, replace(b.instruments[0], symbol=1)),
        scheduled_commands=tuple(cmds),
        liquidity_bundle=replace(book, events=(book.events[0], alt, *prints)),
    )
    return replace(
        raw,
        accounts=(0, 1),
        opening_balances=(*raw.opening_balances, (1, 1, (2, 0, 0, 0, 0, 0, 0))),
        order_bundle=b,
    )


def check_race(out, symbols, styles, fee, split, release=False):
    # One bid per symbol. A FOK for two cannot consume it. A partial GTC
    # still holds the other lot. Only its later cancellation grows #12.
    used = set()
    expected = []
    for j, (symbol, style) in enumerate(zip(symbols, styles, strict=True)):
        if style in ("gtc", "ioc") and symbol not in used:
            used.add(symbol)
            expected.append((15 + j, 99, 1))
    maker = 14 if release else 12
    expected.extend((maker, 101, n) for n in ([1, 1] if split else [2]))
    assert fills(out) == expected
    assert out.native.order_execution.report_fee_counts.tolist() == [fee] * len(
        expected
    )
    assert all(r["received_at"] == r["economic_at"] + 4 for r in reports(out))
    assert [
        r["economic_at"]
        for r in reports(out)
        if r["report_kind"] == 3 and r["order_id"] == maker
    ] == [11] * (1 + int(split))
    assert wallet(out, 1, 1) == (0, 0 if release else 2)
    proceeds = 202 - fee * (1 + int(split))
    assert wallet(out, 1, 0) == (proceeds if release else 0, 0)
    assert wallet(out, 0, 0) == (
        20000 + (99 - fee) * len(used) + (0 if release else proceeds),
        0,
    )
    free, held = wallet(out, 0, 1)
    assert free + held == 8 - len(used) - (0 if release else 2)
    assert free == (4 - len(used) if release else 0)
    assert out.nav == 21002 - len(used) - fee * len(expected)


@pytest.mark.parametrize(
    "styles",
    list(product(("ioc", "miss", "fok"), repeat=2))
    + [("gtc", "fok"), ("fok", "gtc"), ("gtc", "ioc"), ("ioc", "gtc")],
)
@pytest.mark.parametrize("symbols", [(0, 1), (1, 0)])
@pytest.mark.parametrize("cut", [5, 7, 8, 11])
@pytest.mark.parametrize("fee,split", list(product((0, 1), (False, True))))
def test_other_symbol_transient_reserve_cannot_requeue_maker(
    styles, symbols, cut, fee, split
):
    out = replay(race(symbols, styles, fee, split), cut)
    check_race(out, symbols, styles, fee, split)


@pytest.mark.parametrize(
    "styles", [("fok", "fok"), ("ioc", "ioc"), ("ioc", "fok"), ("miss", "ioc")]
)
@pytest.mark.parametrize(
    "symbols,stagger", [((0, 0), 0), ((1, 1), 0), ((1, 0), 1), ((0, 1), 1)]
)
def test_same_symbol_and_separate_sweeps(styles, symbols, stagger):
    out = replay(race(symbols, styles, 1, True, stagger=stagger), 8)
    check_race(out, symbols, styles, 1, True)


@pytest.mark.parametrize(
    "styles", [("gtc", "fok"), ("ioc", "gtc"), ("gtc", "ioc"), ("miss", "gtc")]
)
@pytest.mark.parametrize("symbols", [(0, 1), (1, 0)])
@pytest.mark.parametrize("cut", [8, 10])
def test_real_gtc_release_requeues_maker(styles, symbols, cut):
    out = replay(race(symbols, styles, 1, True, release=True), cut)
    check_race(out, symbols, styles, 1, True, True)


@pytest.mark.parametrize("mode", ["cancel_maker", "cancel_taker", "cancel_both"])
@pytest.mark.parametrize("tif", ["ioc", "fok", "gtc"])
@pytest.mark.parametrize("cut", [2, 3])
def test_stp_prefix_and_external_fok_partition_same_tick_depth(mode, tif, cut):
    raw = grouped_book(mode, tif, control=True)
    b = raw.order_bundle
    maker, first, last = b.scheduled_commands
    atomic_stop = tif == "fok" and mode != "cancel_maker"
    last = replace(
        last,
        available_at=3,
        economic_at=3,
        received_at=3,
        command=replace(last.command, demand_count=5 if atomic_stop else 3),
    )
    out = replay(
        replace(raw, order_bundle=replace(b, scheduled_commands=(maker, first, last))),
        cut,
    )
    expected = [
        (30 if atomic_stop else 20, 100, 2),
        (20 if mode == "cancel_maker" else 30, 102, 3),
    ]
    assert fills(out) == expected
    hold = 2 if mode == "cancel_taker" or atomic_stop else 0
    assert wallet(out, 0, 1) == (2 - hold, hold)
    for account, identity in [(1, 20), (2, 30)]:
        lots = sum(n for i, _, n in expected if i == identity)
        spent = sum(px * n for i, px, n in expected if i == identity)
        assert wallet(out, account, 1) == (lots, 0)
        assert wallet(out, account, 0) == (20000 - spent, 0)
    assert out.nav == 60194


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("swap,reverse", list(product((False, True), repeat=2)))
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_three_alpha_reuse_after_cancel_before_receipt(side, swap, reverse, mode):
    # Both replacements see the same released collateral. Only the first
    # four-lot order fits. Two successive prints must belong to that owner.
    commands = (
        _command(10, 1, 0, side, 4, 100),
        cancel(11, 10, 5),
        _command(20, 6, 0, side, 4, 100),
        _command(30, 6, 0, side, 4, 100),
    )
    fee = OrderExecutionFee(
        currency=1, basis="quote_notional", rate="0.01", minimum_count=0
    )
    req = gross(
        commands, (_quote(1, 9, side, 1, 100), _quote(2, 11, side, 3, 100)), fees=(fee,)
    )
    f = req.financial
    book = f.order_bundle
    req = replace(
        req,
        financial=replace(
            f,
            opening_balances=((0, 1, (100, 0, 0, 0, 0, 0, 0)),),
            order_bundle=replace(
                book,
                profile=replace(book.profile, report_mode=mode),
                instruments=(replace(book.instruments[0], upper_price_ticks=100),),
            ),
        ),
    )
    winner, loser = ("b", "c") if swap else ("c", "b")
    owners = ((10, "a"), (11, "a"), (20, winner), (30, loser))
    out = reconcile(plan(req, owners[::-1] if reverse else owners))
    assert [(r.owner, r.signed_lots, r.report.fees) for r in owner_fills(out)] == [
        (winner, side, ((1, 1),)),
        (winner, side * 3, ((1, 3),)),
    ]
    assert [
        (r.owner, r.order_id) for r in out.receipts if r.report.kind == "Rejected"
    ] == [(loser, 30)]
    for time, qty in ((11, 0), (12, side), (14, 4 * side)):
        assert out.received_lots(time) == {
            (0, 0, "net", owner): qty if owner == winner else 0
            for owner in ("a", "b", "c")
        }
    assert wallets(out) == {(0, 1): (96, 0)}
    assert out.physical.nav == 96
