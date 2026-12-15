"""Age a depth fact from its source clock. A delivery never renews a price."""

from dataclasses import replace

import pytest
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)

from .test_delayed_hedge_pool_race import check_restore
from .test_depth_definition_epoch import _audited
from .test_hedge_pool_close_rights import books, run_hedge
from .test_hedge_pool_depth_cost import sweep
from .test_hedge_pool_manual_frontier import with_committed_marks
from .test_native_maintenance_price_grid import _simulate
from .test_order_depth_cash_path import charged
from .test_order_funding_collisions import restart


def tape(side, economic, change, update):
    # 2 lots at 100 and up to 2 at the next price. Sequence 2 arrives
    # at 6 regardless of its source time. Only sequence 3 is current at 7.
    first = book_event(1, 1, levels=((-side, 100, 1), (side, 100 - side, 3)))
    second = book_event(
        2,
        6,
        kind=change,
        previous=1,
        levels=((-side, 100, 1 if change == "delta" else 2),),
    )
    second = replace(second, economic_at=economic)
    if update == "trade":
        third = book_event(
            3,
            7,
            kind="trade",
            previous=2,
            trade_id=90,
            aggressor_side=side,
            price_ticks=100,
            lots=7,
        )
    else:
        level = (
            (side, 100 - side, 3) if update == "opposite" else (-side, 100 + side, 2)
        )
        third = book_event(3, 7, kind="absolute", previous=2, levels=(level,))
    return first, second, third


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("economic", [3, 4, 5])
@pytest.mark.parametrize("change", ["snapshot", "absolute", "delta"])
@pytest.mark.parametrize("update", ["trade", "opposite", "deeper"])
@pytest.mark.parametrize("mode", ["ioc", "fok", "post"])
def test_mixed_age_price_walk(side, economic, change, update, mode):
    post = mode == "post"
    order = place(
        10,
        7,
        lots=1 if post else 3,
        price=100 if post else 100 + side,
        side=side,
        tif="gtc" if post else mode,
        post_only=post,
    )
    raw = request(
        tape(side, economic, change, update), (order,), age=3, fidelity="observed_l2"
    )
    raw = charged(
        replace(
            raw,
            as_of=7,
            opening_balances=(*raw.opening_balances, (0, 1, (10, 0, 0, 0, 0, 0, 0))),
        ),
        1,
    )
    out = _simulate(_audited(raw, 7))
    fresh = 7 - economic <= 3
    expected = []
    if not post:
        if fresh:
            expected.append((10, 100, 2))
        if update == "deeper":
            expected.append((10, 100 + side, 1 if fresh else 2))
        if mode == "fok" and sum(n for _, _, n in expected) < 3:
            expected = []
    assert fills(out) == expected
    orders = out.native.order_execution
    assert ("POST_ONLY_WOULD_TAKE" in orders.report_reasons) == (post and fresh)
    depth = orders.liquidity
    assert depth.counters[3] == sum(n for _, _, n in expected)
    paid = sum(p * n for _, p, n in expected)
    held = post and not fresh
    quote_hold = 101 if held and side == 1 else 0
    base_hold = 1 if held and side == -1 else 0
    assert [
        (row["available"], row["reserved"])
        for row in out.financial_audit_page("account.terminal_balances", 0)["rows"]
    ] == [
        (20000 - side * paid - len(expected) - quote_hold, quote_hold),
        (10 + side * sum(n for _, _, n in expected) - base_hold, base_hold),
    ]
    assert list(orders.report_fee_counts) == [1] * len(expected)
    levels = {
        int(row[0]): (int(row[-1]), bool(ok))
        for row, ok in zip(
            depth.level_values.reshape(-1, 5), depth.level_valid, strict=True
        )
    }
    assert levels[100] == (6, fresh)
    if update == "deeper":
        assert levels[100 + side] == (7, True)


