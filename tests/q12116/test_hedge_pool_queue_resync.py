"""A fresh depth epoch cannot spend trades that predate its queue estimate."""

from dataclasses import replace

import pytest
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event

from .test_delayed_hedge_pool_race import check_restore
from .test_hedge_cross_pool import _pool
from .test_hedge_order_lifecycle import run_hedge
from .test_hedge_pool_maker_transition import balances
from .test_hedge_pool_shared_print import shared
from .test_oma_joint_funding_risk import _rows

PEER = {401: 481, 481: 401}
OWNER = {401: 0, 481: 7}
LEVELS = ((-1, 61, 2), (-1, 62, 1), (1, 60, 1))


def trade(i, at, n, *, epoch=2, economic=None, tid=None, previous=None):
    row = book_event(
        i,
        at,
        kind="trade",
        trade_id=2000 + i if tid is None else tid,
        aggressor_side=1,
        price_ticks=61,
        lots=n,
        epoch=epoch,
        previous=i - 1 if previous is None else previous,
    )
    return row if economic is None else replace(row, economic_at=economic)


def tape(first, horizon, suffix, *, edit=None, truncated=False, reset_at=27):
    base = shared(first=first, horizon=horizon, prints=((24, 2),), edit=edit, effect=26)
    body = base.financial
    book = body.order_bundle
    source = book.liquidity_bundle
    updates = (
        book_event(8, 25, kind="gap", previous=7),
        book_event(
            9, reset_at, epoch=2, reset=True, levels=LEVELS[1:] if truncated else LEVELS
        ),
        *suffix,
    )
    events = source.events + tuple(e for e in updates if e.available_at <= horizon)
    return replace(
        base,
        financial=replace(
            body,
            order_bundle=replace(book, liquidity_bundle=replace(source, events=events)),
        ),
    )


def audit(first, cut, suffix, grants, removed, **options):
    def build(t):
        return tape(first, t, suffix, **options)

    full = build(40)
    out = run_hedge(full)
    # Opening inventory, then one taker and one maker before the gap.
    # The original queue had one external lot, reset has two.
    fills = [(first, 22, 1), (first, 24, 1), *grants]
    rows = [r for r in reports(out) if r["order_id"] >= 300 and r["fill_delta_lots"]]
    assert [
        (
            r["order_id"],
            r["economic_at"],
            r["received_at"],
            r["fill_delta_lots"],
            r["fill_price_ticks"],
            r["liquidity_role"],
        )
        for r in rows
    ] == [(oid, t, t + 4, n, 61, int(t == 22)) for oid, t, n in fills]
    cash = {0: 12300, 7: 12300}
    sold = {0: 0, 7: 0}
    fees = [100] * 4
    for oid, t, n in fills:
        a = OWNER[oid]
        sold[a] += n
        fees.append(100 if t == 22 else 25)
        cash[a] -= 3900 * n + fees[-1]
    assert [r["count"] for r in _rows(out, "account.fees")] == fees
    assert list(out.native.order_execution.report_fee_counts) == fees
    assert balances(out) == {a: (v, 0) for a, v in cash.items()}
    assert [
        (r["account"], r["lots"], r["realized_native_count"])
        for r in _rows(out, "account.terminal_positions")
    ] == [
        (0, 10 - sold[0], -3900 * sold[0]),
        (0, -6, 0),
        (7, 4 - sold[7], -3900 * sold[7]),
        (7, -2, 0),
    ]
    pool = _pool(out)
    assert pool["nav"] == pytest.approx(6 + sum(sold.values()) - sum(fees[4:]) / 100)
    assert pool["maintenance_margin"] == pytest.approx(0.6 * (22 - sum(sold.values())))
    liq = out.native.order_execution.liquidity
    assert list(liq.queue_counters[2:4]) == [sum(sold.values()) - 1, 1 + removed]
    assert (
        dict(zip(liq.counter_names, liq.counters, strict=True))["lots_consumed"] == 23
    )
    check_restore(out, full, build(cut))


