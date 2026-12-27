"""Two hedge owners share one queue. The tape, not the fill report, defines the budget."""

from dataclasses import replace

import pytest
from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event

from .test_delayed_hedge_pool_race import check_restore
from .test_hedge_pool_close_rights import pair, run_hedge
from .test_hedge_pool_gtc_ladder import edit_order
from .test_hedge_pool_manual_frontier import with_committed_marks
from .test_hedge_pool_maker_transition import balances
from .test_oma_joint_funding_risk import _rows
from .test_hedge_cross_pool import _pool


def shared(
    *,
    first=401,
    tied=False,
    sizes=(3, 3),
    maker=25,
    edit=None,
    effect=25,
    prints=((25, 5),),
    horizon=40,
    reverse=False,
    ahead=1,
):
    req = pair(levels=((1, 1),), held=sizes[1], transfer=35, bill=-4, horizon=horizon)
    body = req.financial
    book = body.order_bundle
    cmds = [
        c for c in book.scheduled_commands if c.command.command_id not in (481, 401)
    ]
    src = pair(levels=((1, 1),), held=sizes[1])
    for c in src.financial.order_bundle.scheduled_commands:
        oid = c.command.command_id
        if oid not in (401, 481):
            continue
        clock = 20 if tied or oid == first else 21
        if horizon >= clock:
            cmds.append(
                replace(
                    c,
                    command=replace(c.command, demand_count=sizes[int(oid == 481)]),
                    economic_at=clock,
                    available_at=clock,
                    received_at=clock,
                )
            )
    if edit and horizon >= effect - 2:
        total = {"cancel": None, "shrink": 2, "increase": 3, "reprice": 3}[edit]
        cmds.append(
            edit_order(551, effect - 2, first, total, 62 if edit == "reprice" else None)
        )
    (inst,) = book.instruments
    inst = replace(inst, maker_fees=(replace(inst.maker_fees[0], minimum_count=maker),))
    events = list(book.liquidity_bundle.events[:4])
    events.extend(
        [
            book_event(5, 22, levels=((1, 61, 1),)),
            book_event(
                6, 23, levels=((-1, 61, ahead), (-1, 62, 1), (1, 60, 1)), previous=5
            ),
        ]
    )
    for idx, (at, size) in enumerate(prints, 7):
        events.append(
            book_event(
                idx,
                at,
                kind="trade",
                trade_id=2000 + idx,
                aggressor_side=1,
                price_ticks=61,
                lots=size,
                previous=idx - 1,
            )
        )
    return with_committed_marks(
        req,
        carry_bundle=CarryBundle(
            tuple(r for r in body.carry_bundle.events if r.event_id != 1302)
        ),
        order_bundle=replace(
            book,
            instruments=(inst,),
            scheduled_commands=tuple(reversed(cmds) if reverse else cmds),
            liquidity_bundle=replace(
                book.liquidity_bundle,
                events=tuple(e for e in events if e.available_at <= horizon),
            ),
        ),
    )


def verify(cut, expected, *, first=401, maker=25, **args):
    def build(at):
        return shared(first=first, maker=maker, horizon=at, **args)

    full = build(40)
    out = run_hedge(full)
    # Reconstruct both wallets in cents from the intended FIFO grants.
    # The one lot swept at arrival is the sole displayed bid debit.
    fills = [(first, 22, 1, 1)] + [(oid, at, n, 0) for oid, at, n in expected]
    rows = reports(out)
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
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ] == [(oid, at, at + 4, n, 61, role) for oid, at, n, role in fills]
    fees = [100] * 5 + [maker] * len(expected)
    assert [r["count"] for r in _rows(out, "account.fees")] == fees
    assert list(out.native.order_execution.report_fee_counts) == fees
    # 123 apiece after opening fees and wallet 7's funding debit.
    cash = {0: 12300, 7: 12300}
    sold = {0: 0, 7: 0}
    for oid, _, n, taker in fills:
        owner = {401: 0, 481: 7}[oid]
        sold[owner] += n
        cash[owner] -= 3900 * n + (100 if taker else maker)
    assert balances(out) == {owner: (amount, 0) for owner, amount in cash.items()}
    assert [
        (r["account"], r["lots"], r["realized_native_count"])
        for r in _rows(out, "account.terminal_positions")
    ] == [
        (0, 10 - sold[0], -3900 * sold[0]),
        (0, -6, 0),
        (7, 4 - sold[7], -3900 * sold[7]),
        (7, -2, 0),
    ]
    gross = 60 * (22 - sum(sold.values()))
    nav = 6 + sum(sold.values()) - 1 - maker * len(expected) / 100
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
    ] == pytest.approx([nav, gross, gross / 20, gross / 100, max(0, gross / 100 - nav)])
    book = out.native.order_execution.liquidity
    assert book.queue_counters[2] == sum(sold.values()) - 1
    assert (
        dict(zip(book.counter_names, book.counters, strict=True))["lots_consumed"] == 23
    )
    check_restore(out, full, build(cut))
    return rows


