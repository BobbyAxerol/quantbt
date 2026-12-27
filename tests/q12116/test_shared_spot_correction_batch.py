"""Three orders, two markets, one physical correction and three wallets."""

from dataclasses import replace
from hashlib import sha256
from itertools import permutations

import pytest

from quantbt.alpha_portfolio.order_feedback import received_order_reports
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_recorded_correction_batch import (
    correction_leg,
    make_batch,
    spot_state,
)
from tests.q12116.test_spot_cross_market_revision_rights import (
    orders,
    pair,
    simulate,
    wallet,
)


def audit_rows(native, section):
    rows = []
    while True:
        page = native.financial_audit_page_v1(section, len(rows), 32, 4096)
        rows.extend(page["rows"])
        if page["next_start"] is None:
            assert len(rows) == page["total_rows"]
            return rows
        assert page["rows"] and page["next_start"] == len(rows)


def scenario(
    q=9,
    a=1,
    b=1,
    fee=0,
    interest=1,
    perm=(0, 1, 2),
    retry=False,
    cut=40,
    late=None,
    edits=(),
):
    raw = pair(
        8,
        loan=2,
        interest=interest,
        accrue=11,
        mode="cumulative",
        sales=[(14, 11, 2, 0, 1), (15, 12, 2, 0, 1)],
        cut=cut,
        edits=edits,
    )
    bund = raw.order_bundle
    # Keep the original three fills, replacing the single revision with the batch.
    buy, _, left, right = bund.recorded_reports

    def leg(src, num, op, price, quote, charge=0):
        sign = 1 if op == 1200 else -1
        fees = (((quote, num, 700 if sign == 1 else 701),) if num else ()) + (
            ((1, charge, 702),) if charge else ()
        )
        return correction_leg(
            src,
            operation_id=op,
            updated_quantity=num,
            through_quantity=num,
            price=str(price),
            fees=fees,
            payload=(0, 1, quote, sign * num),
        )

    legs = (
        leg(buy, q, 1200, 97, 0),
        leg(left, a, 1201, 107, 0, fee),
        leg(right, b, 1202, 124, 2, -fee),
    )
    batch = make_batch(tuple(legs[i] for i in perm), received=29)
    rows = [
        replace(r, received_at=32) if r.order_id == late else r
        for r in (buy, left, right)
    ]
    rows.append(batch)
    if retry:
        rows.append(replace(batch, event_id=31, source_id=231))
    return replace(
        raw,
        as_of=cut,
        order_bundle=replace(
            bund,
            recorded_reports=tuple(r for r in rows if r.available_at <= cut),
            decision_times=tuple(t for t in range(10, 36) if t <= cut),
        ),
    )


def collect(options, cuts):
    views = []
    for index, cut in enumerate(cuts):
        request = FinancialExecutionRequestV1(financial=scenario(**options, cut=cut))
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
                views.append((v.received_at, money, seen))
                owner.submit_orders(())
            if cut == cuts[-1]:
                return views, owner.result(finalize=True)
            packet = owner.checkpoint(caller_schema="dual", caller_state=b"r73")
        owner, caller = NativeFinancialStreamSessionV2.restore(
            root,
            packet,
            execution_source="recorded_reports",
            caller_schema="dual",
            expected_sha256=sha256(packet).hexdigest(),
        )
        assert caller == b"r73"


def forged(raw, index, resources):
    b = raw.order_bundle
    rows = list(b.recorded_reports)

    def inject(op):
        return replace(
            op,
            replacement=replace(
                op.replacement, reservation_id=123, resources=resources
            ),
        )

    if index is None:
        rows[1] = replace(rows[1], operation=inject(rows[1].operation))
    else:
        batch = rows[-1]
        legs = list(batch.legs)
        (m,) = legs[index].members
        legs[index] = replace(
            legs[index], members=(replace(m, operation=inject(m.operation)),)
        )
        rows[-1] = replace(batch, legs=tuple(legs))
    return replace(raw, order_bundle=replace(b, recorded_reports=tuple(rows)))


