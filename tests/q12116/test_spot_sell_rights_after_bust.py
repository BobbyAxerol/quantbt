"""A purchase correction can strand a spot hold, never finance a second sale."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import orders
from tests.orders_q12108.test_public_recorded_reports import scheduled
from tests.q12116.test_recorded_cumulative_working_correction import cumulative
from tests.q12116.test_recorded_spot_reduce_integrity import _native_rows
from tests.q12116.test_recorded_working_quantity_native import make_request, simulate


def case(q, fee=0, lots=2):
    base = make_request(2000, 10, q, q)
    b = base.order_bundle
    (buy,) = b.scheduled_commands
    fill, rev = b.recorded_reports
    fill = replace(
        fill,
        quantity_lots=10,
        operation=replace(fill.operation, payload=(0, 1, 0, 10), fees=((0, 10, 700),)),
    )
    sell = replace(
        buy.command,
        side=-1,
        reduce_only=True,
        order_id=11,
        task_id=11,
        command_id=11,
        demand_count=4,
    )
    commands = (
        buy,
        scheduled(sell, 402, 6),
        scheduled(
            replace(sell, order_id=12, task_id=12, command_id=12, demand_count=3),
            403,
            7,
        ),
    )
    if lots:
        op = replace(
            fill.operation,
            operation_id=23,
            source_event_id=23,
            correlation_id=11,
            payload=(0, 1, 0, -lots),
            price="105",
            fees=((1, fee, 701),) if fee else (),
            economic_at=8,
            available_at=8,
        )
        first = replace(
            fill,
            event_id=303,
            source_id=303,
            report_id=102,
            fill_id=102,
            order_id=11,
            price_ticks=105,
            quantity_lots=lots,
            operation=op,
            economic_at=8,
            available_at=8,
            received_at=14,
        )
    rev = replace(
        rev,
        available_at=12,
        received_at=20,
        operation=replace(
            rev.operation,
            available_at=12,
            replacement=replace(rev.operation.replacement, available_at=12),
        ),
    )
    return replace(
        base,
        as_of=30,
        order_bundle=replace(
            b,
            scheduled_commands=commands,
            recorded_reports=(fill, first, rev) if lots else (fill, rev),
        ),
        carry_bundle=CarryBundle(()),
    )


def wallet(n):
    return [
        (r["currency"], r["available"], r["reserved"])
        for r in _native_rows(n, "account.terminal_balances")
    ]


def path(
    q,
    fee=0,
    lots=2,
    change=None,
    when=13,
    peer=0,
    extra=0,
    mode="incremental",
    retry=False,
    cut=30,
):
    raw = case(q, fee, lots)
    b = raw.order_bundle
    cmds = list(b.scheduled_commands)
    if change is not None:
        act = (
            OrderExecutionCommand(action="cancel", command_id=13, order_id=11)
            if not change
            else OrderExecutionCommand(
                action="amend",
                command_id=13,
                order_id=11,
                revision_id=2,
                demand_unit="lots",
                demand_count=change,
                price_ticks=100,
            )
        )
        cmds.append(scheduled(act, 404, when))
    rows = list(b.recorded_reports)
    if peer:
        op = replace(
            rows[0].operation,
            operation_id=24,
            source_event_id=24,
            correlation_id=12,
            payload=(0, 1, 0, -peer),
            price="101",
            fees=((1, extra, 702),) if extra else (),
            economic_at=15,
            available_at=15,
        )
        rows.append(
            replace(
                rows[0],
                event_id=304,
                source_id=304,
                report_id=103,
                fill_id=103,
                order_id=12,
                price_ticks=101,
                quantity_lots=peer,
                operation=op,
                economic_at=15,
                available_at=15,
                received_at=23,
            )
        )
    if mode == "cumulative":
        rows = [
            cumulative(r, {10: 10, 11: 4, 12: 3}[r.order_id], r.quantity_lots)
            for r in rows
        ]
    if retry:
        rows.extend(
            replace(r, event_id=320 + i, source_id=320 + i)
            for i, r in enumerate(tuple(rows))
        )
    return replace(
        raw,
        as_of=cut,
        order_bundle=replace(
            b,
            profile=replace(b.profile, report_mode=mode),
            scheduled_commands=tuple(s for s in cmds if s.available_at <= cut),
            recorded_reports=tuple(r for r in rows if r.available_at <= cut),
            decision_times=tuple(i for i in range(4, 26) if i <= cut),
        ),
    )


def stream(steps=(7, 11, 12, 13, 15, 20, 30), **kw):
    owner = None
    views = {}
    for ix, cut in enumerate(steps):
        req = FinancialExecutionRequestV1(financial=path(**kw, cut=cut))
        if owner is None:
            root = req
            owner = NativeFinancialStreamSessionV2(
                root, execution_source="recorded_reports"
            )
        else:
            owner.append(req, expected_generation=ix - 1)
        with owner:
            while (view := owner.advance_orders()) is not None:
                views[view.received_at] = tuple(
                    view.known_balance_count(0, c, b) for c in (0, 1) for b in (0, 1)
                )
                owner.submit_orders(())
            if cut == 30:
                return views, owner.result(finalize=True)
            packet = owner.checkpoint(caller_schema="spot71", caller_state=b"R71")
        owner, caller = NativeFinancialStreamSessionV2.restore(
            root,
            packet,
            execution_source="recorded_reports",
            caller_schema="spot71",
            expected_sha256=sha256(packet).hexdigest(),
        )
        assert caller == b"R71"


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize(
    "q,change", [(6, 3), (6, 2), (5, 2), (4, 1), (5, 3), (6, 5), (3, 1), (2, 0)]
)
def test_repair_requires_own_hold_and_full_new_cover(mode, q, change):
    out = simulate(path(q, lots=0, change=change, mode=mode, retry=True))
    _, a, b = orders(out)
    accepted = 0 < change <= q - 3
    expected = change if accepted else 4 if change else 0
    assert (a["revision_id"], a["working"]) == (1 + accepted, expected)
    assert (b["revision_id"], b["working"]) == (1, 3)
    assert wallet(out.native) == [
        (0, 2000 - 98 * q, 0),
        (1, q - 3 - expected, 3 + expected),
    ]
    assert any(
        r["kind"] == "CurrencyShortfall" and r["currency"] == 1
        for r in _native_rows(out.native, "account.discrepancies")
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("lots,fee", [(1, 1), (2, 0), (2, -1), (2, 2), (4, -1), (4, 1)])
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_historical_seller_cannot_borrow_from_peer_or_rebate(mode, lots, fee, delta):
    # At commit the first seller has a four-unit hold. An earlier rebate
    # does not exist yet. Only a gross debit beyond four needs free base.
    q = 7 + max(0, lots + max(fee, 0) - 4) + delta
    raw = path(q, fee, lots, mode=mode, retry=True)
    if delta < 0:
        with pytest.raises(
            ValueError, match="invalidate an owned spot reduce-only execution"
        ) as err:
            simulate(raw)
        n = err.value.quantbt_financial_partial
        assert n.order_execution.correction_count == 0
        for key in ("account.operations", "account.cash_postings"):
            assert all(row["operation_id"] != 22 for row in _native_rows(n, key))
        quote = 990
        q = 10
    else:
        n = simulate(raw).native
        assert n.order_execution.correction_count == 1
        quote = 2000 - 98 * q
    assert n.order_execution.original_fill_count == 2
    remaining = max(0, 4 - lots - max(0, fee))
    assert wallet(n) == [
        (0, quote + 105 * lots, 0),
        (1, q - lots - fee - remaining - 3, remaining + 3),
    ]


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize(
    "q,change,extra,backed",
    [
        (6, None, 0, False),
        (6, 3, 0, True),
        (6, 3, 1, False),
        (6, 2, 1, True),
        (6, 3, -1, True),
        (5, 3, -1, False),
        (4, 0, 1, True),
        (3, 0, 1, False),
        (3, 0, 0, True),
        (2, 0, -1, False),
    ],
)
def test_next_seller_checks_own_token_plus_free_before_rebate(
    mode, q, change, extra, backed
):
    raw = path(q, lots=0, change=change, peer=3, extra=extra, mode=mode, retry=True)
    hold = change if change is not None and (not change or change <= q - 3) else 4
    if backed:
        n = simulate(raw).native
        assert wallet(n) == [
            (0, 2000 - 98 * q + 303, 0),
            (1, q - hold - 3 - extra, hold),
        ]
    else:
        with pytest.raises(
            ValueError, match="exceeds owned base and its reservation"
        ) as err:
            simulate(raw)
        n = err.value.quantbt_financial_partial
        assert wallet(n) == [(0, 2000 - 98 * q, 0), (1, q - hold - 3, hold + 3)]
        assert all(
            row["operation_id"] != 24
            for row in _native_rows(n, "account.cash_postings")
        )
    assert n.order_execution.original_fill_count == 1 + backed
    assert n.order_execution.correction_count == 1


def known(clock, q, lots, fee, change, extra):
    # Independent double-entry changes in receipt order. Correction
    # publishes after the edit, although it takes effect before that edit.
    used = lots + max(fee, 0)
    left = 4 - used
    released = left - (change - lots if change else 0) if change is not None else 0
    deltas = [
        (7, -1010, 1010, 0, 0),
        (11, 0, -1010, 10, 0),
        (12, 0, 0, -4, 4),
        (13, 0, 0, -3, 3),
        (14, 105 * lots, 0, max(0, -fee), -used),
        (19, 0, 0, released, -released),
        (20, 1010 - 98 * q, 0, q - 10, 0),
        (23, 303, 0, -extra, -3),
    ]
    return tuple(
        opening + sum(row[i] for row in deltas if row[0] <= clock)
        for i, opening in enumerate((2000, 0, 0, 0), 1)
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize(
    "q,lots,fee,change,extra",
    [
        (6, 0, 0, 3, 0),
        (6, 0, 0, 2, 1),
        (4, 0, 0, 0, -1),
        (7, 2, 1, 3, 0),
        (7, 2, -1, None, 1),
        (7, 2, 0, 0, 1),
        (8, 1, 1, None, -1),
    ],
)
def test_signed_receipt_deltas_survive_retries_and_cold_restore(
    mode, q, lots, fee, change, extra
):
    params = dict(
        q=q, lots=lots, fee=fee, change=change, peer=3, extra=extra, mode=mode
    )
    plain_views, clean = stream((30,), **params)
    full_views, direct = stream((30,), **params, retry=True)
    views, cold = stream(**params, retry=True)
    assert views == full_views == plain_views
    assert views == {t: known(t, q, lots, fee, change, extra) for t in range(4, 26)}
    assert orders(cold) == orders(direct)
    # Additional transport attempts can move the absolute event ordinal.
    # With an identical tape even the ordinal must survive restore.
    for plain, repeated in zip(orders(clean), orders(direct), strict=True):
        plain.pop("terminal_economic_ordinal")
        repeated.pop("terminal_economic_ordinal")
        assert plain == repeated
    for table in (
        "account.operations",
        "account.cash_postings",
        "account.terminal_balances",
        "account.discrepancies",
    ):
        assert _native_rows(cold.native, table) == _native_rows(direct.native, table)
        assert _native_rows(clean.native, table) == _native_rows(direct.native, table)
    cash, locked, free, held = views[25]
    assert wallet(cold.native) == [(0, cash, locked), (1, free, held)]
    assert (
        cash == 2000 - 98 * q + 105 * lots + 303
        and free + held == q - lots - fee - 3 - extra
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize(
    "q,change,accepted", [(8, 3, True), (7, 3, False), (6, 2, True), (5, 2, False)]
)
def test_repair_prices_the_entire_base_fee_not_just_principal(
    mode, q, change, accepted
):
    # Two base units per sold lot. Four and one lots lock 8 + 2 base.
    raw = path(q, lots=0, change=change, mode=mode)
    bundle = raw.order_bundle
    buy, seller, peer, edit = bundle.scheduled_commands
    peer = replace(peer, command=replace(peer.command, demand_count=1))
    (instrument,) = bundle.instruments
    fee = replace(instrument.maker_fees[0], currency=1)
    instrument = replace(instrument, maker_fees=(fee,), taker_fees=(fee,))
    out = simulate(
        replace(
            raw,
            order_bundle=replace(
                bundle,
                scheduled_commands=(buy, seller, peer, edit),
                instruments=(instrument,),
            ),
        )
    )
    _, first, other = orders(out)
    expected = change if accepted else 4
    assert (first["revision_id"], first["working"], other["working"]) == (
        1 + accepted,
        expected,
        1,
    )
    required = 2 * (expected + 1)
    assert wallet(out.native) == [(0, 2000 - 98 * q, 0), (1, q - required, required)]


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel_at", [9, 13])
@pytest.mark.parametrize("q", [7, 8])
def test_cancel_cannot_backdate_inventory_or_net_a_simultaneous_rebate(
    mode, cancel_at, q
):
    # A four-lot sale pays one base unit and earns one unit from a
    # different fee source. Gross five plus peer's three must fit at t8.
    raw = path(q, lots=4, mode=mode)
    b = raw.order_bundle
    buy, sell, change = b.recorded_reports
    sell = replace(
        sell, operation=replace(sell.operation, fees=((1, -1, 705), (1, 1, 706)))
    )
    cancel = scheduled(
        OrderExecutionCommand(action="cancel", command_id=14, order_id=12),
        405,
        cancel_at,
    )
    raw = replace(
        raw,
        order_bundle=replace(
            b,
            scheduled_commands=(*b.scheduled_commands, cancel),
            recorded_reports=(buy, sell, change),
        ),
    )
    if q == 7:
        with pytest.raises(
            ValueError, match="invalidate an owned spot reduce-only execution"
        ) as err:
            simulate(raw)
        n = err.value.quantbt_financial_partial
        held = 3 if cancel_at > 12 else 0
        assert wallet(n) == [(0, 1410, 0), (1, 6 - held, held)]
        assert n.order_execution.correction_count == 0
    else:
        out = simulate(raw)
        assert wallet(out.native) == [(0, 1636, 0), (1, 4, 0)]
        assert orders(out)[2]["working"] == 0