@pytest.mark.parametrize("cut", [21, 22, 23, 24, 25, 26, 29])
@pytest.mark.parametrize("first,tied", [(401, False), (481, False), (401, True)])
@pytest.mark.parametrize(
    "prints",
    [
        ((25, 1),),
        ((25, 2),),
        ((25, 5),),
        ((25, 9),),
        ((25, 2), (25, 3)),
        ((25, 3), (25, 2)),
        ((25, 2), (26, 3)),
    ],
)
def test_revealed_level_preserves_exchange_arrival(cut, first, tied, prints):
    # No ask at 61 at the first arrival. When it becomes visible,
    # normal time priority still applies among the two simulated sellers.
    ahead = 1
    left = {first: 2, 882 - first: 3}
    expected = []
    for at, volume in prints:
        spend = min(ahead, volume)
        ahead -= spend
        volume -= spend
        for oid in left:
            n = min(left[oid], volume)
            if n:
                expected.append((oid, at, n))
                left[oid] -= n
                volume -= n
    verify(cut, expected, first=first, tied=tied, prints=prints, reverse=cut % 2 == 0)


@pytest.mark.parametrize("cut", [22, 23, 24, 25, 26, 29])
@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("effect", [24, 25, 26])
@pytest.mark.parametrize("edit", ["cancel", "shrink", "increase", "reprice"])
def test_edit_cannot_reassign_earlier_print(cut, first, effect, edit):
    other = 882 - first
    sizes = (2, 2) if edit == "increase" else (3, 3)
    # One external lot followed by four eligible lots. An increase
    # effective on the print loses access to that already qualified print.
    if edit == "increase":
        if effect < 25:
            grants = [(other, 2), (first, 2)]
        elif effect == 25:
            grants = [(other, 2)]
        else:
            grants = [(first, 1), (other, 2)]
    elif effect > 25:
        grants = [(first, 2), (other, 2)]
    elif edit == "shrink":
        grants = [(first, 1), (other, 3)]
    else:
        grants = [(other, 3)]
    verify(
        cut,
        [(oid, 25, n) for oid, n in grants],
        first=first,
        sizes=sizes,
        edit=edit,
        effect=effect,
    )


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("cut", [22, 23, 25, 29])
def test_rejected_maker_does_not_burn_shared_print(first, cut):
    # Fee 1.25 exceeds the first seller's one-lot price advantage.
    # The second seller can use both lots profitably at the same fee.
    rows = verify(
        cut,
        [(882 - first, 25, 2)],
        first=first,
        sizes=(2, 2),
        maker=125,
        prints=((25, 3),),
    )
    assert any(
        r["order_id"] == first
        and r["economic_at"] == 25
        and r["reason"] == "pending SELL risk repricing requires deficit-free baselines"
        for r in rows
    )


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("cut", [22, 23, 25, 26, 29, 35])
def test_wallet_holds_across_shared_print(cut, first):
    out = run_hedge(shared(first=first, horizon=cut))
    owner = 0 if first == 401 else 7
    # First wallet sells 1 taker, then 2 maker. Second sells 2 maker
    # and keeps its final lot held until the scheduled cancel.
    if cut < 25:
        totals = {
            owner: (450, 7850),
            7 - owner: (300, 12000) if cut >= 23 else (12300, 0),
        }
        if cut == 22:
            free, held = totals[7]
            totals[7] = (free + 400, held)
    else:
        held = 3925 if cut < 35 else 0
        totals = {owner: (475, 0), 7 - owner: (4475 - held, held)}
    assert balances(out) == totals