@pytest.mark.parametrize("resources", [(), ((1, 77),)])
@pytest.mark.parametrize("index", [0, 1, 2, None])
def test_source_cannot_assign_native_hold_in_replacement(index, resources):
    raw = pair(8, mode="cumulative") if index is None else scenario()
    with pytest.raises(ValueError, match="reservation") as exc:
        simulate(forged(raw, index, resources))
    n = exc.value.quantbt_financial_partial
    assert n.order_execution.correction_count == 0
    assert not any(
        row["kind"] == "Correction" for row in audit_rows(n, "account.operations")
    )
    if index is not None:
        original_prefix(n)


PERMS = tuple(permutations(range(3)))


def original_prefix(n, interest=1):
    assert n.order_execution.original_fill_count == 3
    assert n.order_execution.correction_count == 0
    assert spot_state(n) == (
        {
            (0, 0): (1198, 0, 0, 0, 0),
            (0, 1): (5, 3, 2, interest, 0),
            (0, 2): (290, 0, 0, 0, 0),
        },
        {(0, 11): 2, (0, 12): 1},
    )
    assert list(n.order_execution.report_fee_counts) == [10, 2, 2]
    for page in ("account.operations", "account.cash_postings"):
        assert all(
            r["operation_id"] not in (1200, 1201, 1202) for r in audit_rows(n, page)
        )


def verify_book(out, q, a, b, interest):
    # Work in integer units. Each market charges one quote per lot.
    # Opposite base fees cancel only after both trades have actually posted.
    left = 2000 - 98 * q + 106 * a
    right = 50 + 123 * b
    held = 7 - a - b
    base = 2 + q - a - b
    n = out.native
    assert spot_state(n) == (
        {
            (0, 0): (left, 0, 0, 0, 0),
            (0, 1): (base - held, held, 2, interest, 0),
            (0, 2): (right, 0, 0, 0, 0),
        },
        {(0, k): v for k, v in [(11, 4 - a), (12, 3 - b)] if v},
    )
    assert out.nav == left + right + 100 * (base - 2 - interest)
    assert [(r["order_id"], r["filled"], r["working"]) for r in orders(out)] == [
        (10, q, 0),
        (11, a, 4 - a),
        (12, b, 3 - b),
    ]
    assert (
        n.order_execution.original_fill_count,
        n.order_execution.correction_count,
    ) == (3, 3)
    corrections = [
        r for r in audit_rows(n, "account.operations") if r["kind"] == "Correction"
    ]
    assert [
        (r["operation_id"], r["target"], r["economic_at"], r["available_at"])
        for r in corrections
    ] == [(1200, 21, 5, 20), (1201, 30, 14, 20), (1202, 31, 15, 20)]
    links = audit_rows(n, "carry.execution_links")
    assert sorted(
        (r["order_id"], r["operation_id"])
        for r in links
        if r["operation_id"] in (1200, 1201, 1202)
    ) == [(10, 1200), (11, 1201), (12, 1202)]


@pytest.mark.parametrize("perm", PERMS)
@pytest.mark.parametrize("interest", [0, 1])
@pytest.mark.parametrize(
    "a,b,fee,extra",
    [
        (1, 1, 0, 0),
        (0, 0, 0, 0),
        (0, 3, -1, 0),
        (3, 0, 1, 0),
        (4, 3, -1, 0),
        (4, 3, 1, 1),
        (4, 0, 1, 1),
        (3, 2, 1, 0),
    ],
)
def test_exact_inventory_frontier(perm, interest, a, b, fee, extra):
    # The first sale cannot use a later rebate to complete its fourth lot.
    q = 7 + interest + extra
    args = dict(a=a, b=b, fee=fee, perm=perm, interest=interest, retry=True)
    verify_book(simulate(scenario(q=q, **args)), q, a, b, interest)
    with pytest.raises(
        ValueError, match="owned working spot|owned spot reduce-only"
    ) as exc:
        simulate(scenario(q=q - 1, **args))
    n = exc.value.quantbt_financial_partial
    original_prefix(n, interest)


