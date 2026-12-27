"""Two hedge owners share liquidity, never an order's cash or close entitlement."""

from dataclasses import replace

import pytest
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_hedge import funding_entitlement_by_side
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event, request

from .test_delayed_hedge_pool_race import check_restore
from .test_hedge_pool_manual_frontier import contest, with_committed_marks
from .test_hedge_order_lifecycle import run_hedge
from .test_hedge_cross_pool import _pool
from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_joint_funding_risk import _rows
from .test_physical_action_partial_cancel import _order_state

IDS = (481, 401, 411)


def edit_order(cmd, at, target, total=None, price=None):
    terms = (
        {}
        if total is None
        else dict(
            revision_id=2, demand_unit="lots", demand_count=total, price_ticks=price
        )
    )
    action = OrderExecutionCommand(
        command_id=cmd,
        action="cancel" if total is None else "amend",
        order_id=target,
        **terms,
    )
    return OrderExecutionScheduledCommand(
        command=action,
        event_id=10000 + cmd,
        source_id=20000 + cmd,
        source_sequence=0,
        economic_at=at,
        available_at=at,
        received_at=at,
    )


def ladder(
    *,
    side="long",
    sizes=(1, 1),
    depth=4,
    improve=1,
    edit=None,
    effect=23,
    prior=False,
    bill=0,
    levels=None,
    reverse=False,
    horizon=40,
):
    # Owner 0 has 10 long and 6 short. Owner 7 has 4 long and 2 short.
    # Shift the latter short's basis to 70 and add 80 cash to the pool.
    # This leaves NAV 10 at mark 60 and enough cash for three GTC holds.
    req = contest(
        first=7,
        side=side,
        depth=depth,
        improvement=1,
        manual=IDS[0],
        cleanup=False,
        horizon=horizon,
    )
    body = req.financial
    book = body.order_bundle
    side_sign = -1 if side == "long" else 1
    limit = 60 - side_sign
    commands = []
    for c in book.scheduled_commands:
        if c.command.order_id == IDS[0]:
            continue
        if c.command.order_id == 202:
            c = replace(c, command=replace(c.command, price_ticks=70))
        commands.append(c)
    rows = list(body.carry_bundle.events)
    rows[0] = replace(
        rows[0],
        payload=(
            *rows[0].payload,
            *(
                item
                for oid in IDS[1 : len(sizes)]
                for item in (oid, 1 if side == "long" else 2)
            ),
        ),
    )
    for i, n in enumerate(sizes):
        commands.append(
            _command(
                IDS[i],
                22 if levels else 16 + i,
                0,
                side_sign,
                n,
                limit,
                tif="gtc",
                reduce_only=True,
            )
        )
        commands.append(edit_order(601 + i, 31 + i, IDS[i]))
    if edit:
        total = {"increase": 2, "decrease": 1, "reprice": sizes[0], "cancel": None}[
            edit
        ]
        commands.append(
            edit_order(
                551,
                effect - 2,
                IDS[0],
                total,
                limit - side_sign if edit == "reprice" else None,
            )
        )
    if bill:
        # +2 for a short credit or -4 for a long debit at 1% on owner 7.
        leg = "short" if bill > 0 else "long"
        fixing = CarryEvent(
            811, "funding_entitlement", (7, 0, 97), 20, 20, 9811, 0, reference="100"
        )
        rows.append(funding_entitlement_by_side(fixing, leg))
        rows.append(
            CarryEvent(
                812,
                "funding_payment",
                (811,),
                23,
                23,
                9811,
                1,
                rate="0.01",
                received_at=29,
                causes=(811,),
            )
        )
    quotes = [
        replace(q, price_ticks=70) if q.liquidity_id == 12 else q
        for q in book.opportunities
        if q.available_at < 21
    ]
    liquidity = None
    if levels:
        opening = [(3, 1, 10, 100), (9, -1, 6, 110), (13, 1, 4, 100), (17, -1, 2, 70)]
        snapshots = [
            book_event(i, at, levels=((-s, px, n),))
            for i, (at, s, n, px) in enumerate(opening, 1)
        ]
        if horizon >= 24:
            snapshots.append(
                book_event(
                    5,
                    24,
                    levels=tuple(
                        (-side_sign, 60 - side_sign * gain, n) for gain, n in levels
                    ),
                )
            )
        liquidity = request(snapshots, []).order_bundle.liquidity_bundle
        quotes = []
    else:
        if prior:
            quotes.append(_quote(92, 22, side_sign, 1, limit, microstep=6))
        quotes.append(_quote(93, 24, side_sign, depth, 60 - side_sign * improve))
    if reverse:
        commands.reverse()
    orders = replace(
        book,
        scheduled_commands=tuple(c for c in commands if c.available_at <= horizon),
        opportunities=tuple(q for q in quotes if q.available_at <= horizon),
        liquidity_bundle=liquidity,
    )
    balances = ((0, 0, (16000, 0, 0, 0, 0, 0, 0)), (7, 0, (9400, 0, 0, 0, 0, 0, 0)))
    return with_committed_marks(
        req,
        opening_balances=balances,
        order_bundle=orders,
        carry_bundle=CarryBundle(tuple(r for r in rows if r.available_at <= horizon)),
    )


