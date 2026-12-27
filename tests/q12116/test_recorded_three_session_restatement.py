"""Recorded fills through two owner changes, bust and delayed fee notification."""

from dataclasses import replace

import pytest

from tests.q12116.test_physical_action_corrected_receipts import _corrected_request
from tests.q12116.test_physical_late_product_restatement import _rows
from tests.q12116.test_predeclared_report_lineage_handoff import at_horizon, suffix
from tests.q12116.test_recorded_correction_lineage import (
    FinancialExecutionRequestV1,
    audit_rows,
    received_order_reports,
)
from tests.q12116.test_recorded_session_transition import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    Session,
    _actions,
    _balances,
    _client_views,
    _metrics,
    _restore,
    config,
    working_successor,
)
from tests.q12116.test_spot_cross_market_revision_rights import (
    FinancialOperation,
    pair,
    wallet,
)


def tape(cross=True, fee=3, late=32, retry=False):
    req, plan = _corrected_request(35, cross=cross, correction_receipt=late)
    data = req.financial
    b = data.order_bundle
    orig, bust, refill, exit_, peer = b.recorded_reports
    revision = bust.operation
    void = replace(revision.replacement, payload=(0, 0, 0), fees=())
    bust = replace(bust, quantity_lots=0, operation=replace(revision, replacement=void))
    fill = replace(refill.operation, payload=(0, 0, -3))
    refill = replace(refill, quantity_lots=3, operation=fill)
    changed = replace(
        fill, fees=((0, fee, 700),) if fee else (), revision=1, available_at=19
    )
    op = replace(
        revision,
        operation_id=25,
        source_event_id=23,
        payload=(23,),
        economic_at=12,
        available_at=19,
        replacement=changed,
    )
    notice = replace(
        refill,
        event_id=306,
        source_id=306,
        report_id=105,
        previous_report_id=102,
        report_revision=1,
        available_at=19,
        received_at=27,
        operation=op,
    )
    reports = (orig, bust, refill, exit_, peer, notice)
    if retry:
        reports += tuple(
            replace(r, event_id=800 + i, source_id=800 + i)
            for i, r in enumerate((bust, refill, notice))
        )
    return replace(
        req, financial=replace(data, order_bundle=replace(b, recorded_reports=reports))
    ), plan


def segment(req, at):
    d = req.financial
    b = d.order_bundle
    return replace(
        req,
        financial=replace(
            d,
            as_of=at,
            order_bundle=replace(
                b,
                scheduled_commands=tuple(
                    x for x in b.scheduled_commands if x.available_at <= at
                ),
                recorded_reports=tuple(
                    x for x in b.recorded_reports if x.available_at <= at
                ),
            ),
        ),
    )


def run_tape(whole, plan, cuts, declared=False, cold=True):
    start = 0
    snapshots = []
    out = None
    for at in cuts:
        req = (at_horizon if declared else segment)(whole, at)
        if start:
            req = (suffix if declared else working_successor)(out, req, start)
            opts = config(out, plan)
        else:
            opts = dict(execution_source="recorded_reports", outcome_plan=plan)
        with Session(req, **opts) as owner:
            views = _client_views(owner)
            if cold:
                packet = owner.checkpoint(
                    caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
                )
            else:
                out = owner.result(finalize=True)
        if cold:
            with _restore(req, packet, opts) as owner:
                out = owner.result(finalize=True)
        out = out.with_action_fx_basis((req,))
        snapshots.append((at, views, out))
        start = at
    return snapshots


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("declared,cut", [(False, 10), (True, 10), (False, 18)])
def test_two_transfers_keep_replacement_fee_and_original_bust(cross, declared, cut):
    whole, plan = tape(cross)
    snapshots = run_tape(whole, plan, [6, cut, 35], declared)
    assert _balances(snapshots[-1][2]) == {
        (0, 0): (95, 0, 0, 0),
        (1, 0): (105, 0, 0, 0),
    }