@pytest.mark.parametrize("index", [0, 1, 2])
@pytest.mark.parametrize(
    "defect",
    [
        "frontier",
        "duplicate",
        "quote",
        "limit",
        "source",
        "sign",
        "outer_fee",
        "clock",
        "target",
    ],
)
def test_bad_member_does_not_post_siblings(index, defect):
    raw = scenario()
    bund = raw.order_bundle
    *prefix, batch = bund.recorded_reports
    legs = list(batch.legs)
    leg = legs[index]
    (m,) = leg.members
    op = m.operation
    r = op.replacement
    if defect == "frontier":
        leg = replace(leg, through_quantity_lots=leg.through_quantity_lots + 1)
    elif defect == "duplicate":
        op = replace(op, operation_id=1200 + (index + 1) % 3)
    elif defect == "quote":
        r = replace(r, payload=(*r.payload[:2], 2 - r.payload[2], r.payload[-1]))
    elif defect == "sign":
        r = replace(r, payload=(*r.payload[:3], -r.payload[-1]))
    elif defect == "clock":
        r = replace(r, economic_at=r.economic_at - 1)
    elif defect == "source":
        r = replace(r, source_event_id=99)
    elif defect == "limit":
        r = replace(r, price="101" if not index else "99")
    elif defect == "outer_fee":
        op = replace(op, fees=((1, 17, 771),))
    elif defect == "target":
        r = replace(r, operation_id=99)
    legs[index] = replace(
        leg, members=(replace(m, operation=replace(op, replacement=r)),)
    )
    request = replace(
        raw,
        order_bundle=replace(
            bund, recorded_reports=(*prefix, replace(batch, legs=tuple(legs)))
        ),
    )
    with pytest.raises(ValueError, match="failed_operation=Some\\(30\\)") as exc:
        simulate(request)
    original_prefix(exc.value.quantbt_financial_partial)


def check_receipts(clock, money, seen, late, fee):
    # These are signed receipt deltas. A delayed original may still be absent
    # when the correction is known. Never treat a partial view as a physical hold.
    buy, left, right = (
        clock >= (32 if late == oid else at)
        for oid, at in [(10, 11), (11, 20), (12, 21)]
    )
    # Busting one bought lot and one on each sale returns one net base lot.
    revised = clock >= 29
    held = 4 * (clock >= 12) + 3 * (clock >= 13) - 2 * left - 2 * right + 2 * revised
    assert money == (
        2000 - 1010 * (clock >= 7) + 208 * left + 26 * revised,
        1010 * ((clock >= 7) - buy),
        2 + 10 * buy - 2 * left - 2 * right + revised - held,
        held,
        2,
        int(clock >= 17),
        50 + 240 * right - 117 * revised,
    )
    for oid, visible, qty, remaining, delta in [
        (10, buy, 9, 0, {0: -1}),
        (11, left, 1, 3, {0: -1, 1: fee}),
        (12, right, 1, 2, {2: -1, 1: -fee}),
    ]:
        rows = seen[oid]
        assert all(r.received_at <= clock for r in rows)
        assert sum(r.kind == "Filled" for r in rows) == int(visible)
        changes = [r for r in rows if r.kind == "Corrected"]
        assert len(changes) == int(revised)
        if changes:
            (change,) = changes
            assert change.received_at == 29
            assert (change.filled, change.working) == (
                (qty, remaining) if visible else (None, None)
            )
            assert dict(change.fees) == delta


