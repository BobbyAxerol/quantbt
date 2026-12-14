"""Reconcile depth sweep costs against literal price levels on a delayed hedge IOC."""

from dataclasses import replace

import pytest
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event

from .test_delayed_hedge_pool_race import check_restore
from .test_hedge_pool_close_rights import books, pair, run_hedge
from .test_hedge_pool_manual_frontier import with_committed_marks
from .test_oma_joint_funding_risk import _rows


def sweep(
    *,
    levels,
    wallet=120,
    start=24,
    horizon=40,
    bill=-4,
    replay=False,
    reverse=False,
    first_bid=61,
):
    # Wallet 7 starts the auction with 'wallet' after opening fees and funding,
    # before any manual fills. Reallocate starting cash to keep pool NAV fixed.
    req = pair(
        levels=levels,
        transfer=wallet - 92 - bill,
        bill=bill,
        horizon=horizon,
        reverse=reverse,
    )
    body = req.financial
    book = body.order_bundle
    clock = start - 2
    commands = tuple(
        replace(c, economic_at=clock, available_at=clock, received_at=clock)
        if c.command.command_id in (401, 481)
        else c
        for c in book.scheduled_commands
    )
    if clock <= horizon < 22:
        source = pair(levels=levels, reverse=reverse)
        commands += tuple(
            replace(c, economic_at=clock, available_at=clock, received_at=clock)
            for c in source.financial.order_bundle.scheduled_commands
            if c.command.command_id in (401, 481)
        )
    events = list(book.liquidity_bundle.events[:4])
    if start < 24 and horizon >= start:
        events.append(book_event(5, start, levels=((1, first_bid, 2),)))
    if horizon >= 24:
        rows = tuple((1, 60 + gain, n) for gain, n in levels)
        events.append(
            book_event(
                6 if start < 24 else 5,
                24,
                levels=rows,
                previous=5 if start < 24 else None,
            )
        )
        if replay and horizon >= 25:
            events.append(
                book_event(
                    events[-1].sequence + 1,
                    25,
                    levels=rows,
                    previous=events[-1].sequence,
                )
            )
    return with_committed_marks(
        req,
        order_bundle=replace(
            book,
            scheduled_commands=commands,
            liquidity_bundle=replace(book.liquidity_bundle, events=tuple(events)),
        ),
    )


def verify_sweep(cut, expected, *, wallet, bill=-4, **kwargs):
    def build(at):
        return sweep(wallet=wallet, horizon=at, bill=bill, **kwargs)

    full = build(40)
    out = run_hedge(full)
    books(out, "long", expected, bill=bill, transfer=wallet - 92 - bill)
    book = out.native.order_execution.liquidity
    assert dict(zip(book.counter_names, book.counters, strict=True))[
        "lots_consumed"
    ] == 22 + sum(n for _, _, n, _ in expected)
    check_restore(out, full, build(cut))
    return [r for r in reports(out) if r["order_id"] == 302]


@pytest.mark.parametrize("cut", [21, 22, 23, 24, 25, 28, 29])
@pytest.mark.parametrize("offset", [-1, 0, 1, 5])
@pytest.mark.parametrize(
    "levels,cost,ioc",
    [
        # 4 lots for 250 either way. GTC 481 costs 38. A single IOC
        # print costs 2*(100-62)+1, two prints cost (37+1)+(39+1).
        (((3, 2), (2, 2)), 115, [(2, 2)]),
        (((3, 3), (1, 1)), 116, [(1, 3), (1, 1)]),
        (((2, 1), (1, 3)), 119, [(2, 1)]),
        # One level inside the IOC limit. Two lots at mark cannot participate.
        (((3, 2), (2, 1), (0, 2)), 77, [(1, 2)]),
    ],
)
def test_depth_cost_at_last_spendable_unit(cut, offset, levels, cost, ioc):
    first, second = [gain for gain, size in levels for _ in range(size)][:2]
    assert cost == (40 - second + 1) + sum(n * (40 - gain) + 1 for n, gain in ioc)
    expected = [(401, 24, 1, first), (481, 24, 1, second)]
    if offset >= 0:
        expected.extend((302, 24, n, gain) for n, gain in ioc)
    rows = verify_sweep(
        cut,
        expected,
        wallet=cost + offset,
        levels=levels,
        replay=True,
        reverse=cut % 2 == 0,
    )
    if offset < 0:
        assert rows[-1]["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
    elif sum(n for n, _ in ioc) < 2:
        assert rows[-1]["reason"] == "IMMEDIATE_REMAINDER_CANCELED"


@pytest.mark.parametrize("start", [22, 23])
@pytest.mark.parametrize("cut", [21, 22, 23, 24, 25, 28, 29])
@pytest.mark.parametrize("wallet", [116, 117, 118, 120])
@pytest.mark.parametrize(
    "levels,cost,ioc",
    [
        (((3, 1), (1, 3)), 118, [(1, 3), (1, 1)]),
        (((2, 2), (1, 2)), 117, [(2, 2)]),
        (((1, 3), (0, 2)), 80, [(1, 1)]),
        (((1, 2), (0, 3)), 40, []),
    ],
)
def test_refresh_preserves_consumed_lots_and_funding(
    start, cut, wallet, levels, cost, ioc
):
    # The first two lots at 61 went to the GTCs. Only the increase
    # at that price and new, strictly better levels remain executable.
    expected = [(401, start, 1, 1), (481, start, 1, 1)]
    if wallet >= cost:
        expected.extend((302, 24, n, gain) for n, gain in ioc)
    verify_sweep(
        cut,
        expected,
        wallet=wallet,
        levels=levels,
        replay=True,
        start=start,
        reverse=cut % 2 == 1,
    )


@pytest.mark.parametrize("cut", [22, 23, 24, 28])
@pytest.mark.parametrize("wallet", [115, 120])
@pytest.mark.parametrize("bill", [0, 2])
def test_margin_recovery_preempts_affordable_sweep(cut, wallet, bill):
    # NAV 10 + bill + 2*(3-1) exceeds MM 12 after both GTCs.
    verify_sweep(
        cut,
        [(401, 24, 1, 3), (481, 24, 1, 3)],
        wallet=wallet,
        bill=bill,
        levels=((3, 2), (2, 2)),
        replay=True,
    )


@pytest.mark.parametrize("cut", [22, 23, 24, 28, 29, 35])
@pytest.mark.parametrize("wallet", [114, 115])
def test_resting_gtc_reserve_is_not_spent_twice(cut, wallet):
    # A book update is not a passive print. Both earlier GTCs keep
    # their reserves until canceled. Only the IOC can take 2 at 63.
    def build(at):
        return sweep(
            levels=((3, 2), (2, 2)),
            wallet=wallet,
            start=22,
            first_bid=60,
            horizon=at,
            replay=True,
        )

    prefix = build(cut)
    out = run_hedge(prefix)
    held = 40 if cut < 35 else 0
    debit = 75 if wallet == 115 and cut >= 24 else 0
    cash = {0: 246 - wallet, 7: wallet + 4 * (cut < 23) - debit}
    assert {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    } == {a: ((total - held) * 100, held * 100) for a, total in cash.items()}
    full = build(40)
    final = run_hedge(full)
    books(
        final,
        "long",
        [(302, 24, 2, 3)] if wallet == 115 else [],
        bill=-4,
        transfer=wallet - 88,
    )
    check_restore(final, full, prefix)