def shared_base(oid, fee, release, cut=40, retry=False):
    """Two sell orders hold 4+3 units against a purchase of ten."""
    size = 4 if oid == 11 else 3
    raw = pair(
        10,
        edits=[(release, 23 - oid, 0)],
        sales=[(14, oid, 2, 0, 1), (20, oid, size, 0, 1)],
        cut=40,
    )
    b = raw.order_bundle
    buy, _, partial, full = b.recorded_reports

    def revise(row, at, seen, qty, extra, idx):
        f = row.operation
        quote = f.payload[2]
        fees = (((quote, qty, 701),) if qty else ()) + (
            ((1, extra, 702),) if extra else ()
        )
        updated = replace(
            f, revision=1, available_at=at, payload=(0, 1, quote, -qty), fees=fees
        )
        change = FinancialOperation(
            80 + idx,
            f.source_event_id,
            "correction",
            (f.operation_id,),
            f.economic_at,
            at,
            revision=1,
            definition_revision=1,
            replacement=updated,
        )
        return replace(
            row,
            event_id=600 + idx,
            source_id=600 + idx,
            available_at=at,
            received_at=seen,
            report_id=200 + idx,
            previous_report_id=row.report_id,
            report_revision=1,
            quantity_lots=qty,
            operation=change,
        )

    bust = revise(partial, 18, 34, 0, 0, 0)
    correction = revise(full, 23, 29, size, fee, 1)
    reports = (buy, partial, bust, full, correction)
    if retry:
        reports += tuple(
            replace(r, event_id=650 + i, source_id=650 + i)
            for i, r in enumerate(reports[1:])
        )
    return replace(
        raw,
        as_of=cut,
        order_bundle=replace(
            b,
            scheduled_commands=tuple(
                c for c in b.scheduled_commands if c.available_at <= cut
            ),
            recorded_reports=tuple(r for r in reports if r.available_at <= cut),
            decision_times=tuple(i for i in range(14, 36) if i <= cut),
        ),
    )


def stream_spot(oid, fee, release, cuts):
    callbacks = []
    opts = dict(execution_source="recorded_reports")
    saved = None
    for i, cut in enumerate(cuts):
        raw = shared_base(oid, fee, release, cut, len(cuts) > 1)
        req = FinancialExecutionRequestV1(financial=raw)
        if not i:
            root = req
            owner = Session(root, **opts)
        else:
            owner = _restore(root, saved, opts)
        with owner:
            if i:
                owner.append(req, expected_generation=i - 1)
            while (v := owner.advance_orders()) is not None:
                money = tuple(
                    v.known_balance_count(0, c, b)
                    for c, b in ((0, 0), (1, 0), (1, 1), (2, 0))
                )
                reports = received_order_reports(v, [10, 11, 12], include_fees=True)
                callbacks.append((v.received_at, money, reports))
                owner.submit_orders(())
            out = owner.result(finalize=cut == 40)
            if cut == 40:
                return callbacks, out
            if cut in (16, 18):
                assert wallet(out.native)[1] == (1, 3, 5 if cut == 16 else 7)
            saved = owner.checkpoint(
                caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
            )


@pytest.mark.parametrize("oid", [11, 12])
@pytest.mark.parametrize("release", [19, 21, 24])
@pytest.mark.parametrize("fee", [0, 3, 4, 6, 7, 8])
def test_spot_after_bust_counts_only_rights_at_refill(oid, release, fee):
    size = 4 if oid == 11 else 3
    held = 0 if release < 20 else 7 - size
    if size + held + fee > 10:
        for cuts in ((40,), (16, 18, 40)):
            with pytest.raises(ValueError, match="owned spot reduce-only execution"):
                stream_spot(oid, fee, release, cuts)
        return
    warm, expected = stream_spot(oid, fee, release, (40,))
    cold, out = stream_spot(oid, fee, release, (16, 18, 40))
    assert warm == cold
    for section in (
        "account.operations",
        "carry.execution_links",
        "account.cash_postings",
        "account.terminal_balances",
    ):
        assert audit_rows(out.native, section) == audit_rows(expected.native, section)
    left, right = (1406, 50) if oid == 11 else (990, 410)
    base = 10 - size - fee
    assert wallet(out.native) == [(0, left, 0), (1, base, 0), (2, right, 0)]
    assert out.nav == left + right + 100 * base
    for t, money, reports in cold:
        if t >= 29:
            assert money[0] + money[3] == left + right + (
                2 * (104 if oid == 11 else 120) if t < 34 else 0
            )
            assert money[1] + money[2] == base - 2 * (t < 34)
            if t >= 34:
                assert money == (left, base, 0, right)


