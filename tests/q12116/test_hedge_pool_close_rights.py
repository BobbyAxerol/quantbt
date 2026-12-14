"""Two wallets can spend depth together but cannot close each other's lots."""

from dataclasses import replace

import pytest
from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import reports

from .test_delayed_hedge_pool_race import check_restore
from .test_hedge_cross_pool import _pool
from .test_hedge_order_lifecycle import run_hedge
from .test_hedge_pool_gtc_ladder import ladder
from .test_hedge_pool_manual_frontier import with_committed_marks
from .test_oma_joint_funding_risk import _rows
from .test_physical_action_partial_cancel import _order_state


def pair(*, side="long", held=1, transfer=80, retry_other=False, extra=0, **kwargs):
    req = ladder(side=side, sizes=(held, 1, extra) if extra else (held, 1), **kwargs)
    body = req.financial
    rows = [e for e in body.carry_bundle.events if retry_other or e.event_id != 1301]
    # Bind the manual lots to the same wallet and side as mandate 302.
    moved = (481, 411) if extra else (481,)
    for oid in moved:
        payload = rows[0].payload
        loc = payload.index(oid)
        rows[0] = replace(rows[0], payload=payload[:loc] + payload[loc + 2 :])
        rows[1] = replace(
            rows[1], payload=(*rows[1].payload, oid, 1 if side == "long" else 2)
        )
    book = body.order_bundle
    commands = tuple(
        replace(c, command=replace(c.command, account=7))
        if c.command.command_id in moved
        else c
        for c in book.scheduled_commands
    )
    balances = tuple(
        (a, 0, ((amount * 100), 0, 0, 0, 0, 0, 0))
        for a, amount in ((0, 160 - transfer), (7, 94 + transfer))
    )
    return with_committed_marks(
        req,
        opening_balances=balances,
        order_bundle=replace(book, scheduled_commands=commands),
        carry_bundle=CarryBundle(tuple(rows)),
    )


def books(out, side, executions, *, bill=0, transfer=80):
    sign = -1 if side == "long" else 1
    leg = int(sign > 0)
    owners = {411: 7, 481: 7, 401: 0, 302: 7, 301: 0}
    cash = {0: 100 * (158 - transfer), 7: 100 * (92 + transfer + bill)}
    inventory = {0: [10, -6], 7: [4, -2]}
    pnl = {0: [0, 0], 7: [0, 0]}
    expected = []
    for oid, at, n, gain in executions:
        owner = owners[oid]
        px = 60 - sign * gain
        basis = (100, 70 if owner else 110)[leg]
        realized = sign * n * 100 * (basis - px)
        cash[owner] += realized - 100
        pnl[owner][leg] += realized
        inventory[owner][leg] += sign * n
        assert inventory[owner][leg] * sign <= 0
        expected.append((oid, at, at + 4, sign, n, px))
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
    } == {a: (n, 0) for a, n in cash.items()}
    assert [
        (r["account"], r["position_side"], r["lots"], r["realized_native_count"])
        for r in _rows(out, "account.terminal_positions")
    ] == [
        (a, name, inventory[a][i], pnl[a][i])
        for a in (0, 7)
        for i, name in enumerate(("long", "short"))
    ]
    assert [r["count"] for r in _rows(out, "account.fees")] == [100] * (
        4 + len(executions)
    )
    for oid in (481, 401):
        assert _order_state(out, oid)[:3] == (
            sum(n for order, _, n, _ in executions if order == oid),
            0,
            "Terminal",
        )
    nav = sum(cash.values()) + sum(
        100 * (-40 * long - (10 if a else 50) * short)
        for a, (long, short) in inventory.items()
    )
    gross = 60 * sum(long - short for long, short in inventory.values())
    pool = _pool(out)
    assert [
        pool[k]
        for k in (
            "nav",
            "gross_exposure",
            "initial_margin",
            "maintenance_margin",
            "maintenance_shortfall",
        )
    ] == pytest.approx(
        [nav / 100, gross, gross / 20, gross / 100, max(0, gross - nav) / 100]
    )