@pytest.mark.parametrize("cut", [5, 6, 7, 8])
@pytest.mark.parametrize("age", [2, 3, 4])
@pytest.mark.parametrize("side", [1, -1])
def test_fok_releases_only_unspent_fresh_levels_after_restore(cut, age, side):
    commands = (
        place(10, 7, lots=3, side=side, price=100 + side, tif="fok"),
        place(11, 8, lots=4, side=side, price=100 + side, tif="ioc"),
    )
    raw = request(
        tape(side, 4, "absolute", "deeper"), commands, age=age, feedback_latency=2
    )
    raw = charged(
        replace(
            raw,
            opening_balances=(*raw.opening_balances, (0, 1, (10, 0, 0, 0, 0, 0, 0))),
        ),
        1,
    )
    full = _audited(raw, 11)
    warm = _simulate(full)
    cold = restart(_audited(raw, cut), full)
    expected = (
        [(10, 100, 2), (10, 100 + side, 1), (11, 100 + side, 1)]
        if age >= 3
        else [(11, 100 + side, 2)]
    )
    assert fills(cold) == fills(warm) == expected
    assert reports(cold) == reports(warm)
    for page in ("terminal_balances", "fees", "cash_postings"):
        name = "account." + page
        assert (
            cold.financial_audit_page(name, 0)["rows"]
            == warm.financial_audit_page(name, 0)["rows"]
        )


@pytest.mark.parametrize("cut", [21, 22, 23, 24, 25, 28])
@pytest.mark.parametrize("economic", [20, 21, 22])
@pytest.mark.parametrize("refresh", [None, 63, 62])
@pytest.mark.parametrize("late", [False, True])
def test_liquidation_cannot_spend_expired_depth(cut, economic, refresh, late):
    def build(horizon):
        req = sweep(levels=((3, 2), (2, 2)), wallet=120, horizon=horizon)
        bundle = req.financial.order_bundle
        liq = bundle.liquidity_bundle
        levels = ((1, 63, 2), (1, 62, 2))
        extra = [
            book_event(5, 19, levels=levels),
            replace(
                book_event(
                    6,
                    23 if late else economic,
                    kind="absolute",
                    previous=5,
                    levels=levels,
                ),
                economic_at=economic,
            ),
        ]
        if refresh:
            extra.append(
                book_event(
                    7, 24, kind="absolute", previous=6, levels=((1, refresh, 2),)
                )
            )
        events = liq.events[:4] + tuple(
            row for row in extra if row.available_at <= horizon
        )
        liq = replace(
            liq, events=events, profile=replace(liq.profile, maximum_age_ns=3)
        )
        return with_committed_marks(
            req, order_bundle=replace(bundle, liquidity_bundle=liq)
        )

    full = build(40)
    out = run_hedge(full)
    # The two GTCs walk ahead of the mandate. At most two remaining
    # lots belong to liquidation. Stale levels provide no budget.
    remaining = [p for p in (63, 62) if p == refresh or 24 - economic <= 3]
    expected = []
    if remaining:
        expected = [(oid, 24, 1, remaining[0] - 60) for oid in (401, 481)]
    if len(remaining) == 2:
        expected.append((302, 24, 2, 2))
    books(out, "long", expected, bill=-4, transfer=32)
    depth = out.native.order_execution.liquidity
    assert depth.counters[3] == 22 + 2 * len(remaining)
    assert [
        row["reason"]
        for row in reports(out)
        if row["order_id"] == 302 and row["reason"]
    ] == ([] if len(remaining) == 2 else ["NO_ELIGIBLE_IMMEDIATE_LIQUIDITY"])
    check_restore(out, full, build(cut))


