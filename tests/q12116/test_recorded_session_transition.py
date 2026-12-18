"""Cross a session boundary with open holds, late cash and unacknowledged revisions."""

from dataclasses import replace
from itertools import permutations

import pytest

from quantbt.alpha_portfolio.order_feedback import received_order_reports
from quantbt.backends.financial_stream_adapter import (
    NativeFinancialStreamSessionV2 as Session,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_imported_working_order_handoff import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _amended,
    _client_views,
    _first_owner,
    _restore,
    config,
    working_successor,
)
from tests.q12116.test_predeclared_funding_handoff import (
    assert_funding,
    funding_suffix,
    funding_tape,
    reference,
)
from tests.q12116.test_predeclared_report_lineage_handoff import (
    _actions,
    _balances,
    _metrics,
    at_horizon,
    continuous,
    report_tape,
    suffix,
)
from tests.q12116.test_recorded_correction_lineage import (
    audit_rows,
    orders,
    simulate,
    wallet,
)


def amend_tape(cross, field, target):
    whole, plan = _amended(35, cross=cross)
    bundle = whole.financial.order_bundle
    first, *rest = bundle.recorded_reports
    member = rest[target]
    op = replace(member.operation, **{field: getattr(first.operation, field)})
    rest[target] = replace(member, operation=op)
    return replace(
        whole,
        financial=replace(
            whole.financial,
            order_bundle=replace(bundle, recorded_reports=(first, *rest)),
        ),
    ), plan