@pytest.mark.parametrize("cross", [True, False])
@pytest.mark.parametrize("cut", [10, 15, 18, 20])
@pytest.mark.parametrize("fee,late", [(0, 24), (3, 32)])
def test_reordered_fee_and_void_preserve_each_callback(cross, cut, fee, late):
    whole, plan = tape(cross, fee, late)
    _, expected, ref = run_tape(whole, plan, [35], cold=False)[0]
    actual = run_tape(*tape(cross, fee, late, True), [6, cut, 35])
    seen = {t: row for _, views, _ in actual for t, row in views.items()}
    assert seen == expected
    assert sum(len(views) for _, views, _ in actual) == len(expected)
    for t, (positions, cash, _) in seen.items():
        # Signed notifications include the original one-lot sale until its bust arrives.
        alpha = 4 - int(t >= 11) - 3 * int(t >= 18) - int(t >= 22) + int(t >= late)
        assert positions == (alpha, int(8 <= t < 31))
        delta = (
            -7 * int(t >= 11)
            - 7 * int(t >= 18)
            + 4 * int(t >= 22)
            + 7 * int(t >= late)
            + (1 - fee) * int(t >= 27)
        )
        assert sum(cash[:2]) == 100 + delta
        assert sum(cash[2:]) == 100 + 5 * int(t >= 31)
    a, b, c = (s[2] for s in actual)
    assert _balances(a)[0, 0][:2] == (73, 20)
    assert (
        _balances(b)[0, 0][:2]
        == {10: (70, 30), 15: (93, 0), 18: (97, 0), 20: (98 - fee, 0)}[cut]
    )
    assert (
        _balances(c)
        == _balances(ref)
        == {(0, 0): (98 - fee, 0, 0, 0), (1, 0): (105, 0, 0, 0)}
    )
    assert _metrics(c) == _metrics(ref)
    assert (_metrics(c)["net_pnl"], _metrics(c)["allocated_fee"]) == (3 - fee, 4 + fee)
    alpha_action = _actions(c)["alpha"]
    assert alpha_action["native_fee_counts"] == {0: fee + 1}
    assert alpha_action["completion"]["terminal_at_ns"] == max(late, 27)
    # Each original and each revision belongs to exactly one segment.
    roots = [
        row["operation_id"]
        for _, _, out in actual
        for row in _rows(out, "account.operations")
        if row["parent_row"] is None and row["operation_id"] < 256
    ]
    assert sorted(roots) == [21, 22, 23, 24, 25, 30, 31, 220]


@pytest.mark.parametrize(
    "issue,reason",
    [
        ("spent", "financial identity/clock"),
        ("source", "lineage differs"),
        ("target", "targets differ"),
        ("conflicting_retry", "DuplicateConflict"),
    ],
)
@pytest.mark.parametrize("cut", [10, 18])
def test_fee_cannot_rebind_after_two_cuts(issue, reason, cut):
    whole, plan = tape()
    d = whole.financial
    b = d.order_bundle
    *rows, notice = b.recorded_reports
    op = notice.operation
    if issue == "spent":
        op = replace(op, operation_id=21)
    elif issue == "source":
        op = replace(op, source_event_id=21)
    elif issue == "target":
        op = replace(op, payload=(21,))
    else:
        rows.append(notice)
        notice = replace(notice, event_id=808, source_id=808)
        op = replace(op, replacement=replace(op.replacement, fees=((0, 4, 700),)))
    bad = replace(
        whole,
        financial=replace(
            d,
            order_bundle=replace(
                b, recorded_reports=(*rows, replace(notice, operation=op))
            ),
        ),
    )
    for cuts in ((35,), (6, cut, 35)):
        with pytest.raises(ValueError, match=reason):
            run_tape(bad, plan, cuts)


def test_local_fee_cannot_substitute_successor_opening_for_lifetime_opening():
    from quantbt.core.financial_action_fx import FX_KEY, FX_PREFIX_KEY
    from quantbt.core.financial_fx_attribution import attribute_action_fx
    from quantbt.core.financial_outcome_pages import _encode
    from quantbt.core.outcome_source import OutcomeInvalid

    whole, plan = tape()
    final = run_tape(whole, plan, (6, 10, 35))[-1][2]
    source = final.metadata[FX_KEY]
    history = final.metadata[FX_PREFIX_KEY]
    assert source.imports_correction_journal and not source.has_detached_correction
    for name in ("account.opening_balances", "account.opening_positions"):
        rows = dict(source.pages.section_rows)[name]
        assert rows != dict(source.revised.section_rows)[name]
        changed = tuple(
            (k, rows if k == name else values)
            for k, values in source.revised.section_rows
        )
        # Keep the substituted page self-consistent. The independent predecessor
        # comparison must reject even a well-formed page with a fresh digest.
        header = source.revised.metadata()
        header["sections"][name] = len(rows)
        wrong = replace(
            source,
            revised=replace(
                source.revised, metadata_json=_encode(header), section_rows=changed
            ),
        )
        zeros = {(0, 0): 0, (1, 0): 0}
        with pytest.raises(OutcomeInvalid, match="revised opening differs"):
            attribute_action_fx(
                (*history, wrong),
                plan,
                opening={},
                expected_capital=zeros,
                expected_fees={(0, 0): 4, (1, 0): 3},
                expected_funding=zeros,
            )
