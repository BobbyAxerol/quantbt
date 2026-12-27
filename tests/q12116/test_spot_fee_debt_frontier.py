"""Spot maker rights after signed fees, shared turnover and debt service."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request

from .test_depth_definition_epoch import _audited
from .test_fee_inventory_rights import charged, sale, trade
from .test_modeled_opportunity_eligibility import _audited as audit_quote
from .test_modeled_opportunity_eligibility import _quote
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import restart
from .test_physical_action_durable_receipts import _advance


def replay(raw, cut):
    audit = _audited if raw.order_bundle.liquidity_bundle else audit_quote
    full = audit(raw, 20)
    batch = _simulate(full)
    with NativeFinancialStreamSessionV2(full) as session:
        _advance(session)
        warm = session.result(finalize=True)
    cold = restart(audit(raw, cut), full)
    assert reports(batch) == reports(warm) == reports(cold)
    assert orders(warm) == orders(cold)
    assert balances(batch) == balances(warm) == balances(cold)
    assert batch.nav == warm.nav == cold.nav
    # Stream dispatches include client feedback and have their own ordinals.
    for row, static in zip(orders(cold), orders(batch), strict=True):
        assert row == dict(
            static, terminal_economic_ordinal=row["terminal_economic_ordinal"]
        )
    for key in (
        "report_fee_counts",
        "fee_volume_counts",
        "order_times",
        "order_times_valid",
    ):
        assert (
            getattr(batch.native.order_execution, key).tolist()
            == getattr(warm.native.order_execution, key).tolist()
            == getattr(cold.native.order_execution, key).tolist()
        )
    assert all(r["received_at"] == r["economic_at"] + 4 for r in reports(cold))
    return cold


def maker(
    owned,
    demand,
    prints,
    *,
    liability="accrue_interest",
    step=100,
    charge=-1,
    tier=None,
    route="depth",
):
    # The first unit printed consumes external depth. Quotes report net grants.
    events = [book_event(1, 1, levels=((1, 99, 1), (-1, 101, 1)))]
    events.extend(
        trade(i + 2, t, 1, n + int(i == 0)) for i, (t, n) in enumerate(prints)
    )
    raw = charged(
        request(events, [sale(12, 3, demand)], feedback_latency=4),
        1,
        charge,
        opening=owned + int(bool(liability)),
        next_charge=tier,
        fixed_price=True,
    )
    if liability:
        raw = replace(
            raw,
            currencies=(
                raw.currencies[0],
                replace(raw.currencies[1], principal_limit=6),
            ),
            operations=(
                FinancialOperation(70, 70, "borrow", (0, 1, 2), 0, 0),
                FinancialOperation(71, 71, liability, (0, 1, 1), 2, 2),
            ),
        )
    b = raw.order_bundle
    if route == "quote":
        opp = tuple(
            replace(
                _quote(50 + t, t, age=0, role="maker", lots=n), price_ticks=101, side=-1
            )
            for t, n in prints
        )
        b = replace(b, liquidity_bundle=None, opportunities=opp)
    return replace(
        raw,
        order_bundle=replace(
            b, instruments=(replace(b.instruments[0], quantity_quantum=str(step)),)
        ),
    )


def wallet(
    out,
    owned,
    sales,
    fees,
    *,
    liability="accrue_interest",
    step=100,
    sibling=False,
    volume=False,
):
    # Reconstruct via posted atomic units. No pre-financing from the current rebate.
    gross = 0
    for (oid, px, lots), cost in zip(sales, fees, strict=True):
        assert owned >= lots * step + max(cost, 0)
        owned -= lots * step + cost
        gross += px * lots * step
    expected = ([(15, 101, 1)] if sibling else []) + sales
    assert fills(out) == expected
    native = out.native.order_execution
    assert native.report_fee_counts.tolist() == [
        c for (oid, _, _), c in zip(sales, fees, strict=True) if oid == 12
    ]
    if volume:
        assert native.fee_volume_counts.tolist() == [gross + 101 * int(sibling)]
    cash = 20000 + gross - 101 * int(sibling)
    book = balances(out)
    assert book[0, 0] == (cash, 0, 0, 0, 0, 0, 0)
    if sibling:
        assert book[0, 2] == (1, 0, 0, 0, 0, 0, 0)
    row = book.get((0, 1), (0,) * 7)
    assert sum(row[:2]) == owned + 3 * int(bool(liability))
    assert row[2:] == (
        0,
        2 * int(bool(liability)),
        int(liability == "accrue_interest"),
        0,
        int(liability == "accrue_payable"),
    )
    assert out.nav == cash + 100 * (owned + int(sibling))


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("liability", [None, "accrue_interest", "accrue_payable"])
@pytest.mark.parametrize("tier", [None, 0, 1])
@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("cut", [3, 5, 6, 7])
def test_rebate_backs_only_the_next_grant(route, liability, tier, delta, cut):
    step = 500
    n = step + delta
    raw = maker(
        n * step,
        n + 3,
        [(5, n + 2), (7, 4)],
        liability=liability,
        step=step,
        tier=tier,
        route=route,
    )
    out = replay(raw, cut)
    cost = -1 if tier is None else tier
    again = n >= step + max(cost, 0)
    wallet(
        out,
        n * step,
        [(12, 101, n)] + [(12, 101, 1)] * again,
        [-n] + [cost] * again,
        liability=liability,
        step=step,
        volume=tier is not None,
    )
    assert [r["economic_at"] for r in reports(out) if r["report_kind"] == 3] == [5] + [
        7
    ] * again


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("cut", [3, 5, 7])
@pytest.mark.parametrize("first", [1, 2])
def test_net_zero_inventory_change_replenishes_next_grant(route, first, cut):
    # Extreme signed fee makes net balance changes unobservable to a cache.
    out = replay(maker(2, 4, [(5, first), (7, 5)], route=route, step=1), cut)
    wallet(out, 2, [(12, 101, first), (12, 101, 2)], [-first, -2], step=1)


def competing(raw, threshold, other, levels, *, different_base=False):
    b = raw.order_bundle
    (primary,) = b.instruments
    sibling = replace(primary, symbol=1, upper_price_ticks=99)
    if different_base:
        sibling = replace(sibling, upper_price_ticks=101, base=2, quantity_quantum="1")
        raw = replace(
            raw,
            currencies=(*raw.currencies, raw.currencies[1]),
            fx=(*raw.fx, raw.fx[1]),
        )
    ext = replace(
        book_event(51, 1, levels=levels),
        event_id=51,
        source_id=72,
        symbol=1,
        sequence=1,
        source_sequence=1,
    )
    book = b.liquidity_bundle
    events = (book.events[0], ext, *book.events[1:])
    (prof,) = b.fee_profiles
    (schedule,) = prof.schedules
    low, high = schedule.tiers
    tiers = (
        replace(low, taker_fees=()),
        replace(high, minimum_committed_count=threshold, taker_fees=()),
    )
    prof = replace(prof, schedules=(replace(schedule, tiers=tiers),))
    other = replace(other, command=replace(other.command, symbol=1))
    return replace(
        raw,
        order_bundle=replace(
            b,
            scheduled_commands=(*b.scheduled_commands, other),
            instruments=(primary, sibling),
            liquidity_bundle=replace(book, events=events),
            fee_profiles=(prof,),
        ),
    )


@pytest.mark.parametrize("amount", [100, 101, 102])
@pytest.mark.parametrize("threshold", [100, 101, 102])
@pytest.mark.parametrize("fee", [1, 2])
@pytest.mark.parametrize("cut", [3, 5, 8])
@pytest.mark.parametrize("print_after", [False, True])
def test_other_market_turnover_reprices_seller(
    amount, threshold, fee, cut, print_after
):
    raw = maker(amount, 2, [(8, 4)] if print_after else [], tier=fee)
    raw = competing(
        raw,
        threshold,
        place(15, 5, lots=1, price=101, tif="fok"),
        ((-1, 101, 2),),
        different_base=True,
    )
    out = replay(raw, cut)
    cost = fee if threshold <= 101 else -1
    funded = amount >= 100 + max(0, cost)
    sold = funded and print_after
    wallet(out, amount, [(12, 101, 1)] * sold, [cost] * sold, sibling=True, volume=True)
    seller = next(r for r in orders(out) if r["order_id"] == 12)
    assert seller["working"] == 2 * int(funded and not sold)
    if not funded:
        assert balances(out)[0, 1][1] == 0
        assert [
            (r["reason"], r["economic_at"])
            for r in reports(out)
            if r["order_id"] == 12 and r["reason"]
        ] == [("NO_TRADABLE_REMAINDER", 5)]


@pytest.mark.parametrize("style,taken", [("miss", 0), ("ioc", 1), ("full", 2)])
@pytest.mark.parametrize("n", [99, 100, 101])
@pytest.mark.parametrize("fee", [0, 1, 2])
@pytest.mark.parametrize("at", [8, 9])
@pytest.mark.parametrize("cut", [5, 8, 9, 12])
def test_rebate_during_competing_sweep(style, taken, n, fee, at, cut):
    owned = (n + 2) * 100
    raw = maker(owned, n + 4, [(at, n + 5), (12, 10)], tier=fee)
    b = raw.order_bundle
    book = b.liquidity_bundle
    opening, late, last = book.events
    cmds = (
        sale(10, 2, 2, reduce=False),
        *b.scheduled_commands,
        place(13, 4, action="cancel", order_id=10),
    )
    raw = replace(
        raw,
        order_bundle=replace(
            b,
            scheduled_commands=cmds,
            liquidity_bundle=replace(
                book, events=(opening, replace(late, economic_at=6), last)
            ),
        ),
    )
    other = place(
        15, 8, lots=2, price=99, side=-1, tif="ioc" if style == "ioc" else "fok"
    )
    out = replay(
        competing(raw, n * 100 * 101, other, ((1, 99, 2 if style == "full" else 1),)),
        cut,
    )
    first = n if at == 8 else n + 2 - taken
    remaining = owned - (first + taken) * 100 + first
    second = max(0, (remaining - fee) // 100)
    legs = [((12, 101, first), -first)]
    if taken:
        legs.insert(int(at == 8), ((15, 99, taken), 0))
    if second:
        legs.append(((12, 101, second), fee))
    sales, costs = zip(*legs, strict=True)
    wallet(out, owned, list(sales), costs, volume=True)
    assert balances(out)[0, 1][1] == 0
    assert next(r["working"] for r in orders(out) if r["order_id"] == 12) == 0


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("units", [301, 302, 303])
@pytest.mark.parametrize("cut", [3, 5, 6, 9])
def test_minimum_charged_per_fill(route, split, units, cut):
    prints = ([(5, 1), (6, 1)] if split else [(5, 2)]) + [(9, 2)]
    out = replay(maker(units, 4, prints, charge=1, route=route), cut)
    lots = ([1, 1] if split else [2]) + [1] * (units >= 302 + split)
    wallet(out, units, [(12, 101, n) for n in lots], [1] * len(lots))


@pytest.mark.parametrize("first", [1, 2])
@pytest.mark.parametrize("following", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("cut", [4, 5, 7])
def test_replenishment_rejoins_behind_the_other_account(first, following, cut):
    raw = maker(2, 4, [(5, first), (7, following)], step=1)
    b = raw.order_bundle
    peer = sale(14, 4, 2)
    peer = replace(peer, command=replace(peer.command, account=1))
    raw = replace(
        raw,
        accounts=(0, 1),
        opening_balances=(*raw.opening_balances, (1, 1, (2, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, peer)),
    )
    out = replay(raw, cut)
    # The other account already stood behind the original seller. Its two
    # lots precede the refreshed external lot and the replenished seller.
    peer_lots = min(2, following)
    renewed = max(0, following - 3)
    expected = [(12, 101, first), (14, 101, peer_lots)]
    if renewed:
        expected.append((12, 101, renewed))
    assert fills(out) == expected
    assert out.native.order_execution.report_fee_counts.tolist() == [
        -n for _, _, n in expected
    ]
    book = balances(out)
    assert book[0, 0][0] == 20000 + 101 * (first + renewed)
    assert book[1, 0][0] == 101 * peer_lots
    assert sum(book[0, 1][:2]) == 5
    assert sum(book[1, 1][:2]) == 2
    assert out.nav == 20400 + 101 * (first + renewed + peer_lots)