def exercise(cut, expected, *, side="long", bill=0, transfer=80, **args):
    def build(at):
        return pair(side=side, bill=bill, transfer=transfer, horizon=at, **args)

    full = build(40)
    out = run_hedge(full)
    books(out, side, expected, bill=bill, transfer=transfer)
    check_restore(out, full, build(cut))
    return out


@pytest.mark.parametrize(
    "side,held,free",
    [
        ("long", 1, 2),
        ("long", 2, 2),
        ("long", 3, 1),
        ("long", 4, 0),
        ("short", 1, 1),
        ("short", 2, 0),
    ],
)
@pytest.mark.parametrize("depth", [1, 2, 3, 4, 5, 6])
@pytest.mark.parametrize("bill,cut", [(0, 22), (-4, 23), (2, 24)])
def test_disjoint_close_rights_by_wallet_and_position_side(
    side, held, free, depth, bill, cut
):
    # At dispatch the IOC can only claim the lots not already held by 481.
    # One fill at 61/59 improves NAV by (lots - 1) after the per-fill fee.
    taken = min(depth, held)
    expected = [(481, 24, taken, 1)]
    if depth > held and held != 4:
        expected.append((401, 24, 1, 1))
    available = depth - taken - int(depth > held)
    nav = 100 * (10 + bill + taken - 1)
    maintenance = 60 * (22 - taken - int(depth > held))
    if available and free and nav < maintenance:
        expected.append((302, 24, min(free, available), 1))
    out = exercise(
        cut,
        expected,
        side=side,
        held=held,
        bill=bill,
        depth=depth,
        reverse=depth % 2 == 0,
    )
    if held == 4:
        assert_initial_deficit(out)
    if not free:
        assert not any(r["order_id"] == 302 for r in reports(out))


@pytest.mark.parametrize("cut", [21, 22, 23, 24, 26, 28, 29])
@pytest.mark.parametrize("edit", [None, "decrease", "cancel"])
@pytest.mark.parametrize("held,cap", [(2, 2), (3, 1), (4, 0)])
def test_partial_cancel_or_shrink_never_enlarges_dispatched_cap(cut, edit, held, cap):
    # Fixing precedes a one-lot GTC fill at 22. Dispatch also precedes
    # that fill. The debit posts at 23 and prevents early margin recovery.
    expected = [(481, 22, 1, 1)]
    if not edit:
        expected.append((481, 24, held - 1, 1))
    if held != 4:
        expected.append((401, 24, 1, 1))
    if cap:
        expected.append((302, 24, cap, 1))
    out = exercise(cut, expected, held=held, prior=True, edit=edit, depth=8, bill=-4)
    if not cap:
        assert_initial_deficit(out)
        assert not any(r["order_id"] == 302 for r in reports(out))


@pytest.mark.parametrize("cut", [22, 23, 24, 28])
@pytest.mark.parametrize("effect", [23, 24, 25])
@pytest.mark.parametrize("side", ["long", "short"])
def test_increase_consumes_free_rights_only_at_effect(cut, effect, side):
    if effect <= 24:
        expected = [(401, 24, 1, 1), (481, 24, 2, 1)]
        if side == "long":
            expected.append((302, 24, 2, 1))
    else:
        expected = [
            (481, 24, 1, 1),
            (401, 24, 1, 1),
            (302, 24, 2 if side == "long" else 1, 1),
        ]
    out = exercise(
        cut, expected, side=side, edit="increase", effect=effect, depth=6, bill=-4
    )
    if side == "short" and effect <= 24:
        assert any(
            r["order_id"] == 302 and r["reason"] == "MAINTENANCE_MANDATE_CHANGED"
            for r in reports(out)
        )


