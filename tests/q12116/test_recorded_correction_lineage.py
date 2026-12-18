"""Verify recorded fill lineage across colliding labels and inverted receipts."""

from dataclasses import replace
from hashlib import sha256
from itertools import permutations

import pytest

from quantbt.alpha_portfolio.order_feedback import received_order_reports
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_inverted_correction_receipts import chain
from tests.q12116.test_shared_spot_correction_batch import (
    audit_rows,
    orders,
    scenario,
    simulate,
    spot_state,
    wallet,
)


def edit(op, which, oid):
    r = op.replacement
    if which == "source":
        op = replace(op, source_event_id=8099)
    elif which == "revision":
        op = replace(op, revision=98)
    elif which == "definition":
        op = replace(op, definition_revision=59)
    elif which == "cause":
        r = replace(r, causation_id=7777)
    elif which == "cause_peer":
        r = replace(r, causation_id=31 if oid != 12 else 30)
    elif which == "outer_cause":
        op = replace(op, causation_id=7777)
    elif which == "target":
        op = replace(op, payload=(31 if oid != 12 else 30,))
    elif which == "owner":
        r = replace(r, payload=(1, *r.payload[1:]))
    elif which == "nested_def":
        r = replace(r, definition_revision=59)
    elif which == "price":
        r = replace(r, price="101" if oid == 10 else "99")
    elif which == "corr":
        r = replace(r, correlation_id=404)
    elif which is not None:
        raise AssertionError(which)
    return replace(op, replacement=r)


def single(which=None, mode="incremental", cut=27):
    assert cut >= 12
    raw = chain(1, 1, (11, 19, 15), mode, cut=cut)
    b = raw.order_bundle
    *prefix, last = b.recorded_reports
    return replace(
        raw,
        order_bundle=replace(
            b,
            recorded_reports=(
                *prefix,
                replace(last, operation=edit(last.operation, which, 10)),
            ),
        ),
    )


def batch(which=None, oid=10, cut=40, perm=(0, 1, 2), retry=False, shared=88, edits=()):
    assert cut >= 19
    raw = scenario(cut=max(20, cut), fee=1, edits=edits)
    b = raw.order_bundle
    *base, first = b.recorded_reports
    base = [
        replace(row, operation=replace(row.operation, correlation_id=shared))
        for row in base
    ]
    legs = []
    more = []
    for i, (leg, qty, px, fee) in enumerate(
        zip(first.legs, [8, 2, 1], [96, 111, 117], [0, -1, 1])
    ):
        (m,) = leg.members
        old = m.operation
        orig = old.replacement
        one = replace(
            old, correlation_id=shared, replacement=replace(orig, correlation_id=shared)
        )
        legs.append(replace(leg, members=(replace(m, operation=one),)))
        quote = orig.payload[2]
        fees = ((quote, qty, 700 if not i else 701),) + (
            ((1, fee, 702),) if fee else ()
        )
        r = replace(
            orig,
            available_at=24,
            revision=2,
            correlation_id=shared,
            price=str(px),
            fees=fees,
            payload=(0, 1, quote, qty if not i else -qty),
        )
        op = replace(
            one, operation_id=1300 + i, available_at=24, revision=2, replacement=r
        )
        if m.order_id == oid:
            op = edit(op, which, oid)
        nxt = replace(
            m,
            operation=op,
            report_id=m.report_id + 1000,
            previous_report_id=m.report_id,
            report_revision=2,
            quantity_lots=qty,
        )
        more.append(
            replace(
                leg,
                through_report_id=m.report_id,
                through_quantity_lots=qty,
                members=(nxt,),
            )
        )
    first = replace(first, received_at=33, legs=tuple(legs))
    second = replace(
        first,
        event_id=32,
        source_id=232,
        available_at=24,
        received_at=28,
        legs=tuple(more[i] for i in perm),
    )
    rows = [*base, first, second]
    if retry:
        rows += [
            replace(e, event_id=34 + i, source_id=234 + i)
            for i, e in enumerate((first, second))
        ]
    return replace(
        raw,
        as_of=cut,
        order_bundle=replace(
            b,
            recorded_reports=tuple(e for e in rows if e.available_at <= cut),
            decision_times=tuple(t for t in b.decision_times if t <= cut),
        ),
    )


