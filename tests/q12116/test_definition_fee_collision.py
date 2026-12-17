"""Spot definition changes concurrent with a fee revision and pending edits."""

from dataclasses import replace
import pytest
from quantbt.core.order_execution_rules import OrderExecutionDefinition
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place
from tests.q12116.test_fee_schedule_maker_clock import tape
from tests.q12116.test_sibling_fee_priority import trade
from tests.q12116.test_spot_liability_frontier import replay, view
from tests.q12116.test_native_maintenance_price_grid import _simulate


def transition(
    *,
    action="amend",
    effect=9,
    fee_at=8,
    source=11,
    tick=5,
    received=14,
    change=8,
    reset=9,
    price=100,
    late=False,
    opening=306,
):
    raw = tape(budget=opening, changes=((7, fee_at, 1),), prints=())
    b = raw.order_bundle
    rule = OrderExecutionDefinition(
        event_id=201,
        source_id=77,
        source_sequence=0,
        economic_at=6,
        available_at=change,
        received_at=received,
        binding=replace(b.instruments[0], definition_revision=2),
        display_alias="R63",
        price_tick_multiple=tick,
    )
    cmds = list(b.scheduled_commands)
    if action:
        kw = (
            dict(
                revision_id=2,
                demand_unit="quote_fee_inclusive",
                demand_count=405,
                price_ticks=100,
            )
            if action == "amend"
            else {}
        )
        cmds.append(place(13, 6, action=action, order_id=10, **kw))
    cmds.extend(
        [
            place(14, 10, price=price, lots=1, post_only=True),
            place(15, 10, price=100, lots=1, post_only=True),
        ]
    )
    rows = list(b.liquidity_bundle.events)
    if late:
        rows.append(replace(trade(3, change, 3), economic_at=7))
    seq = len(rows) + 1
    rows.append(
        book_event(seq, reset, epoch=2, reset=True, levels=((1, 100, 1), (-1, 105, 4)))
    )
    rows.extend(
        [
            replace(trade(seq + 1, 11, 2), epoch=2, economic_at=source),
            replace(trade(seq + 2, 13, 3), epoch=2),
        ]
    )
    return replace(
        raw,
        order_bundle=replace(
            b,
            profile=replace(
                b.profile, cancel_latency_ns=effect - 6, amend_latency_ns=effect - 6
            ),
            definition_events=(rule,),
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(rows)),
        ),
    )


def timed_book(kind, observed, *, tif=None, follow=False, update=None, alias=False):
    raw = transition(tick=5 if kind == "tick" else 1)
    b = raw.order_bundle
    (rule,) = b.definition_events
    rule = replace(
        rule,
        economic_at=7,
        binding=replace(
            rule.binding,
            upper_price_ticks=200 if kind == "band" else rule.binding.upper_price_ticks,
        ),
    )
    rules = [rule]
    if alias:
        rules.append(
            replace(
                rule,
                event_id=202,
                source_sequence=1,
                economic_at=8,
                available_at=9,
                received_at=15,
                binding=replace(rule.binding, definition_revision=3),
                display_alias="R63b",
            )
        )
    rows = list(b.liquidity_bundle.events)[:3]
    if update is None:
        rows[2] = replace(rows[2], economic_at=observed)
    else:
        rows.append(
            replace(
                book_event(
                    4, 10, kind=update, epoch=2, previous=3, levels=((-1, 105, 4),)
                ),
                economic_at=observed,
            )
        )
    cmds = b.scheduled_commands
    if tif:
        cmds = (*cmds[:2], place(17, 11, price=105, lots=1, tif=tif))
    else:
        rows.append(replace(trade(len(rows) + 1, 11, 3), epoch=2))
    if follow:
        rows.append(
            book_event(
                len(rows) + 1,
                12,
                epoch=3,
                reset=True,
                levels=((1, 100, 1), (-1, 105, 4)),
            )
        )
        if tif:
            cmds = (*cmds, place(18, 13, price=105, lots=1, tif=tif))
        else:
            rows.append(replace(trade(len(rows) + 1, 13, 3), epoch=3))
    return replace(
        raw,
        order_bundle=replace(
            b,
            definition_events=tuple(rules),
            scheduled_commands=cmds,
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(rows)),
        ),
    )