def verify_book(out, side, trades, bill=0):
    """Rebuild the two books in cents without reading quantities from the engine."""
    sign = -1 if side == "long" else 1
    leg = int(sign == 1)
    balances = {0: 15800, 7: 9200 + 100 * bill}
    lots = {0: [10, -6], 7: [4, -2]}
    realized = {0: [0, 0], 7: [0, 0]}
    expected = []
    for oid, at, n, gain in trades:
        owner = 7 if oid == 302 else 0
        price = 60 - sign * gain
        expected.append((oid, at, at + 4, sign, n, price))
        entry = (100, 70 if owner else 110)[leg]
        pnl = (entry - price) * sign * n * 100
        realized[owner][leg] += pnl
        lots[owner][leg] += sign * n
        balances[owner] += pnl - 100
    assert [
        (
            r["order_id"],
            r["economic_at"],
            r["received_at"],
            r["side"],
            r["fill_delta_lots"],
            r["fill_price_ticks"],
        )
        for r in reports(out)
        if r["order_id"] >= 301 and r["fill_delta_lots"]
    ] == expected
    assert {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    } == {a: (amount, 0) for a, amount in balances.items()}
    assert [
        (r["account"], r["position_side"], r["lots"], r["realized_native_count"])
        for r in _rows(out, "account.terminal_positions")
    ] == [
        (a, name, lots[a][i], realized[a][i])
        for a in (0, 7)
        for i, name in enumerate(("long", "short"))
    ]
    assert [r["count"] for r in _rows(out, "account.fees")] == [100] * (4 + len(trades))
    nav = sum(balances.values()) + sum(
        100 * (-40 * long - (10 if a else 50) * short)
        for a, (long, short) in lots.items()
    )
    gross = 60 * sum(long - short for long, short in lots.values())
    pool = _pool(out)
    assert [
        pool[key]
        for key in (
            "nav",
            "gross_exposure",
            "initial_margin",
            "maintenance_margin",
            "maintenance_shortfall",
        )
    ] == pytest.approx(
        [nav / 100, gross, gross / 20, gross / 100, max(0, gross - nav) / 100]
    )


def auction(queue, levels, *, prior=False, bill=0):
    # One maintenance visit after all earlier orders. Compare NAV and MM in cents.
    depth = [list(level) for level in levels]
    trades = [(481, 22, 1, 1)] if prior else []
    for oid, size in [*queue, (302, 2)]:
        if oid == 302:
            nav = 100 * (10 + bill + sum(n * gain - 1 for _, _, n, gain in trades))
            if nav >= 60 * (22 - sum(n for _, _, n, _ in trades)):
                break
        for level in depth:
            n = min(level[1], size)
            if n:
                trades.append((oid, 24, n, level[0]))
                size -= n
                level[1] -= n
    return trades


def verify_case(
    side, cut, queue, *, bill=0, prior=False, levels=None, depth=4, improve=1, **options
):
    args = dict(
        side=side,
        prior=prior,
        bill=bill,
        levels=levels,
        depth=depth,
        improve=improve,
        **options,
    )
    full = ladder(**args)
    out = run_hedge(full)
    trades = auction(queue, levels or [(improve, depth)], prior=prior, bill=bill)
    verify_book(out, side, trades, bill)
    if levels:
        book = out.native.order_execution.liquidity
        assert dict(zip(book.counter_names, book.counters, strict=True))[
            "lots_consumed"
        ] == 22 + sum(n for _, _, n, _ in trades)
    for oid in IDS[: len(options.get("sizes", (1, 1)))]:
        assert _order_state(out, oid)[:3] == (
            sum(n for order, _, n, _ in trades if order == oid),
            0,
            "Terminal",
        )
    check_restore(out, full, ladder(**args, horizon=cut))


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("sizes", [(1, 1), (1, 1, 1)])
@pytest.mark.parametrize("depth", [1, 2, 3, 4, 5])
@pytest.mark.parametrize(
    "improve,bill,cut", [(1, 0, 22), (2, 0, 24), (1, 2, 28), (2, -4, 29)]
)
def test_resting_priority_and_residual_authority(
    side, sizes, depth, improve, bill, cut
):
    verify_case(
        side,
        cut,
        list(zip(IDS, sizes)),
        sizes=sizes,
        depth=depth,
        improve=improve,
        bill=bill,
        reverse=depth % 2 == 0,
    )


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("effect", [23, 24, 25])
@pytest.mark.parametrize("depth", [1, 3, 5])
@pytest.mark.parametrize(
    "edit,first,after",
    [
        ("decrease", 2, [(481, 1), (401, 1)]),
        ("increase", 1, [(401, 1), (481, 2)]),
        ("reprice", 1, [(401, 1), (481, 1)]),
        ("cancel", 2, [(401, 1)]),
    ],
)
def test_priority_changes_at_effect_not_request(
    side, effect, depth, edit, first, after
):
    queue = after if effect <= 24 else [(481, first), (401, 1)]
    verify_case(
        side,
        effect,
        queue,
        edit=edit,
        effect=effect,
        sizes=(first, 1),
        depth=depth,
        improve=2 if edit == "reprice" else 1,
    )


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("cut", [22, 23, 24, 28, 29])
@pytest.mark.parametrize("edit", [None, "cancel", "decrease"])
@pytest.mark.parametrize("bill", [-4, 2])
def test_partial_then_funding_before_any_fill_receipt(side, cut, edit, bill):
    queue = [(401, 1)] if edit else [(481, 1), (401, 1)]
    verify_case(side, cut, queue, sizes=(2, 1), edit=edit, prior=True, bill=bill)


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("cut", [23, 24, 28])
@pytest.mark.parametrize(
    "sizes,levels",
    [
        ((1, 1), ((2, 1), (1, 3))),
        ((1, 2), ((2, 1), (1, 4))),
        ((1, 1), ((2, 3), (1, 1))),
        ((1, 1), ((3, 1), (2, 1), (1, 2))),
    ],
)
def test_source_order_across_depth_and_per_level_fees(
    side, reverse, cut, sizes, levels
):
    # Equal submission clocks. Source 20401 precedes 20481 regardless of input order.
    verify_case(
        side,
        cut,
        [(401, sizes[1]), (481, sizes[0])],
        sizes=sizes,
        levels=levels,
        reverse=reverse,
    )