@pytest.mark.parametrize("mode", ["cumulative", "incremental"])
@pytest.mark.parametrize(
    "issue", ["source", "revision", "definition", "cause", "cause_peer"]
)
def test_single_false_lineage_never_consumes_revision(mode, issue):
    with pytest.raises(ValueError, match="lineage") as exc:
        simulate(single(issue, mode))
    n = exc.value.quantbt_financial_partial
    assert n.order_execution.correction_count == 1
    assert not any(r["operation_id"] == 24 for r in audit_rows(n, "account.operations"))


@pytest.mark.parametrize("oid", [10, 11, 12])
@pytest.mark.parametrize("issue", ["definition", "cause", "cause_peer"])
def test_bad_lineage_stops_all_three_revisions(oid, issue):
    with pytest.raises(ValueError, match="lineage") as exc:
        simulate(batch(issue, oid))
    n = exc.value.quantbt_financial_partial
    assert n.order_execution.correction_count == 3
    with pytest.raises(ValueError, match="Poisoned"):
        audit_rows(n, "carry.execution_links")
    assert wallet(n) == [(0, 1224, 0), (1, 4, 5), (2, 173, 0)]
    assert not any(
        r["operation_id"] in (1300, 1301, 1302)
        for r in audit_rows(n, "account.operations")
    )


PERMS = tuple(permutations(range(3)))


def check_book(out):
    # 8 purchased at 96 plus 8 in fees. Two sales at 111 and one
    # at 117 each cost one quote per lot. The base fees cancel.
    n = out.native
    assert spot_state(n) == (
        {
            (0, 0): (1444, 0, 0, 0, 0),
            (0, 1): (3, 4, 2, 1, 0),
            (0, 2): (166, 0, 0, 0, 0),
        },
        {(0, 11): 2, (0, 12): 2},
    )
    assert out.nav == 1444 + 166 + 100 * (8 - 2 - 1 - 1)
    assert [(r["order_id"], r["filled"], r["working"]) for r in orders(out)] == [
        (10, 8, 0),
        (11, 2, 2),
        (12, 1, 2),
    ]
    assert (
        n.order_execution.original_fill_count,
        n.order_execution.correction_count,
    ) == (3, 6)
    expected = []
    for i, (report, root) in enumerate([(100, 21), (110, 30), (111, 31)]):
        for v, op in enumerate((root, 1200 + i, 1300 + i)):
            expected.append((10 + i, report + v * 1000, op, root))
    assert (
        sorted(
            (r["order_id"], r["report_id"], r["operation_id"], r["source_id"])
            for r in audit_rows(n, "carry.execution_links")
        )
        == expected
    )
    rows = audit_rows(n, "account.operations")
    changes = [r for r in rows if r["kind"] == "Correction"]
    assert len(changes) == 6
    for r in changes:
        rev = r["revision"]
        idx = r["operation_id"] - (1100 + 100 * rev)
        assert rev in (1, 2) and 0 <= idx < 3
        assert (r["target"], r["causation_id"], r["available_at"]) == (
            [21, 30, 31][idx],
            28 + rev * 2,
            16 + rev * 4,
        )
        fill = rows[r["replacement_row"]]
        assert (
            fill["operation_id"],
            fill["source_event_id"],
            fill["revision"],
            fill["definition_revision"],
        ) == (r["target"], r["source_event_id"], rev, 1)
        assert fill["quote"] == (2 if idx == 2 else 0)


def watch(options, cuts):
    views = []
    for i, cut in enumerate(cuts):
        request = FinancialExecutionRequestV1(financial=batch(cut=cut, **options))
        if i == 0:
            root = request
            owner = NativeFinancialStreamSessionV2(
                root, execution_source="recorded_reports"
            )
        else:
            owner.append(request, expected_generation=i - 1)
        with owner:
            while (v := owner.advance_orders()) is not None:
                seen = received_order_reports(v, [10, 11, 12], include_fees=True)
                money = tuple(
                    v.known_balance_count(0, c, b)
                    for c, b in ((0, 0), (1, 0), (1, 1), (1, 3), (1, 4), (2, 0))
                )
                views.append((v.received_at, money, seen))
                owner.submit_orders(())
            if cut == cuts[-1]:
                return views, owner.result(finalize=True)
            packet = owner.checkpoint(caller_schema="lineage", caller_state=b"r74")
        owner, caller = NativeFinancialStreamSessionV2.restore(
            root,
            packet,
            execution_source="recorded_reports",
            caller_schema="lineage",
            expected_sha256=sha256(packet).hexdigest(),
        )
        assert caller == b"r74"


