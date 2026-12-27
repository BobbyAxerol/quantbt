"""A resting manual order and an arriving liquidation share one executable quote."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import reports

from .test_delayed_hedge_pool_race import race, assert_book, check_restore
from .test_hedge_order_lifecycle import run_hedge
from .test_modeled_immediate_match_frontier import _command, _quote
from .test_physical_action_partial_cancel import _order_state


def contest(
    *,
    first=0,
    side="long",
    lots=1,
    depth=2,
    improvement=1,
    resting=19,
    step=0,
    edit=None,
    effect=24,
    quote_at=24,
    manual=401,
    horizon=40,
    retry=False,
    same=False,
    cleanup=True,
    touch=False,
):
    req = race(
        first=first,
        side=side,
        depth=0,
        improvement=improvement,
        retry_quote=False,
        horizon=horizon,
    )
    body = req.financial
    book = body.order_bundle
    owner = first if same else 7 - first
    sign = -1 if side == "long" else 1
    px = 60 - sign * improvement
    rows = list(body.carry_bundle.events)
    binding = int(owner == 7)
    setup = rows[binding]
    rows[binding] = replace(
        setup, payload=(*setup.payload, manual, 1 if sign == -1 else 2)
    )
    if not retry:
        rows = [e for e in rows if e.event_id not in (1303, 1304)]
    commands = list(book.scheduled_commands)
    commands.append(
        _command(
            manual, resting - 2, owner, sign, lots, px, tif="gtc", reduce_only=True
        )
    )

    def change(action, identity, at):
        args = {}
        if action == "amend":
            args = dict(
                revision_id=2, demand_unit="lots", demand_count=1, price_ticks=px
            )
        cmd = OrderExecutionCommand(
            action=action, order_id=manual, command_id=identity, **args
        )
        commands.append(
            OrderExecutionScheduledCommand(
                command=cmd,
                event_id=10000 + identity,
                source_id=20000 + identity,
                source_sequence=0,
                economic_at=at,
                available_at=at,
                received_at=at,
            )
        )

    if edit:
        change(edit, 501, effect - 2)
    if cleanup and edit != "cancel":
        change("cancel", 502, 31)
    quotes = list(book.opportunities)
    if touch:
        quotes.append(_quote(90, 23, sign, 1, px))
    quotes.append(_quote(91, quote_at, sign, depth, px, microstep=step))
    orders = replace(
        book,
        profile=replace(book.profile, amend_latency_ns=2),
        scheduled_commands=tuple(c for c in commands if c.available_at <= horizon),
        opportunities=tuple(q for q in quotes if q.available_at <= horizon),
    )
    return replace(
        req,
        financial=replace(
            body, order_bundle=orders, carry_bundle=CarryBundle(tuple(rows))
        ),
    )


def expected_auction(first, side, manual, depth, improvement, manual_lots, *, at=24):
    # Opening fills leave NAV 10 against 22 gross lots at mark 60 and MM 1%.
    # Keep amounts in cents. The charge of 100 applies to each nonempty fill.
    sign = -1 if side == "long" else 1
    px = 60 - sign * improvement
    taken = min(depth, manual_lots)
    expected = [(manual, at, 7 - first, sign, taken, px)] if taken else []
    nav = 1000 + (taken * improvement - int(taken > 0)) * 100
    uncovered = 60 * (22 - taken) - nav
    if uncovered > 0 and depth > taken and at == 24:
        expected.append(
            (301 if first == 0 else 302, at, first, sign, min(2, depth - taken), px)
        )
    return expected


@pytest.mark.parametrize("first,manual", [(0, 401), (7, 481)])
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("depth", [1, 2, 3, 4])
@pytest.mark.parametrize("improvement", [1, 3, 4, 5])
@pytest.mark.parametrize("cut", [22, 24, 28])
def test_resting_reduction_precedes_liquidation_and_can_restore_pool(
    first, manual, side, depth, improvement, cut
):
    args = dict(
        first=first, side=side, manual=manual, depth=depth, improvement=improvement
    )
    full = contest(**args)
    out = run_hedge(full)
    expected = expected_auction(first, side, manual, depth, improvement, 1)
    assert_book(out, expected)
    assert _order_state(out, manual)[:3] == (1, 0, "Terminal")
    check_restore(out, full, contest(**args, horizon=cut))


@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("depth", [1, 3])
@pytest.mark.parametrize("edit", ["cancel", "amend"])
@pytest.mark.parametrize("effect", [23, 24, 25])
@pytest.mark.parametrize("cut", [23, 24, 25])
def test_effective_edit_changes_only_the_unexecuted_quantity(
    first, side, depth, edit, effect, cut
):
    args = dict(first=first, side=side, lots=2, depth=depth, edit=edit, effect=effect)
    full = contest(**args)
    out = run_hedge(full)
    demand = 2 if effect > 24 else int(edit == "amend")
    expected = expected_auction(first, side, 401, depth, 1, demand)
    assert_book(out, expected)
    assert _order_state(out, 401)[:3] == (min(depth, demand), 0, "Terminal")
    check_restore(out, full, contest(**args, horizon=cut))


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("edit", [None, "amend", "cancel"])
@pytest.mark.parametrize("cut", [22, 23, 24, 27])
def test_partial_before_arrival_is_charged_once_and_edit_targets_total(side, edit, cut):
    args = dict(side=side, lots=2, depth=3, touch=True, edit=edit)
    full = contest(**args)
    out = run_hedge(full)
    sign = -1 if side == "long" else 1
    px = 60 - sign
    expected = [(401, 23, 7, sign, 1, px)]
    if edit is None:
        expected.append((401, 24, 7, sign, 1, px))
    expected.append((301, 24, 0, sign, 2, px))
    assert_book(out, expected)
    assert _order_state(out, 401)[:3] == (1 + int(edit is None), 0, "Terminal")
    check_restore(out, full, contest(**args, horizon=cut))


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("at,step", [(23, 0), (24, 0), (24, 7), (25, 0)])
@pytest.mark.parametrize("cut", [23, 24, 26])
def test_one_improving_fill_removes_authority_even_with_unused_depth(
    side, at, step, cut
):
    args = dict(side=side, depth=3, improvement=4, quote_at=at, step=step)
    full = contest(**args)
    out = run_hedge(full)
    assert_book(out, expected_auction(0, side, 401, 3, 4, 1, at=at))
    terminal = [r for r in reports(out) if r["order_id"] == 301][-1]
    assert (terminal["economic_at"], terminal["received_at"]) == (24, 28)
    if at < 24 or (at == 24 and step == 0):
        assert terminal["reason"] == "MAINTENANCE_MANDATE_CHANGED"
    else:
        assert terminal["reason"] in {
            "NO_IMMEDIATE_LIQUIDITY",
            "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY",
        }
    check_restore(out, full, contest(**args, horizon=cut))


@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("horizon", [21, 22, 23, 24, 25, 28])
def test_sell_cash_hold_survives_only_until_effective_cancel(first, horizon):
    from .test_oma_joint_funding_risk import _rows

    req = contest(
        first=first, lots=2, depth=1, edit="cancel", effect=25, horizon=horizon
    )
    out = run_hedge(req)
    wallets = {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    }
    # A sell at 61 closes a 100 entry. Each remaining lot needs 39 plus a fee of 1.
    spent = 4000 * int(horizon >= 24)
    hold = 8000 if horizon < 24 else 4000 if horizon == 24 else 0
    cash = {0: 8800, 7: 8200}
    assert wallets[first] == (cash[first], 0)
    assert wallets[7 - first] == (cash[7 - first] - spent - hold, hold)
    assert _order_state(out, 401)[:2] == (int(horizon >= 24), hold // 4000)


def with_committed_marks(req, **changes):
    from .test_delayed_hedge_pool_race import COMMITTED

    rebuilt = replace(req, financial=replace(req.financial, **changes), handshake=None)
    caps = rebuilt.handshake.required_capabilities
    if COMMITTED in caps:
        return rebuilt
    return replace(
        rebuilt,
        handshake=replace(rebuilt.handshake, required_capabilities=(*caps, COMMITTED)),
    )


def depth_contest(side, improvement, first, depth, horizon=40):
    from tests.liquidity_q12109.test_public_depth import book_event, request

    req = contest(
        first=first, side=side, resting=24, improvement=improvement, horizon=horizon
    )
    sign = 1 if side == "short" else -1
    # A depth snapshot quotes the book side, opposite the executable order.
    ladder = [
        (3, 1, 10, 100),
        (9, -1, 6, 110),
        (13, 1, 4, 100),
        (17, -1, 2, 110),
        (24, sign, depth, 60 - sign * improvement),
    ]
    snapshots = [
        book_event(i, at, levels=((-s, price, n),))
        for i, (at, s, n, price) in enumerate(ladder, 1)
        if at <= horizon
    ]
    liquidity = request(snapshots, []).order_bundle.liquidity_bundle
    orders = replace(
        req.financial.order_bundle, liquidity_bundle=liquidity, opportunities=()
    )
    return with_committed_marks(req, order_bundle=orders)


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("depth", [1, 2, 3])
@pytest.mark.parametrize("improvement", [1, 4])
@pytest.mark.parametrize("cut", [23, 24, 28])
def test_depth_arrivals_share_levels_and_cold_cursor(
    side, first, depth, improvement, cut
):
    args = (side, improvement, first, depth)
    full = depth_contest(*args)
    out = run_hedge(full)
    expected = expected_auction(first, side, 401, depth, improvement, 1)
    assert_book(out, expected)
    book = out.native.order_execution.liquidity
    assert dict(zip(book.counter_names, book.counters, strict=True))[
        "lots_consumed"
    ] == 22 + sum(fill[4] for fill in expected)
    check_restore(out, full, depth_contest(*args, horizon=cut))


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("improvement", [1, 4])
def test_voluntary_ioc_does_not_acquire_maintenance_privileges(side, improvement):
    req = contest(side=side, improvement=improvement, depth=3)
    body = req.financial
    sign = 1 if side == "short" else -1
    px = 60 - sign * improvement
    ioc = _command(301, 22, 0, sign, 2, px, reduce_only=True, tif="ioc")
    book = body.order_bundle
    orders = replace(book, scheduled_commands=(*book.scheduled_commands, ioc))
    events = tuple(
        e for e in body.carry_bundle.events if e.event_id not in (1301, 1302)
    )
    full = with_committed_marks(
        req, order_bundle=orders, carry_bundle=CarryBundle(events)
    )
    out = run_hedge(full)
    expected = [(401, 24, 7, sign, 1, px)]
    if side == "short":
        # A voluntary close is still authorized if the GTC restores margin.
        expected.append((301, 24, 0, sign, 2, px))
    else:
        assert (
            "pending SELL risk repricing requires deficit-free baselines"
            in out.native.order_execution.report_reasons
        )
    assert_book(out, expected)


def test_deficit_cannot_be_increased_by_fees_on_pending_sales():
    out = run_hedge(contest(improvement=0, depth=3))
    assert_book(out, [])
    assert (
        "order risk worsens pooled maintenance deficit"
        in out.native.order_execution.report_reasons
    )