@pytest.mark.parametrize("cross", [True, False])
@pytest.mark.parametrize("target", [0, 1], ids=["peer", "remainder"])
@pytest.mark.parametrize("field", ["operation_id", "source_event_id"])
@pytest.mark.parametrize("cut", [8, 9, 11])
def test_prefix_trade_identity_is_spent_before_receipt(cross, target, field, cut):
    bad, plan = amend_tape(cross, field, target)
    conflict = (
        "financial identity/clock" if field == "operation_id" else "DuplicateConflict"
    )
    with pytest.raises(ValueError, match=conflict):
        with Session(
            bad, execution_source="recorded_reports", outcome_plan=plan
        ) as owner:
            _client_views(owner)
    source, _ = _amended(cut, cross=cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, tail = (working_successor(prior, req, cut) for req in (source, bad))
    options = config(prior, plan)
    with Session(root, **options) as owner:
        assert _client_views(owner) == {}
        packet = owner.checkpoint(
            caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
        )
    # Must fail at execution, before rendering or reconstructing the FX basis.
    with pytest.raises(ValueError, match=conflict):
        with _restore(root, packet, options) as owner:
            owner.append(tail, expected_generation=0)
            _client_views(owner)


def spot_tape(cut, oid, perm, retry, when):
    from tests.q12116.test_recorded_correction_lineage import batch

    total = 3 if oid == 11 else 2
    raw = batch(
        cut=cut, perm=perm, retry=retry, edits=[(25, oid, total), (26, 23 - oid, 0)]
    )
    b = raw.order_bundle
    rows = b.recorded_reports
    if cut >= 27:
        sale = rows[oid - 10]
        quote = 0 if oid == 11 else 2
        op = replace(
            sale.operation,
            operation_id=40,
            source_event_id=40,
            economic_at=27,
            available_at=27,
            payload=(0, 1, quote, -1),
            fees=((quote, 1, 701), (1, 1, 702)),
        )
        fill = replace(
            sale,
            order_revision_id=2,
            event_id=330,
            source_id=330,
            report_id=130,
            quantity_lots=total,
            cumulative_sequence=11,
            economic_at=27,
            available_at=27,
            received_at=when,
            operation=op,
        )
        rows = (*rows, fill)
        if retry:
            rows = (*rows, replace(fill, event_id=331, source_id=331))
    return replace(
        raw,
        order_bundle=replace(
            b,
            recorded_reports=rows,
            scheduled_commands=tuple(
                e for e in b.scheduled_commands if e.available_at <= cut
            ),
        ),
    )


def observe_spot(oid, perm, when, cuts):
    snapshots = []
    packet = None
    opts = dict(execution_source="recorded_reports")
    for index, cut in enumerate(cuts):
        req = FinancialExecutionRequestV1(
            financial=spot_tape(cut, oid, perm, len(cuts) > 1, when)
        )
        if not index:
            root = req
            owner = Session(root, **opts)
        else:
            owner = _restore(root, packet, opts)
        with owner:
            if index:
                owner.append(req, expected_generation=index - 1)
            while (view := owner.advance_orders()) is not None:
                money = tuple(
                    view.known_balance_count(0, c, b)
                    for c, b in ((0, 0), (1, 0), (1, 1), (1, 3), (1, 4), (2, 0))
                )
                reports = received_order_reports(view, [10, 11, 12], include_fees=True)
                snapshots.append((view.received_at, money, reports))
                owner.submit_orders(())
            out = owner.result(finalize=cut == 40)
            if cut == 40:
                return snapshots, out
            if cut >= 24:
                hold = 4 if cut == 24 else 3 if cut == 25 else 1 if cut == 26 else 0
                expected = 7 - hold if cut < 27 else 5
                assert wallet(out.native)[1] == (1, expected, hold)
            packet = owner.checkpoint(
                caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
            )


@pytest.mark.parametrize("oid", [11, 12])
@pytest.mark.parametrize("when", [30, 32, 34])
@pytest.mark.parametrize("perm", list(permutations(range(3))))
def test_shared_base_remainder_cannot_repost_across_reconnect(oid, when, perm):
    warm, ref = observe_spot(oid, perm, when, (40,))
    cold, out = observe_spot(
        oid, perm, when, (19, 20, 24, 25, 26, 27, 28, 31, 32, 33, 40)
    )
    assert cold == warm
    for name in (
        "account.operations",
        "account.cash_postings",
        "carry.execution_links",
        "account.terminal_balances",
    ):
        assert audit_rows(out.native, name) == audit_rows(ref.native, name)
    assert not any(r["working"] for r in orders(out))
    left, right = (104, 0) if oid == 11 else (0, 120)
    assert wallet(out.native) == [(0, 1444 + left, 0), (1, 5, 0), (2, 166 + right, 0)]
    assert out.nav == 1444 + left + 166 + right + 100 * (5 - 2 - 1)
    assert set(range(21, 36)) <= {t for t, _, _ in cold}
    for t, money, reports in cold:
        if t < 21:
            continue
        first, second, amend, cancel, fill = (
            int(t >= at) for at in (33, 28, 31, 32, when)
        )
        # These are received deltas. The physical hold above never goes negative.
        assert money == (
            1198 + 26 * first + 220 * second + left * fill,
            5 - first - second + amend + 2 * cancel - fill,
            3 + 2 * first - second - amend - 2 * cancel - fill,
            2,
            1,
            290 - 117 * first - 7 * second + right * fill,
        )
        sales = [r for r in reports[oid] if r.kind == "Filled"]
        assert len(sales) == 1 + fill
        if fill:
            r = sales[-1]
            assert r.fill_delta == 1 and dict(r.fees) == {
                (0 if oid == 11 else 2): 1,
                1: 1,
            }
            assert (r.filled, r.working) == (
                ((3 if oid == 11 else 2), 0) if first else (None, None)
            )


@pytest.mark.parametrize("oid", [11, 12])
@pytest.mark.parametrize("fee", [3, 4])
def test_fee_on_final_sale_respects_owned_base_at_publication(oid, fee):
    raw = spot_tape(40, oid, (2, 1, 0), False, 32)
    b = raw.order_bundle
    *prefix, sale = b.recorded_reports
    op = sale.operation
    sale = replace(sale, operation=replace(op, fees=(op.fees[0], (1, fee, 702))))
    req = replace(raw, order_bundle=replace(b, recorded_reports=(*prefix, sale)))
    if fee == 4:
        with pytest.raises(ValueError, match="exceeds owned base") as exc:
            simulate(req)
        assert wallet(exc.value.quantbt_financial_partial) == [
            (0, 1444, 0),
            (1, 6, 1),
            (2, 166, 0),
        ]
    else:
        assert wallet(simulate(req).native)[1] == (1, 3, 0)


@pytest.mark.parametrize("cross", [True, False])
@pytest.mark.parametrize("cut", [10, 11, 15, 21, 30])
@pytest.mark.parametrize("mode", ["incremental", "retry", "restatement"])
def test_registered_revisions_pending_at_detach(cross, cut, mode):
    whole, plan = report_tape(mode, cross)
    source = at_horizon(whole, cut)
    views, ref = continuous(whole, plan, cut)
    out = detach(source, whole, plan, cut, suffix, views)
    assert _balances(out) == _balances(ref)
    assert _metrics(out) == _metrics(ref)
    # The results have distinct source envelopes. Compare the economic
    # fields and completion clocks, retaining each envelope's own identity.
    actual, expected = _actions(out), _actions(ref)
    assert actual.keys() == expected.keys()
    for key, action in actual.items():
        reference_action = expected[key]
        assert {k: v for k, v in action.items() if k != "completion"} == {
            k: v for k, v in reference_action.items() if k != "completion"
        }
        a, b = action["completion"], reference_action["completion"]
        assert a["source_identity"] != b["source_identity"]
        for name in ("observed_at_ns", "terminal_at_ns", "pending_obligation_ids"):
            assert a[name] == b[name]


def detach(source, whole, plan, cut, make, views):
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    opts = config(prior, plan)
    root, tail = (make(prior, req, cut) for req in (source, whole))
    with Session(root, **opts) as owner:
        assert _client_views(owner) == {}
        assert _balances(owner.result()) == _balances(prior)
        packet = owner.checkpoint(
            caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
        )
    with _restore(root, packet, opts) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == views
        return owner.result(finalize=True).with_action_fx_basis((root, tail))


@pytest.mark.parametrize("cross", [True, False])
@pytest.mark.parametrize("cut", [9, 22, 24, 25, 29])
@pytest.mark.parametrize(
    "initial,revised,amount", [("0.03", "0.01", -1), ("0.02", "0.04", -4)]
)
def test_pending_funding_revision_changes_cash_once(
    cross, cut, initial, revised, amount
):
    source, whole, plan = funding_tape(cut, cross, initial=initial, revised=revised)
    views, ref = reference(whole, plan, cut)
    out = detach(source, whole, plan, cut, funding_suffix, views)
    assert_funding(out, ref, amount=amount, terminal=33)