@pytest.mark.parametrize("perm", PERMS)
@pytest.mark.parametrize("label", [0, 10, 30, 2**53 + 1])
def test_colliding_labels_and_inverted_group_receipts(perm, label):
    options = dict(perm=perm, shared=label)
    warm, out = watch(options, (40,))
    cold, resumed = watch(
        dict(options, retry=True), (19, 20, 23, 24, 27, 28, 32, 33, 40)
    )
    assert warm == cold
    check_book(resumed)
    for table in (
        "account.operations",
        "account.cash_postings",
        "carry.execution_links",
        "account.terminal_balances",
    ):
        assert audit_rows(out.native, table) == audit_rows(resumed.native, table)
    clocks = [c for c, _, _ in cold]
    assert clocks.count(28) == clocks.count(33) == 4
    assert set(range(21, 36)) <= set(clocks)
    for clock, money, reports in cold:
        # Revision two arrives first. Its signed delta is visible immediately
        # but the cumulative quantities require both revisions.
        second = clock >= 28
        first = clock >= 33
        if clock >= 21:
            assert money == (
                1198 + 220 * second + 26 * first,
                5 - second - first,
                3 - second + 2 * first,
                2,
                1,
                290 - 7 * second - 117 * first,
            )
        for i, oid in enumerate((10, 11, 12)):
            receipts = [r for r in reports[oid] if r.kind == "Corrected"]
            assert [r.received_at for r in receipts] == [28] * second + [33] * first
            if second:
                r = receipts[0]
                assert r.fill_delta == [-1, 1, 0][i]
                assert dict(r.fees) == [{0: -1}, {0: 1, 1: -2}, {1: 2}][i]
                assert (r.filled, r.working) == (
                    [(8, 0), (2, 2), (1, 2)][i] if first else (None, None)
                )
            if first:
                r = receipts[1]
                assert (r.filled, r.working) == [(9, 0), (1, 3), (1, 2)][i]
                assert dict(r.fees) == [{0: -1}, {0: -1, 1: 1}, {1: -1, 2: -1}][i]


@pytest.mark.parametrize(
    "issue", ["owner", "price", "nested_def", "outer_cause", "target"]
)
@pytest.mark.parametrize("oid", [10, 11, 12])
@pytest.mark.parametrize("perm", [(0, 1, 2), (2, 1, 0)])
def test_bad_second_batch_preserves_prior_vintage(issue, oid, perm):
    with pytest.raises(ValueError, match=r"failed_operation=Some\(32\)") as exc:
        simulate(batch(issue, oid, perm=perm))
    n = exc.value.quantbt_financial_partial
    assert n.order_execution.correction_count == 3
    with pytest.raises(ValueError, match="Poisoned"):
        audit_rows(n, "carry.execution_links")
    assert spot_state(n) == (
        {
            (0, 0): (1224, 0, 0, 0, 0),
            (0, 1): (4, 5, 2, 1, 0),
            (0, 2): (173, 0, 0, 0, 0),
        },
        {(0, 11): 3, (0, 12): 2},
    )
    for table in (
        "account.operations",
        "account.cash_postings",
    ):
        assert all(
            r["operation_id"] not in (1300, 1301, 1302) for r in audit_rows(n, table)
        )


@pytest.mark.parametrize("perm", PERMS)
@pytest.mark.parametrize("oid", [10, 11, 12])
def test_correlation_can_change_between_revisions_but_not_on_retry(perm, oid):
    raw = batch("corr", oid, perm=perm, retry=True)
    accepted = simulate(raw)
    check_book(accepted)
    ops = audit_rows(accepted.native, "account.operations")
    (op,) = [r for r in ops if r["operation_id"] == 1300 + oid - 10]
    assert ops[op["replacement_row"]]["correlation_id"] == 404
    b = raw.order_bundle
    *prefix, resend = b.recorded_reports
    other = batch(oid=oid, perm=perm).order_bundle.recorded_reports[-1]
    changed = replace(resend, legs=other.legs)
    with pytest.raises(ValueError, match="DuplicateConflict") as exc:
        simulate(
            replace(raw, order_bundle=replace(b, recorded_reports=(*prefix, changed)))
        )
    for table in (
        "account.operations",
        "account.cash_postings",
    ):
        assert audit_rows(exc.value.quantbt_financial_partial, table) == audit_rows(
            accepted.native, table
        )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("issue", [None, "corr"])