@pytest.mark.parametrize(
    "cut,available,held",
    [
        (21, 3800, 12000),
        (22, 3800, 8000),
        (23, 7800, 4000),
        (24, 7800, 0),
        (28, 7800, 0),
        (29, 7800, 0),
    ],
)
def test_holds_released_at_the_exchange_frontier(cut, available, held):
    out = run_hedge(
        ladder(sizes=(2, 1), prior=True, edit="decrease", bill=-4, horizon=cut)
    )
    assert {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    } == {0: (available, held), 7: (9200 - 400 * (cut >= 23) - 7900 * (cut >= 24), 0)}


@pytest.mark.parametrize(
    "side,sizes,reason",
    [
        ("long", (3, 1), "INSUFFICIENT_NATIVE_CURRENCY"),
        (
            "short",
            (4, 3),
            "pending reduce-only completion requires path-dependent sizing",
        ),
    ],
)
def test_cannot_borrow_other_wallet_or_cross_zero(side, sizes, reason):
    out = run_hedge(ladder(side=side, sizes=sizes, depth=8))
    assert any(r["order_id"] == 401 and r["reason"] == reason for r in reports(out))
    verify_book(out, side, [(481, 24, sizes[0], 1)])


@pytest.mark.parametrize("voluntary", [False, True])
@pytest.mark.parametrize("depth", [1, 4])
def test_manual_priority_does_not_require_or_confer_a_mandate(voluntary, depth):
    req = ladder(depth=depth)
    book = req.financial.order_bundle
    if voluntary:
        ioc = _command(302, 22, 7, -1, 2, 61, reduce_only=True, tif="ioc")
        book = replace(book, scheduled_commands=(*book.scheduled_commands, ioc))
    rows = tuple(
        r for r in req.financial.carry_bundle.events if r.event_id not in (1301, 1302)
    )
    out = run_hedge(
        with_committed_marks(req, order_bundle=book, carry_bundle=CarryBundle(rows))
    )
    verify_book(out, "long", [(481, 24, 1, 1), (401, 24, 1, 1)][:depth])
    if voluntary:
        assert any(
            r["order_id"] == 302
            and r["reason"]
            == "pending SELL risk repricing requires deficit-free baselines"
            for r in reports(out)
        )


def test_discounted_collateral_keeps_the_deficit_guard():
    from quantbt.core.risk import CollateralSchedule, CollateralTier

    req = ladder()
    book = req.financial.order_bundle
    profiles = tuple(
        replace(
            profile, collateral=(CollateralSchedule(0, (CollateralTier(None, 0.99),)),)
        )
        for profile in book.initial_risk.profiles
    )
    book = replace(book, initial_risk=replace(book.initial_risk, profiles=profiles))
    risk = replace(req.financial.risk_request, profiles=profiles)
    out = run_hedge(with_committed_marks(req, order_bundle=book, risk_request=risk))
    assert any(
        r["order_id"] == 302
        and r["reason"] == "pending SELL risk repricing requires deficit-free baselines"
        for r in reports(out)
    )
    assert not any(r["order_id"] == 302 and r["fill_delta_lots"] for r in reports(out))
