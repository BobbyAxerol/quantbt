"""Permute receipt clocks without moving a publication or spending a hidden fill."""

from dataclasses import replace
from hashlib import sha256
from itertools import permutations

import pytest

from quantbt.alpha_portfolio.order_feedback import received_order_reports
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.orders_q12108.test_public_recorded_reports import endpoint
from tests.q12116.test_recorded_working_quantity_native import balances, simulate
from tests.q12116.test_slice_correction_boundary import scenario


def chain(q1, q2, times, mode="incremental", *, cancel=False, cut=27, retry=False):
    raw = scenario(q1, 1, mode, cancel=cancel, received=times[1])
    b = raw.order_bundle
    orig, peer, one = b.recorded_reports
    orig = replace(orig, received_at=times[0])
    replacement = replace(
        one.operation.replacement,
        available_at=12,
        revision=2,
        payload=(0, 1, 0, q2),
        price="96",
        fees=((0, q2, 700),) if q2 else (),
    )
    op = replace(
        one.operation,
        operation_id=24,
        available_at=12,
        revision=2,
        replacement=replacement,
    )
    two = replace(
        one,
        event_id=305,
        source_id=305,
        report_id=103,
        previous_report_id=one.report_id,
        report_revision=2,
        available_at=12,
        received_at=times[2],
        operation=op,
        quantity_lots=q2,
        price_ticks=96 if mode == "incremental" else None,
    )
    rows = [orig, peer, one, two]
    if retry:
        rows.extend(
            replace(r, event_id=320 + i, source_id=320 + i)
            for i, r in enumerate((one, two))
        )
    return replace(
        raw,
        as_of=cut,
        order_bundle=replace(
            b,
            decision_times=tuple(i for i in (13, 15, 17, 19, 21) if i <= cut),
            recorded_reports=tuple(r for r in rows if r.available_at <= cut),
        ),
    )


def read(view):
    return (
        view.received_at,
        (
            view.known_balance_count(0, 0, 0),
            view.known_balance_count(0, 0, 1),
            view.known_balance_count(0, 1, 0),
        ),
        tuple(received_order_reports(view, [10], include_fees=True)[10]),
    )


def stream(q1, q2, times, mode, cancel, steps):
    owner = None
    views = []
    for generation, cut in enumerate(steps):
        request = FinancialExecutionRequestV1(
            financial=chain(q1, q2, times, mode, cancel=cancel, cut=cut, retry=True)
        )
        if owner is None:
            root = request
            owner = NativeFinancialStreamSessionV2(
                request, execution_source="recorded_reports"
            )
        else:
            owner.append(request, expected_generation=generation - 1)
        with owner:
            while (view := owner.advance_orders()) is not None:
                views.append(read(view))
                owner.submit_orders(())
            if cut == steps[-1]:
                return views, owner.result(finalize=True)
            packet = owner.checkpoint(caller_schema="inverted", caller_state=b"R70")
        owner, caller = NativeFinancialStreamSessionV2.restore(
            root,
            packet,
            execution_source="recorded_reports",
            caller_schema="inverted",
            expected_sha256=sha256(packet).hexdigest(),
        )
        assert caller == b"R70"


class Capture:
    def __init__(self, command=None):
        self.views = []
        self.command = command

    def on_order_event(self, context):
        self.views.append(read(context.observations))
        if self.command is not None and context.received_at == 15:
            context.submit(self.command)
            self.command = None


def run(raw, command=None):
    strategy = Capture(command)
    out = endpoint(mode="strategy").simulate(
        financial_request=FinancialExecutionRequestV1(financial=raw), strategy=strategy
    )
    return strategy.views, out


def holds(cancel, q1, q2):
    # The first revision can finish the order. A later bust of that
    # terminal fill does not recreate a working quantity.
    return (
        0 if cancel else 3,
        0 if cancel else 4 - q1,
        0 if cancel or q1 == 4 else 4 - q2,
    )