@pytest.mark.parametrize("kind", ["tick", "band", "alias"])
@pytest.mark.parametrize("observed", [6, 7, 8])
@pytest.mark.parametrize("tif", [None, "ioc", "fok"])
@pytest.mark.parametrize("cut", [7, 8, 9, 11, 13])
@pytest.mark.parametrize("follow", [False, True])
def test_only_new_grid_depth_restores_authority(kind, observed, tif, cut, follow):
    raw = timed_book(kind, observed, tif=tif, follow=follow)
    out = replay(raw, cut)
    ready = kind == "alias" or observed >= 7
    expected = [(10, 100, 1)]
    held = 0
    if tif:
        if ready:
            expected.append((17, 105, 1))
        if follow:
            expected.append((18, 105, 1))
    elif ready or follow:
        expected.extend([(14, 100, 1), (15, 100, 1)])
        at = 11 if ready else 13
        assert [r["economic_at"] for r in reports(out) if r["fill_delta_lots"]] == [
            5,
            at,
            at,
        ]
    else:
        held = 202
    reconcile(out, expected, held)


def reconcile(out, expected, held=0, fee=1):
    assert fills(out) == expected
    cost = sum(px * n for _, px, n in expected)
    fees = [3] + [fee] * (len(expected) - 1)
    n = sum(n for _, _, n in expected)
    cash = 600 - cost - sum(fees)
    assert out.native.order_execution.report_fee_counts.tolist() == fees
    assert out.native.order_execution.fee_volume_counts.tolist() == [cost]
    assert balances(out)[0, 0] == (cash - held, held, 0, 0, 0, 0, 0)
    assert balances(out)[0, 1] == (n, 0, 0, 0, 0, 0, 0)
    assert out.nav == cash + 100 * n


@pytest.mark.parametrize("update", [None, "snapshot", "absolute", "delta"])
@pytest.mark.parametrize("observed", [6, 7, 8])
@pytest.mark.parametrize("cut", [8, 9, 10, 11, 13])
@pytest.mark.parametrize("alias", [True, False])
def test_alias_preserves_last_real_change_and_stale_update_cannot_restore_size(
    update, observed, cut, alias
):
    out = replay(
        timed_book(
            "tick", observed, tif="fok", update=update, alias=alias, follow=True
        ),
        cut,
    )
    expected = [(10, 100, 1)]
    if observed >= 7:
        expected.append((17, 105, 1))
    reconcile(out, [*expected, (18, 105, 1)])


@pytest.mark.parametrize(
    "action,effect",
    [
        ("amend", 7),
        ("amend", 8),
        ("amend", 9),
        ("cancel", 7),
        ("cancel", 8),
        ("cancel", 9),
    ],
)
@pytest.mark.parametrize("received", [8, 14])
@pytest.mark.parametrize("opening", [204, 306])
@pytest.mark.parametrize("cut", [5, 7, 8, 9, 10, 11])
def test_definition_cancels_only_unfilled_remainder(
    action, effect, received, opening, cut
):
    raw = transition(
        action=action, effect=effect, received=received, opening=opening, late=True
    )
    out = replay(raw, cut)
    reconcile(out, [(10, 100, 1), (14, 100, 1), (15, 100, 1)])
    old = next(r for r in orders(out) if r["order_id"] == 10)
    edited = action == "amend" and effect == 7
    assert old["filled"] == 103 and old["actual_fill_lots"] == 1
    assert old["revision_id"] == 1 + int(edited)
    assert old["terminal_remainder"] == (405 if edited else opening) - 103
    assert old["working"] == 0 and old["reservation_id"] is None
    history = [r for r in reports(out) if r["order_id"] == 10]
    cancelled = [
        (r["economic_at"], r["received_at"])
        for r in history
        if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"
    ]
    # Model feedback takes four ticks, even if the definition arrives earlier.
    assert cancelled == (
        [] if action == "cancel" and effect == 7 else [(8, max(received, 8 + 4))]
    )
    assert [
        r["economic_at"] for r in history if r["reason"] == "ORDER_ALREADY_TERMINAL"
    ] == ([effect] if action == "amend" and effect >= 8 else [])
    # The edit receipt cannot backdate the client fill or change its fee.
    assert [
        (r["economic_at"], r["received_at"]) for r in history if r["fill_delta_lots"]
    ] == [(5, 9)]
    if cut == 8:
        prefix = _simulate(view(raw, cut))
        reconcile(prefix, [(10, 100, 1)])