@pytest.mark.parametrize("cut", [3, 7, 8, 9])
@pytest.mark.parametrize("economic", [4, 5, 6])
def test_expired_reset_cannot_seed_new_queue(cut, economic):
    levels = ((1, 100, 2), (-1, 101, 3))
    events = (
        book_event(1, 1, levels=levels),
        book_event(2, 3, kind="gap", previous=1),
        replace(
            book_event(3, 8, epoch=2, reset=True, levels=levels), economic_at=economic
        ),
        book_event(
            4,
            9,
            epoch=2,
            previous=3,
            kind="trade",
            trade_id=44,
            aggressor_side=-1,
            price_ticks=100,
            lots=3,
        ),
    )
    raw = charged(
        request(events, [place(10, 2, lots=2, price=100, post_only=True)], age=3), 1
    )
    full = _audited(raw, 11)
    warm = _simulate(full)
    cold = restart(_audited(raw, cut), full)
    # Once the queue has a valid estimate, the print is independent
    # evidence. An unsupported reset must keep the financial hold.
    valid = 8 - economic <= 3
    assert fills(cold) == fills(warm) == ([(10, 100, 1)] if valid else [])
    assert list(cold.native.order_execution.liquidity.queue_counters[2:4]) == (
        [1, 2] if valid else [0, 0]
    )
    for name in ("terminal_balances", "fees"):
        assert (
            cold.financial_audit_page("account." + name, 0)["rows"]
            == warm.financial_audit_page("account." + name, 0)["rows"]
        )
    quote = cold.financial_audit_page("account.terminal_balances", 0)["rows"][0]
    # Each outstanding lot can fill separately and incur its own minimum.
    assert quote["reserved"] == (1 if valid else 2) * (100 + 1)
    assert quote["available"] == 20000 - 2 * (100 + 1)


@pytest.mark.parametrize("economic", [3, 4, 5])
def test_callback_preserves_availability_but_expires_from_source(economic):
    class Client:
        def __init__(self):
            self.trace = {}

        def on_order_event(self, context):
            source = context.observations
            self.trace[context.received_at] = (
                source.known_liquidity_values.tolist(),
                source.known_liquidity_valid.tolist(),
            )

    early = replace(
        book_event(1, 6, levels=((-1, 100, 3),), received=8),
        economic_at=economic,
    )
    updated = book_event(
        2, 10, kind="absolute", previous=1, levels=((1, 99, 1),), received=11
    )
    req = request(
        [early, updated],
        [place(10, 7, lots=1, price=100, tif="ioc")],
        decisions=(5, 7, 8, 9, 11, 12),
        age=4,
    )
    client = Client()
    run(req, client)
    for at in (5, 7):
        assert client.trace[at] == ([], [])
    for at in (8, 9, 11, 12):
        prices, valid = client.trace[at]
        assert prices[-3:] == [100, 3, 6]
        assert valid[-1] == (at - economic <= 4)
        if at >= 11:
            assert prices[:3] == [99, 1, 10]
            assert valid[0]


@pytest.mark.parametrize("cut", [6, 7])
@pytest.mark.parametrize("kind", ["snapshot", "absolute", "delta"])
@pytest.mark.parametrize("renewed", [False, True])
@pytest.mark.parametrize("original", [3, 4, 5])
def test_last_sequence_sets_age_at_tied_availability(cut, kind, renewed, original):
    last = 6 if renewed else original
    events = (
        book_event(1, 1, levels=((-1, 100, 3),)),
        replace(
            book_event(2, 6, kind="absolute", previous=1, levels=((-1, 100, 2),)),
            economic_at=original,
        ),
        replace(
            book_event(3, 6, kind=kind, previous=2, levels=((-1, 100, 1),)),
            economic_at=last,
        ),
    )
    req = request(events, (place(10, 7, tif="ioc", price=100, lots=4),), age=3)
    full = _audited(req, 10)
    warm = _simulate(full)
    cold = restart(_audited(req, cut), full)
    lots = 3 if kind == "delta" else 1
    assert fills(cold) == fills(warm) == ([(10, 100, lots)] if 7 - last <= 3 else [])