@pytest.mark.parametrize("cut", [22, 23, 24, 28])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "held,levels,expected",
    [
        (1, ((2, 1), (1, 3)), [(401, 24, 1, 2), (481, 24, 1, 1), (302, 24, 2, 1)]),
        (
            2,
            ((2, 2), (1, 3)),
            [(401, 24, 1, 2), (481, 24, 1, 2), (481, 24, 1, 1), (302, 24, 2, 1)],
        ),
        (1, ((3, 1), (2, 1), (1, 2)), [(401, 24, 1, 3), (481, 24, 1, 2)]),
    ],
)
def test_same_clock_depth_per_level_charges(cut, reverse, held, levels, expected):
    bill = -4 if held == 2 else 0
    out = exercise(cut, expected, levels=levels, reverse=reverse, held=held, bill=bill)
    book = out.native.order_execution.liquidity
    assert dict(zip(book.counter_names, book.counters, strict=True))[
        "lots_consumed"
    ] == 22 + sum(n for _, _, n, _ in expected)


@pytest.mark.parametrize(
    "cut,zero,seven",
    [
        (21, (38, 40), (52, 120)),
        (22, (38, 40), (52, 80)),
        (23, (38, 40), (128, 0)),
        (24, (38, 0), (88, 0)),
        (26, (38, 0), (88, 0)),
        (29, (38, 0), (88, 0)),
    ],
)
def test_holds_track_exchange_postings_before_client_receipts(cut, zero, seven):
    out = run_hedge(pair(held=3, edit="cancel", prior=True, bill=-4, horizon=cut))
    assert {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    } == {a: (100 * free, 100 * held) for a, (free, held) in ((0, zero), (7, seven))}


@pytest.mark.parametrize("cut", [22, 24, 28])
def test_exhausted_owner_cannot_borrow_but_other_check_can_dispatch(cut):
    out = exercise(
        cut,
        [(481, 24, 2, 1), (401, 24, 1, 1), (301, 24, 2, 1)],
        side="short",
        held=2,
        depth=6,
        bill=-4,
        retry_other=True,
    )
    assert not any(r["order_id"] == 302 for r in reports(out))


def assert_initial_deficit(out):
    # At t19 mark 105 gives NAV 280. Selling four at 61 leaves NAV 103
    # and IM 94.50. One more sale at 61 would leave NAV 58 below IM 89.25.
    assert any(
        r["order_id"] == 401
        and r["economic_at"] == 19
        and r["reason"]
        == "pooled initial deficit requires a nonreversing risk reduction"
        for r in reports(out)
    )


@pytest.mark.parametrize("transfer", [-12, 26, 27, 28])
@pytest.mark.parametrize("depth", [1, 3, 4])
@pytest.mark.parametrize("cut", [23, 24, 28])
def test_unfunded_forced_packet_cannot_evict_an_earlier_funded_gtc(
    transfer, depth, cut
):
    # Wallet 7 has 80, 118, 119 or 120. The GTC owns 40. One IOC lot
    # then costs 40, two cost 79. An unfunded actual packet must fail.
    expected = [(481, 24, 1, 1)]
    if depth >= 2:
        expected.append((401, 24, 1, 1))
    if depth == 3 or (depth == 4 and transfer >= 27):
        expected.append((302, 24, depth - 2, 1))
    out = exercise(cut, expected, depth=depth, transfer=transfer)
    if depth == 4 and transfer < 27:
        assert any(
            r["order_id"] == 302 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
            for r in reports(out)
        )


@pytest.mark.parametrize("cut", [21, 22, 23, 24, 28])
@pytest.mark.parametrize("prior", [False, True])
def test_two_gtcs_on_mandate_owner_spend_distinct_lots(cut, prior):
    expected = [
        (481, 22 if prior else 24, 1, 1),
        (401, 24, 1, 1),
        (411, 24, 2, 1),
        (302, 24, 1, 1),
    ]
    out = exercise(cut, expected, extra=2, prior=prior, depth=6, bill=-4)
    assert _order_state(out, 411)[:3] == (2, 0, "Terminal")