def expected(q1, q2, cancel, times, clock):
    # Quote available, quote locked and base. Start after the independent
    # order has paid 99+1, with 202 still locked. The first order locked
    # 404 at submission and released 303 only if canceled.
    h0, h1, h2 = holds(cancel, q1, q2)
    cash = 94 + 303 * int(cancel)
    reserved = 202 + 101 * (1 + h0)
    base = 1
    costs = (101, 98 * q1, 97 * q2)
    movements = (
        (101, -101, 1),
        (costs[1] - costs[0], 101 * (h1 - h0), q1 - 1),
        (costs[2] - costs[1], 101 * (h2 - h1), q2 - q1),
    )
    for at, (expense, locked, lots) in zip(times, movements, strict=True):
        if at <= clock:
            cash -= expense + locked
            reserved += locked
            base += lots
    return cash, reserved, base


def check_snapshot(snapshot, q1, q2, times, cancel):
    clock, book, rows = snapshot
    assert book == expected(q1, q2, cancel, times, clock)
    assert len(rows) == len({r.report_id for r in rows})
    assert all(r.received_at <= clock for r in rows)
    details = [r for r in rows if r.kind in ("Filled", "Corrected")]
    assert [r.available_at for r in details] == [
        at
        for received, at in sorted(zip(times, (5, 10, 12), strict=True))
        if received <= clock
    ]
    _, h1, h2 = holds(cancel, q1, q2)
    for r in details:
        i = (5, 10, 12).index(r.available_at)
        delta = (1, q1 - 1, q2 - q1)[i]
        assert (r.received_at, r.economic_at, r.command_id, r.revision_id) == (
            times[i],
            5,
            10,
            1,
        )
        assert r.fill_delta == delta
        assert r.fees == (((0, delta),) if delta else ())
        assert r.fill_price_ticks == (100, 97, 96)[i]
        visible = all(t <= clock for t in times[: i + 1])
        absolute = ((1, 3), (q1, h1), (q2, h2))[i]
        assert (r.filled, r.working) == (absolute if visible else (None, None))
    if cancel:
        (ack,) = [r for r in rows if r.kind == "Canceled"]
        assert (ack.filled, ack.working) == (
            (1, 0) if times[0] <= clock else (None, None)
        )


def check_physical(out, q1, q2, cancel):
    held = holds(cancel, q1, q2)[2]
    reserved = 202 + 101 * held
    assert balances(out.native) == (700 - 97 * q2 - reserved, reserved, 1 + q2)
    assert out.nav == 800 + 3 * q2
    first, second = orders(out)
    assert (first["filled"], first["working"], first["terminal_remainder"]) == (
        q2,
        held,
        4 - q2 - held,
    )
    assert (second["filled"], second["working"]) == (1, 2)
    journal = out.native.order_execution
    assert (journal.original_fill_count, journal.correction_count) == (2, 2)
    assert list(journal.report_fee_counts) == [d for d in (1, 1, q1 - 1, q2 - q1) if d]