@pytest.mark.parametrize("source", [9, 10, 11])
@pytest.mark.parametrize("price", [100, 101])
@pytest.mark.parametrize("fee_at", [7, 8, 10, 12])
@pytest.mark.parametrize("cut", [7, 8, 10, 11, 14])
def test_order_grid_and_fee_use_separate_clocks_before_and_after_ack(
    source, price, fee_at, cut
):
    raw = transition(price=price, source=source, fee_at=fee_at)
    out = replay(raw, cut)
    first = 11 if source >= 10 else 13
    ids = [14, 15] if price == 100 else [15]
    times = [first, 13][: len(ids)]
    rows = [r for r in reports(out) if r["fill_delta_lots"]]
    assert [(r["order_id"], r["economic_at"], r["received_at"]) for r in rows] == [
        (10, 5, 9),
        *((i, t, t + 4) for i, t in zip(ids, times, strict=True)),
    ]
    assert [
        r["reason"] for r in reports(out) if r["order_id"] == 14 and r["reason"]
    ] == ([] if price == 100 else ["PRICE_TICK_GRID"])
    fees = [3] + [1 if t >= fee_at else 3 for t in times]
    n = len(fees)
    assert out.native.order_execution.report_fee_counts.tolist() == fees
    assert out.native.order_execution.fee_volume_counts.tolist() == [100 * n]
    assert balances(out)[0, 0][:2] == (600 - 100 * n - sum(fees), 0)
    assert balances(out)[0, 1][:2] == (n, 0)
    assert out.nav == 600 - sum(fees)


@pytest.mark.parametrize("first", [True, False])
@pytest.mark.parametrize("observed", [6, 7, 8])
@pytest.mark.parametrize("cut", [7, 8, 9, 10, 11])
def test_first_snapshot_and_exact_retry_cannot_change_rule_cutoff(first, observed, cut):
    raw = timed_book("tick", observed, tif="fok")
    b = raw.order_bundle
    rows = b.liquidity_bundle.events
    if first:
        # The first observation after a definition has no older book to invalidate.
        rows = (replace(rows[-1], reset=False),)
        cmds = b.scheduled_commands[-1:]
    else:
        # A repeated sequence cannot renew old depth or invalidate good depth.
        rows = (
            *rows,
            replace(
                rows[-1],
                event_id=30,
                source_sequence=4,
                available_at=10,
                received_at=10,
                economic_at=6,
            ),
        )
        cmds = b.scheduled_commands
    raw = replace(
        raw,
        order_bundle=replace(
            b,
            scheduled_commands=cmds,
            liquidity_bundle=replace(b.liquidity_bundle, events=rows),
        ),
    )
    out = replay(raw, cut)
    valid = int(observed >= 7)
    old = int(not first)
    assert fills(out) == [(10, 100, 1)] * old + [(17, 105, 1)] * valid
    assert balances(out)[0, 0][:2] == (600 - 103 * old - 106 * valid, 0)
    if old + valid:
        assert balances(out)[0, 1][:2] == (old + valid, 0)
    else:
        # No opening base and no fill means no base entry in the sparse journal.
        assert (0, 1) not in balances(out)
    assert out.nav == 600 - 3 * old - 6 * valid
