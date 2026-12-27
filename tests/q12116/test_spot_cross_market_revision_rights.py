"""Recorded spot reductions across two markets with one base wallet."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.alpha_portfolio.order_feedback import received_order_reports
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_spot_sell_rights_after_bust import (
    OrderExecutionCommand,
    _native_rows,
    case,
    cumulative,
    orders,
    scheduled,
    simulate,
    wallet,
)


def pair(
    q=7,
    *,
    second=None,
    second_at=16,
    loan=0,
    interest=0,
    accrue=11,
    edits=(),
    sales=(),
    mode="incremental",
    retry=False,
    cut=35,
    reverse=False,
):
    raw = case(q, 0, 0)
    b = raw.order_bundle
    (a,) = b.instruments
    (unit,) = a.maker_fees
    fee = replace(unit, currency=2)
    other = replace(a, symbol=1, quote=2, maker_fees=(fee,), taker_fees=(fee,))
    buy, left, right = b.scheduled_commands
    cmds = [buy, left, replace(right, command=replace(right.command, symbol=1))]
    for i, (at, order, total) in enumerate(edits, 1):
        cmd = (
            OrderExecutionCommand(action="cancel", command_id=20 + i, order_id=order)
            if total == 0
            else OrderExecutionCommand(
                action="amend",
                command_id=20 + i,
                order_id=order,
                revision_id=2,
                price_ticks=100,
                demand_unit="lots",
                demand_count=total,
            )
        )
        cmds.append(scheduled(cmd, 410 + i, at))
    fill, rev = b.recorded_reports
    rows = [fill, rev]
    if second is not None:
        amended = replace(
            rev.operation.replacement,
            available_at=second_at,
            revision=2,
            payload=(0, 1, 0, second),
            price="96",
            fees=((0, second, 700),) if second else (),
        )
        op = replace(
            rev.operation,
            operation_id=24,
            available_at=second_at,
            revision=2,
            replacement=amended,
        )
        rows.append(
            replace(
                rev,
                event_id=304,
                source_id=304,
                report_id=103,
                previous_report_id=101,
                report_revision=2,
                available_at=second_at,
                received_at=second_at + 8,
                operation=op,
                quantity_lots=second,
                price_ticks=96,
            )
        )
    for i, (at, oid, num, base_charge, revision) in enumerate(sales):
        currency = 0 if oid == 11 else 2
        price = 105 if oid == 11 else 121
        charges = ((currency, num, 701),) + (
            ((1, base_charge, 702),) if base_charge else ()
        )
        op = replace(
            fill.operation,
            operation_id=30 + i,
            source_event_id=30 + i,
            correlation_id=oid,
            payload=(0, 1, currency, -num),
            price=str(price),
            fees=charges,
            economic_at=at,
            available_at=at,
        )
        rows.append(
            replace(
                fill,
                event_id=310 + i,
                source_id=310 + i,
                report_id=110 + i,
                fill_id=110 + i,
                order_id=oid,
                order_revision_id=revision,
                price_ticks=price,
                quantity_lots=num,
                operation=op,
                economic_at=at,
                available_at=at,
                received_at=at + 6,
            )
        )
    if mode == "cumulative":
        rows = [cumulative(r, 10, r.quantity_lots) for r in rows]
    if retry:
        rows += [
            replace(r, event_id=340 + i, source_id=340 + i) for i, r in enumerate(rows)
        ]
    ops = []
    if loan:
        ops.append(FinancialOperation(70, 70, "borrow", (0, 1, loan), 0, 0))
    if interest:
        ops.append(
            FinancialOperation(
                71, 71, "accrue_interest", (0, 1, interest), accrue, accrue
            )
        )
    quote, base = raw.currencies

    def prefix(events):
        return tuple(
            e
            for e in (reversed(events) if reverse else events)
            if e.available_at <= cut
        )

    return replace(
        raw,
        as_of=cut,
        currencies=(quote, replace(base, principal_limit=10), quote),
        fx=(*raw.fx, raw.fx[0]),
        opening_balances=(*raw.opening_balances, (0, 2, (50, 0, 0, 0, 0, 0, 0))),
        operations=tuple(o for o in ops if o.available_at <= cut),
        order_bundle=replace(
            b,
            profile=replace(b.profile, report_mode=mode),
            instruments=(a, other),
            scheduled_commands=prefix(cmds),
            recorded_reports=prefix(rows),
            decision_times=tuple(i for i in range(10, 28) if i <= cut),
        ),
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("oid", [11, 12])
@pytest.mark.parametrize("fee", [-1, 0, 1])
@pytest.mark.parametrize("phase", ["sale", "correction"])
@pytest.mark.parametrize("interest", [0, 1])
def test_borrowed_units_cannot_cover_a_peer_reservation(
    mode, oid, fee, phase, interest
):
    qty = 4 if oid == 11 else 3
    required = 7 + max(0, fee) + interest
    late = phase == "correction"

    def request(size):
        return pair(
            required if late else size,
            second=size if late else None,
            loan=2,
            interest=interest,
            mode=mode,
            sales=[(14, oid, qty, fee, 1)],
        )

    match = "invalidate an owned spot reduce-only" if late else "exceeds owned base"
    with pytest.raises(ValueError, match=match) as exc:
        simulate(request(required - 1))
    n = exc.value.quantbt_financial_partial
    assert n.order_execution.correction_count == 1
    assert n.order_execution.original_fill_count == 1 + late
    assert all(
        row["operation_id"] != (24 if late else 30)
        for row in _native_rows(n, "account.cash_postings")
    )
    assert wallet(n) == book(
        required if late else required - 1,
        qty if late else 0,
        oid,
        fee if late else 0,
        7 - qty if late else 7,
        98,
    )
    ok = simulate(request(required))
    assert wallet(ok.native) == book(
        required, qty, oid, fee, 7 - qty, 97 if late else 98
    )


def book(q, num, oid, fee, held, unit):
    return [
        (0, 2000 - unit * q + (104 * num if oid == 11 else 0), 0),
        (1, q + 2 - held - num - fee, held),
        (2, 50 + (120 * num if oid == 12 else 0), 0),
    ]


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("oid", [11, 12])
@pytest.mark.parametrize("interest", [0, 1])
@pytest.mark.parametrize("loan", [0, 1, 2, 4])
def test_amend_must_fully_repair_shared_wallet(mode, oid, interest, loan):
    total = 3 if oid == 11 else 2
    raw = pair(
        5 + interest, loan=loan, interest=interest, mode=mode, edits=[(13, oid, total)]
    )
    out = simulate(raw)
    assert [(o["revision_id"], o["working"]) for o in orders(out)[1:]] == [
        (1, 4),
        (1, 3),
    ]
    assert wallet(out.native)[1] == (1, 5 + interest + loan - 7, 7)


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("edit", [0, 3])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("when", [14, 15, 16])
def test_competing_edit_effect_cannot_overtake_peer_trade(mode, edit, reverse, when):
    # A correction and a full sale lead new commands dispatched at t15.
    # At t14 the prior release is real. At t15 it cannot finance this fill.
    raw = pair(
        7,
        loan=2,
        second=6,
        second_at=15,
        edits=[(when, 11, edit)],
        sales=[(15, 12, 3, 0, 1)],
        mode=mode,
        reverse=reverse,
    )
    if when == 14:
        out = simulate(raw)
        assert wallet(out.native) == book(6, 3, 12, 0, edit, 97)
    else:
        with pytest.raises(ValueError, match="exceeds owned base") as err:
            simulate(raw)
        n = err.value.quantbt_financial_partial
        assert n.order_execution.correction_count == 2
        assert wallet(n) == book(6, 0, 12, 0, 7, 97)


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("loan", [0, 2, 5])
@pytest.mark.parametrize("flip", [False, True])
@pytest.mark.parametrize("interest", [0, 1])
def test_two_shrinks_cannot_club_together_or_reuse_one_unit(mode, loan, flip, interest):
    edits = [(13, 11, 3), (13, 12, 2)]
    if flip:
        edits.reverse()
    for net in (5, 6):
        out = simulate(
            pair(net + interest, loan=loan, interest=interest, edits=edits, mode=mode)
        )
        accepted = net == 6
        assert [(s["working"], s["revision_id"]) for s in orders(out)[1:]] == [
            (4 - accepted, 1 + accepted),
            (3 - accepted, 1 + accepted),
        ]
        held = 7 - 2 * accepted
        assert wallet(out.native) == [
            (0, 2000 - 98 * (net + interest), 0),
            (1, net + interest + loan - held, held),
            (2, 50, 0),
        ]


def collect(options, cuts):
    views = {}
    for index, cut in enumerate(cuts):
        request = FinancialExecutionRequestV1(financial=pair(**options, cut=cut))
        if not index:
            root = request
            owner = NativeFinancialStreamSessionV2(
                root, execution_source="recorded_reports"
            )
        else:
            owner.append(request, expected_generation=index - 1)
        with owner:
            while (v := owner.advance_orders()) is not None:
                money = tuple(
                    v.known_balance_count(0, c, b)
                    for c, b in ((0, 0), (0, 1), (1, 0), (1, 1), (1, 3), (1, 4), (2, 0))
                )
                seen = received_order_reports(v, [10, 11, 12], include_fees=True)
                views[v.received_at] = money, seen
                owner.submit_orders(())
            if cut == cuts[-1]:
                return views, owner.result(finalize=True)
            packet = owner.checkpoint(caller_schema="dual", caller_state=b"r72")
        owner, caller = NativeFinancialStreamSessionV2.restore(
            root,
            packet,
            execution_source="recorded_reports",
            caller_schema="dual",
            expected_sha256=sha256(packet).hexdigest(),
        )
        assert caller == b"r72"


def expected(clock, fee, second_at, cancel):
    # Compute quote debits independently. One seller pays base and
    # the other receives a rebate. Both pay one unit of their own quote.
    quote = (
        2000
        - 1010 * (clock >= 7)
        + 226 * (clock >= 20)
        + 104 * (clock >= 21)
        + 105 * (clock >= second_at + 8)
    )
    bought = 10 * (clock >= 11) - 2 * (clock >= 20) - (clock >= second_at + 8)
    held = 4 * (clock >= 12) + 3 * (clock >= 13) - 2 * (clock >= 19) - 3 * (clock >= 21)
    held -= (2 - max(0, fee)) * (clock >= cancel + 6)
    held -= (1 - max(0, -fee)) * (clock >= cancel + 7)
    return (
        quote,
        1010 * (7 <= clock < 11),
        2 + bought - held - 2 * (clock >= 21),
        held,
        2,
        int(clock >= 17),
        50 + 120 * (clock >= 21),
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("fee", [-1, 1])
@pytest.mark.parametrize("second_at", [14, 15, 16])
@pytest.mark.parametrize("cancel", [15, 17])
def test_partial_fee_rebate_and_two_quote_receipts(mode, fee, second_at, cancel):
    options = dict(
        q=8,
        second=7,
        loan=2,
        interest=1,
        mode=mode,
        second_at=second_at,
        edits=[(13, 11, 3), (13, 12, 2), (cancel, 11, 0), (cancel + 1, 12, 0)],
        sales=[(15, 11, 1, fee, 2), (15, 12, 1, -fee, 2)],
    )
    full, direct = collect(options, (35,))
    cold, out = collect(dict(options, retry=True), (12, 13, 15, 20, 35))
    assert full == cold
    assert sorted(cold) == [6, 7, *range(10, 28)]
    for clock, (balances, seen) in cold.items():
        assert balances == expected(clock, fee, second_at, cancel)
        for oid, total, amend, ack in [(11, 4, 3, cancel + 6), (12, 3, 2, cancel + 7)]:
            rows = seen[oid]
            assert all(r.received_at <= clock for r in rows)
            assert len({r.report_id for r in rows}) == len(rows)
            if clock < oid + 1:
                assert not rows
                continue
            last = rows[-1]
            filled = int(clock >= 21)
            working = 0 if clock >= ack else (amend if clock >= 19 else total) - filled
            assert (last.filled, last.working) == (filled, working)
            if filled:
                (trade,) = (r for r in rows if r.kind == "Filled")
                assert (trade.fill_delta, trade.revision_id) == (1, 2)
                assert dict(trade.fees) == {
                    0 if oid == 11 else 2: 1,
                    1: fee if oid == 11 else -fee,
                }
    for tab in (
        "account.operations",
        "account.cash_postings",
        "account.terminal_balances",
        "account.discrepancies",
    ):
        assert _native_rows(out.native, tab) == _native_rows(direct.native, tab)
    assert wallet(out.native) == [(0, 1425, 0), (1, 7, 0), (2, 170, 0)]
    assert out.nav == direct.nav == 1995


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("credit_first", [False, True])
@pytest.mark.parametrize("loan", [0, 2])
def test_same_tick_rebate_only_finances_the_next_report(
    mode, reverse, credit_first, loan
):
    # First correction to eight, then seven. A base fee on the second
    # market needs the first market's rebate to have already posted.
    sales = [(15, 11, 1, -1, 1), (15, 12, 3, 1, 1)]
    if not credit_first:
        sales.reverse()
    raw = pair(
        8, loan=loan, second=7, second_at=15, mode=mode, sales=sales, reverse=reverse
    )
    if not credit_first:
        with pytest.raises(ValueError, match="exceeds owned base") as err:
            simulate(raw)
        n = err.value.quantbt_financial_partial
        assert wallet(n) == [(0, 1321, 0), (1, loan, 7), (2, 50, 0)]
        assert n.order_execution.original_fill_count == 1
    else:
        out = simulate(raw)
        assert wallet(out.native) == [(0, 1425, 0), (1, loan, 3), (2, 410, 0)]
        assert [(o["filled"], o["working"]) for o in orders(out)[1:]] == [
            (1, 3),
            (3, 0),
        ]
        assert out.nav == 2135