CLOCKS = tuple(permutations((14, 18, 20)))
CASES = ((0, 3), (3, 0), (3, 2), (4, 1), (1, 1))


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel", [True, False])
@pytest.mark.parametrize("times", CLOCKS)
@pytest.mark.parametrize("q1,q2", CASES)
def test_permuted_details_and_fees_across_all_gaps(q1, q2, times, cancel, mode):
    batch, baseline = run(chain(q1, q2, times, mode, cancel=cancel))
    cold, continued = stream(q1, q2, times, mode, cancel, (9, 11, 13, 15, 19, 21, 27))
    assert cold == batch
    assert {14, 15, 17, 18, 19, 20, 21} <= {at for at, _, _ in batch}
    for snapshot in batch:
        if snapshot[0] >= 14:
            check_snapshot(snapshot, q1, q2, times, cancel)
    for output in (baseline, continued):
        check_physical(output, q1, q2, cancel)
    assert reports(baseline) == reports(continued)
    page = "account.cash_postings"
    assert (
        baseline.financial_audit_page(page, 0)["rows"]
        == continued.financial_audit_page(page, 0)["rows"]
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize(
    "q1,q2,known,lots,accepted",
    [
        (0, 3, 498, 3, False),
        (0, 3, 498, 2, True),
        (3, 0, 204, 4, True),
        (3, 0, 204, 5, False),
    ],
)
def test_admission_checks_physical_cash_despite_incomplete_reports(
    mode, q1, q2, known, lots, accepted
):
    raw = chain(q1, q2, (20, 14, 18), mode, cancel=True)
    command = replace(
        raw.order_bundle.scheduled_commands[0].command,
        order_id=13,
        command_id=13,
        demand_count=lots,
    )
    views, out = run(raw, command)
    assert next(book for t, book, _ in views if t == 15)[0] == known
    (response,) = [r for r in reports(out) if r["order_id"] == 13]
    assert response["report_kind"] == (1 if accepted else 2)
    if not accepted:
        assert response["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
    extra = 101 * lots if accepted else 0
    assert balances(out.native) == (498 - 97 * q2 - extra, 202 + extra, 1 + q2)
    assert out.nav == 800 + 3 * q2


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize(
    "mutation",
    ["absent", "fork", "wrong-revision", "wrong-root", "clock-retry", "fee-retry"],
)
def test_broken_revision_chain_cannot_post_twice(mode, mutation):
    raw = chain(3, 2, (20, 18, 14), mode)
    b = raw.order_bundle
    initial, peer, first, last = b.recorded_reports
    rows = [initial, peer, first]
    if mutation == "absent":
        rows.pop()
    if mutation == "fork":
        last = replace(last, previous_report_id=initial.report_id)
    if mutation == "wrong-revision":
        last = replace(last, order_revision_id=2)
    if mutation == "wrong-root":
        last = replace(last, operation=replace(last.operation, payload=(23,)))
    if mutation.endswith("retry"):
        rows.append(last)
        last = replace(last, event_id=360, source_id=360)
        if mutation == "clock-retry":
            last = replace(last, received_at=15)
        else:
            last = replace(
                last,
                operation=replace(
                    last.operation,
                    replacement=replace(
                        last.operation.replacement, fees=((0, 9, 700),)
                    ),
                ),
            )
    with pytest.raises(ValueError) as err:
        simulate(
            replace(
                raw,
                order_bundle=replace(
                    b, recorded_reports=(*rows, last), decision_times=()
                ),
            )
        )
    partial = err.value.quantbt_financial_partial
    n = 0 if mutation == "absent" else 2 if mutation.endswith("retry") else 1
    assert partial.order_execution.correction_count == n
    assert balances(partial) == [(94, 505, 2), (103, 303, 4), (102, 404, 3)][n]


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel", [True, False])
@pytest.mark.parametrize(
    "times", [(14, 14, 14), (18, 14, 14), (20, 14, 20), (14, 20, 14)]
)
def test_tied_receipts_mask_until_last_missing_detail(mode, cancel, times):
    views, out = run(chain(3, 2, times, mode, cancel=cancel, retry=True))
    check_physical(out, 3, 2, cancel)
    for clock, book, rows in views:
        if clock < 14:
            continue
        # Do not infer that all same-tick callbacks have the same prefix.
        visible = {r.available_at for r in rows if r.kind in ("Corrected", "Filled")}
        effective = tuple(
            at if src in visible else 100
            for at, src in zip(times, (5, 10, 12), strict=True)
        )
        assert book == expected(3, 2, cancel, effective, clock)
        for report in rows:
            if report.available_at in visible:
                enough = all(
                    src in visible for src in (5, 10, 12) if src <= report.available_at
                )
                assert (report.filled is not None) == enough
    assert views[-1][1] == balances(out.native)


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel", [True, False])
def test_changed_final_revision_does_not_change_client_prefix(mode, cancel):
    prefix = []
    final = []
    for q2 in (0, 3):
        views, out = run(chain(2, q2, (20, 14, 18), mode, cancel=cancel))
        prefix.append([v for v in views if v[0] < 18])
        check_physical(out, 2, q2, cancel)
        final.append(out.nav)
    assert prefix[0] == prefix[1]
    assert final == [800, 809]