@pytest.mark.parametrize("first", PEER)
@pytest.mark.parametrize("cut", [24, 25, 26, 27, 28, 29, 31])
@pytest.mark.parametrize(
    "economic,volume", [(21, 1), (24, 4), (26, 2), (26, 6), (27, 4), (28, 4)]
)
def test_delayed_trade_cannot_spend_reset_estimate(first, cut, economic, volume):
    # Valid later trade of three must still spend the external two if
    # the earlier message was economically before the reset.
    suffix = (trade(10, 28, volume, economic=economic), trade(11, 29, 3))
    grants = (
        [(first, 29, 1)]
        if economic < 27
        else [(first, 28, 1), (PEER[first], 28, 1), (PEER[first], 29, 2)]
    )
    audit(first, cut, suffix, grants, 2)


@pytest.mark.parametrize("first", PEER)
@pytest.mark.parametrize("cut", [24, 25, 26, 27, 28, 29])
@pytest.mark.parametrize("edit", [None, "cancel", "shrink", "reprice"])
@pytest.mark.parametrize("at", [27, 28])
def test_gap_edit_before_new_epoch(first, cut, edit, at):
    other = PEER[first]
    grants = [(other, at, 2)] if edit else [(first, at, 1), (other, at, 1)]
    audit(first, cut, (trade(10, at, 4),), grants, 2, edit=edit)


@pytest.mark.parametrize("first", PEER)
@pytest.mark.parametrize("cut", [25, 26, 27])
@pytest.mark.parametrize("edit", [None, "cancel", "shrink", "reprice"])
def test_reserve_survives_gap_until_effective_edit(first, cut, edit):
    out = run_hedge(tape(first, cut, (), edit=edit))
    held = 3925 if cut < 26 or edit is None else (3900 if edit == "reprice" else 0)
    assert balances(out) == {
        OWNER[first]: (4375 - held, held),
        OWNER[PEER[first]]: (300, 12000),
    }


@pytest.mark.parametrize("first", PEER)
@pytest.mark.parametrize("cut", [25, 27, 28, 29, 30])
@pytest.mark.parametrize(
    "mode",
    [
        "reset",
        "print",
        "trade_id",
        "old_epoch",
        "unknown_price",
        "second_reset",
        "gap_print",
    ],
)
def test_retry_and_resync_never_reuse_volume(first, cut, mode):
    other = PEER[first]
    original = trade(10, 28, 4)
    grants = [(first, 28, 1), (other, 28, 1), (other, 30, 1)]
    removed = 2
    if mode == "trade_id":
        suffix = (original, trade(11, 29, 4, tid=2010), trade(12, 30, 1))
    elif mode in ("reset", "print"):
        retry = (
            original
            if mode == "print"
            else book_event(9, 27, epoch=2, reset=True, levels=LEVELS)
        )
        retry = replace(
            retry,
            event_id=11,
            source_sequence=11,
            economic_at=29,
            available_at=29,
            received_at=29,
        )
        suffix = (original, retry, trade(12, 30, 1, previous=10))
    elif mode == "old_epoch":
        # A foreign sequence invalidates the stream until the next reset.
        suffix = (
            trade(10, 28, 4, epoch=1, previous=8),
            trade(11, 29, 4, previous=9),
            book_event(12, 30, epoch=3, reset=True, levels=LEVELS),
            trade(13, 31, 3, epoch=3),
        )
        grants = [(first, 31, 1)]
    elif mode == "second_reset":
        suffix = (
            original,
            book_event(11, 29, epoch=3, reset=True, levels=LEVELS),
            trade(12, 30, 3, epoch=3),
        )
        removed = 4
    elif mode == "gap_print":
        # Source order within the timestamp invalidates the first token
        # before the deferred match. Only the third epoch can spend.
        suffix = (
            original,
            book_event(11, 28, kind="gap", epoch=2, previous=10),
            book_event(12, 28, epoch=3, reset=True, levels=LEVELS),
            trade(13, 28, 3, epoch=3),
        )
        grants = [(first, 28, 1)]
    else:
        suffix = (
            original,
            book_event(11, 29, epoch=2, previous=10, levels=LEVELS),
            trade(12, 30, 3),
        )
        grants = [(first, 30, 1)]
    audit(first, cut, suffix, grants, removed, truncated=mode == "unknown_price")
