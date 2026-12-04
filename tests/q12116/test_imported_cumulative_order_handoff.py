"""Resume cumulative recorded executions across a sealed native owner boundary."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_imported_order_receipts import CUMULATIVE_CAPABILITY

from .test_imported_product_claim_settlement import config, successor
from .test_imported_terminal_order_receipts import _client_views
from .test_imported_working_order_handoff import working_successor
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_partial_cancel import _order_state
from .test_physical_action_receipts import _metrics
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _rows
from .test_product_claim_correction_batch import assert_claim_batch, claim_batch, claims
from .test_recorded_cumulative_working_correction import assert_physical, physical as original_physical


def physical(horizon, *, cross):
    request, plan = original_physical(horizon, cross=cross)
    data = request.financial
    bundle = data.order_bundle
    reports = []
    for row in bundle.recorded_reports:
        if row.operation is not None and row.operation.kind == 'correction':
            # The opening account feedback is delivered at 8. Keep the cumulative
            # confirmation pending while putting the correction on either side of the cut.
            if horizon < 10:
                continue
            operation = replace(row.operation, available_at=10,
                                replacement=replace(row.operation.replacement, available_at=10))
            row = replace(row, available_at=10, operation=operation)
        reports.append(row)
    return replace(request, financial=replace(data, order_bundle=replace(bundle, recorded_reports=tuple(reports)))), plan


def continuous(request, plan, *, after):
    with NativeFinancialStreamSessionV2(request, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = _client_views(owner, after=after)
        result = owner.result(finalize=True).with_action_fx_basis((request,))
    assert_physical(result, terminal=[32, 31], metrics=(2, -3, 6, .5))
    assert _balances(result) == {(0, 0): (92, 0, 0, 0), (1, 0): (105, 0, 0, 0)}
    return views, result


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('cut', (9, 10), ids=('before-correction', 'after-correction'))
def test_partial_cumulative_order_and_confirmation_keep_reserves_and_receipts(cross, cut):
    whole, plan = physical(35, cross=cross)
    expected_views, expected = continuous(whole, plan, after=cut)
    source, _ = physical(cut, cross=cross)
    previous = _first_owner(source, plan).with_action_fx_basis((source,))
    assert _order_state(previous, 10) == ((1, 2) if cut == 9 else (2, 1)) + ('PartiallyFilled', 'None')
    options = config(previous, plan)
    prefix = options['imported_action_prefix']
    assert prefix.requires_cumulative_order_history()
    assert 10 in prefix.working_order_ids()
    assert any(row[5] == 20 for row in prefix.terminal_order_receipts().pending)
    root = working_successor(previous, source, cut)
    at_partial, _ = physical(12, cross=cross)
    middle = working_successor(previous, at_partial, cut)
    terminal = working_successor(previous, whole, cut)

    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        opening = owner.result()
        assert _balances(opening) == _balances(previous)
        assert _rows(opening, 'account.terminal_reservation_resources') == _rows(previous, 'account.terminal_reservation_resources')
        owner.append(middle, expected_generation=0)
        assert _client_views(owner, after=cut) == {at: row for at, row in expected_views.items() if at <= 12}
        assert _order_state(owner.result(), 10) == (3, 0, 'Terminal', 'None')
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, checkpoint, options) as owner:
        owner.append(terminal, expected_generation=1)
        assert _client_views(owner, after=12) == {at: row for at, row in expected_views.items() if at > 12}
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 1
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, terminal))
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)
    assert_physical(result, terminal=[32, 31], metrics=(2, -3, 6, .5))
    assert not _rows(result, 'account.terminal_reservations')
    assert result.native.order_execution.correction_count == int(cut == 9)


def test_cumulative_confirmation_survives_two_detached_owners_before_delivery():
    whole, plan = physical(35, cross=True)
    expected_views, expected = continuous(whole, plan, after=10)
    first_request, _ = physical(9, cross=True)
    first = _first_owner(first_request, plan).with_action_fx_basis((first_request,))
    second_request, _ = physical(10, cross=True)
    second_request = working_successor(first, second_request, 9)
    with NativeFinancialStreamSessionV2(second_request, **config(first, plan)) as owner:
        _advance(owner)
        second = owner.result(finalize=True).with_action_fx_basis((second_request,))
    assert _order_state(second, 10) == (2, 1, 'PartiallyFilled', 'None')
    prefix = second.action_prefix_for_import()
    assert prefix.requires_cumulative_order_history()
    assert any(row[5] == 20 for row in prefix.terminal_order_receipts().pending)
    final = working_successor(second, whole, 10)
    with NativeFinancialStreamSessionV2(final, **config(second, plan)) as owner:
        assert _client_views(owner, after=10) == expected_views
        result = owner.result(finalize=True).with_action_fx_basis((final,))
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)
    assert result.native.order_execution.correction_count == 0


def test_cumulative_handoff_rejects_fill_behind_the_retained_confirmation():
    original, plan = physical(10, cross=False)
    previous = _first_owner(original, plan).with_action_fx_basis((original,))
    root = working_successor(previous, original, 10)
    next_segment, _ = physical(12, cross=False)
    tail = working_successor(previous, next_segment, 10)
    bundle = tail.financial.order_bundle
    fill, = (row for row in bundle.recorded_reports if row.order_id == 10)
    reports = tuple(replace(row, cumulative_sequence=15) if row is fill else row for row in bundle.recorded_reports)
    bad = replace(tail, financial=replace(tail.financial, order_bundle=replace(bundle,
        recorded_reports=reports)))
    with NativeFinancialStreamSessionV2(root, **config(previous, plan)) as owner:
        _advance(owner)
        before = owner.result().native
        owner.append(bad, expected_generation=0)
        with pytest.raises(ValueError, match='cumulative confirmation|invalid order lifecycle transition') as error:
            _advance(owner)
        partial = error.value.quantbt_financial_partial
    assert partial.balance_counts.tolist() == before.balance_counts.tolist()
    assert partial.position_lots.tolist() == before.position_lots.tolist()
    assert partial.posting_counts.tolist() == before.posting_counts.tolist()


def retain_terminal_history(request):
    capabilities = tuple(sorted({*request.handshake.required_capabilities, CUMULATIVE_CAPABILITY}))
    return replace(request, handshake=replace(request.handshake, required_capabilities=capabilities))


def group_successor(prior, whole, horizon):
    cut = 19
    request = successor(prior, whole, opening=cut, horizon=horizon)
    data = request.financial
    fx = whole.financial.fx
    orders = data.order_bundle
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, fx=fx))
    reports = tuple(row for row in whole.financial.order_bundle.recorded_reports if cut < row.available_at <= horizon)
    return replace(request, financial=replace(data, fx=fx, order_bundle=replace(orders,
        initial_risk=risk, recorded_reports=reports)))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_opted_in_terminal_group_restates_both_expiry_claims_after_handoff(cross):
    source, plan = claim_batch(19, cross=cross)
    whole, _ = claim_batch(35, cross=cross)
    source, whole = retain_terminal_history(source), retain_terminal_history(whole)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert claims(prior) == {2002: (5, 3, 0), 2003: (5, 1, 0)}
    expected = _first_owner(whole, plan).with_action_fx_basis((whole,))
    assert_claim_batch(expected, horizon=35)
    root, middle, tail = (group_successor(prior, whole, at) for at in (19, 20, 35))
    options = config(prior, plan)
    assert options['imported_action_prefix'].requires_cumulative_order_history()
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        _advance(owner)
        owner.append(middle, expected_generation=0)
        _advance(owner)
        assert claims(owner.result()) == {2002: (0, -2, 1), 2003: (10, 6, 1)}
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, checkpoint, options) as owner:
        owner.append(tail, expected_generation=1)
        assert {21, 22, 29, 31, 32}.issubset(_advance(owner))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    assert claims(result) == {2002: (0, 0, 1), 2003: (10, 0, 1)}
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)
    assert [row['kind'] for row in _rows(result, 'account.operations') if row['parent_row'] is None].count('Correction') == 2
    assert not any(row['kind'] == 'PositionFill' and row['parent_row'] is None
                   for row in _rows(result, 'account.operations'))