@pytest.mark.parametrize("late", [None, 10, 11, 12])
@pytest.mark.parametrize("perm", PERMS)
def test_receipt_inversion_across_cold_group_boundaries(late, perm):
    fee = 1 if perm[0] < perm[1] else -1
    options = dict(perm=perm, late=late, fee=fee)
    warm, direct = collect(options, (40,))
    cold, restored = collect(dict(options, retry=True), (19, 20, 28, 29, 31, 32, 40))
    assert warm == cold
    # The three reports and the scheduled decision all call back at t29.
    # Each callback must see all three corrections and the same money once.
    clocks = [clock for clock, _, _ in cold]
    assert sorted(set(clocks)) == [6, 7, *range(10, 36)]
    assert clocks.count(29) == 4
    for clock, money, seen in cold:
        check_receipts(clock, money, seen, late, fee)
    for page in (
        "account.operations",
        "account.cash_postings",
        "account.terminal_balances",
        "account.discrepancies",
    ):
        assert audit_rows(direct.native, page) == audit_rows(restored.native, page)
    verify_book(restored, 9, 1, 1, 1)


@pytest.mark.parametrize("index", range(3))
@pytest.mark.parametrize("perm", PERMS)
def test_conflicting_resend_preserves_one_whole_batch(index, perm):
    raw = scenario(perm=perm, retry=True)
    b = raw.order_bundle
    *prefix, retry = b.recorded_reports
    legs = list(retry.legs)
    (m,) = legs[index].members
    op = m.operation
    fact = replace(op.replacement, fees=())
    legs[index] = replace(
        legs[index], members=(replace(m, operation=replace(op, replacement=fact)),)
    )
    with pytest.raises(ValueError, match="DuplicateConflict") as exc:
        simulate(
            replace(
                raw,
                order_bundle=replace(
                    b, recorded_reports=(*prefix, replace(retry, legs=tuple(legs)))
                ),
            )
        )
    n = exc.value.quantbt_financial_partial
    assert n.order_execution.correction_count == 3
    assert wallet(n) == [(0, 1224, 0), (1, 4, 5), (2, 173, 0)]
    assert list(n.order_execution.report_fee_counts) == [10, 2, 2, -1, -1, -1]


@pytest.mark.parametrize("perm", PERMS)
@pytest.mark.parametrize("oid", [11, 12])
@pytest.mark.parametrize("cancel_at", [22, 24])
def test_spend_restored_base_only_after_peer_cancel(perm, oid, cancel_at):
    # Both holds together exhaust the five owned lots. Emptying the
    # selected order also requires one extra unit of base for its fee.
    raw = scenario(q=8, perm=perm, edits=[(cancel_at, 23 - oid, 0)])
    bund = raw.order_bundle
    sale = bund.recorded_reports[oid - 10]
    qty = 3 if oid == 11 else 2
    quote = 0 if oid == 11 else 2
    op = replace(
        sale.operation,
        operation_id=40,
        source_event_id=40,
        economic_at=23,
        available_at=23,
        payload=(0, 1, quote, -qty),
        fees=((quote, qty, 701), (1, 1, 702)),
    )
    finish = replace(
        sale,
        event_id=330,
        source_id=330,
        report_id=130,
        quantity_lots=qty + 1,
        cumulative_sequence=11,
        economic_at=23,
        available_at=23,
        received_at=31,
        operation=op,
    )
    request = replace(
        raw,
        order_bundle=replace(bund, recorded_reports=(*bund.recorded_reports, finish)),
    )
    if cancel_at > 23:
        with pytest.raises(ValueError, match="exceeds owned base") as exc:
            simulate(request)
        n = exc.value.quantbt_financial_partial
        assert n.order_execution.correction_count == 3
        assert wallet(n) == [(0, 1322, 0), (1, 3, 5), (2, 173, 0)]
        return
    out = simulate(request)
    left, right = (1634, 173) if oid == 11 else (1322, 413)
    assert wallet(out.native) == [(0, left, 0), (1, 7 - qty, 0), (2, right, 0)]
    assert out.nav == left + right + 100 * (4 - qty)
    assert not any(row["working"] for row in orders(out))