def test_correct_third_revision_is_not_blocked(mode, issue):
    raw = single(issue, mode)
    b = raw.order_bundle
    last = b.recorded_reports[-1]
    rep = replace(last.operation.replacement, revision=3, available_at=16, price="95")
    op = replace(
        last.operation, revision=3, operation_id=25, available_at=16, replacement=rep
    )
    third = replace(
        last,
        operation=op,
        received_at=17,
        available_at=16,
        event_id=306,
        source_id=306,
        report_revision=3,
        report_id=104,
        previous_report_id=103,
        price_ticks=95 if mode == "incremental" else None,
    )
    out = simulate(
        replace(
            raw, order_bundle=replace(b, recorded_reports=(*b.recorded_reports, third))
        )
    )
    assert wallet(out.native) == [(0, 99, 505), (1, 2, 0)]
    assert out.nav == 804
    assert [
        (r["operation_id"], r["source_event_id"], r["revision"])
        for r in audit_rows(out.native, "account.operations")
        if r["kind"] == "Correction"
    ] == [(22, 21, 1), (24, 21, 2), (25, 21, 3)]


@pytest.mark.parametrize("oid", [11, 12])
@pytest.mark.parametrize("cancel_at", [25, 27])
@pytest.mark.parametrize("perm", PERMS)
def test_revised_sale_fee_cannot_spend_late_release(oid, cancel_at, perm):
    # At t24 there are seven base lots, of which only four are owned.
    # Each seller holds two. A fifth lot for fees needs a prior release.
    raw = batch(perm=perm, edits=[(cancel_at, 23 - oid, 0)], shared=oid)
    b = raw.order_bundle
    sale = b.recorded_reports[oid - 10]
    quote = 0 if oid == 11 else 2
    op = replace(
        sale.operation,
        operation_id=40,
        source_event_id=40,
        economic_at=26,
        available_at=26,
        payload=(0, 1, quote, -2),
        fees=((quote, 2, 701), (1, 1, 702)),
    )
    final = replace(
        sale,
        event_id=330,
        source_id=330,
        report_id=130,
        quantity_lots=4 if oid == 11 else 3,
        cumulative_sequence=11,
        economic_at=26,
        available_at=26,
        received_at=32,
        operation=op,
    )
    raw = replace(
        raw, order_bundle=replace(b, recorded_reports=(*b.recorded_reports, final))
    )
    if cancel_at > 26:
        with pytest.raises(ValueError, match="exceeds owned base") as exc:
            simulate(raw)
        assert wallet(exc.value.quantbt_financial_partial) == [
            (0, 1444, 0),
            (1, 3, 4),
            (2, 166, 0),
        ]
        return
    out = simulate(raw)
    left, right = (1652, 166) if oid == 11 else (1444, 406)
    assert wallet(out.native) == [(0, left, 0), (1, 4, 0), (2, right, 0)]
    assert out.nav == left + right + 100
    assert not any(o["working"] for o in orders(out))


@pytest.mark.parametrize("perm", PERMS)
@pytest.mark.parametrize("repeat", [False, True])
def test_original_cause_can_be_preserved_or_omitted(perm, repeat):
    raw = batch(perm=perm)
    b = raw.order_bundle
    buy, *others = b.recorded_reports
    # Borrow operation 70 is already committed before the purchase.
    buy = replace(buy, operation=replace(buy.operation, causation_id=70))
    if repeat:
        for j in (2, 3):
            group = others[j]
            legs = []
            for leg in group.legs:
                (m,) = leg.members
                if m.order_id == 10:
                    op = m.operation
                    op = replace(
                        op, replacement=replace(op.replacement, causation_id=70)
                    )
                    leg = replace(leg, members=(replace(m, operation=op),))
                legs.append(leg)
            others[j] = replace(group, legs=tuple(legs))
    check_book(
        simulate(replace(raw, order_bundle=replace(b, recorded_reports=(buy, *others))))
    )
