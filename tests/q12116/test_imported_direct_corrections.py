"""Use the original and corrected monetary vintages on both sides of an owner cut."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1
from quantbt.core.financial_direct_corrections import CAPABILITY
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_imported_position_receipts import raw_exit
from .test_imported_product_claim_settlement import config
from .test_imported_terminal_order_receipts import _client_views
from .test_imported_working_order_handoff import working_successor
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _metrics
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _rows


def corrected(horizon, cross, *, price='94'):
    request, plan = raw_exit(horizon, cross)
    if horizon < 9:
        return request, plan
    current = request.financial
    original = current.operations[-1]
    replacement = replace(original, revision=1, available_at=9, price=price, fees=((0, 3, 902),))
    correction = FinancialOperation(33, 32, 'correction', (32,), 9, 9, revision=1,
                                    definition_revision=1, replacement=replacement)
    handshake = replace(request.handshake, required_capabilities=tuple(sorted({
        *request.handshake.required_capabilities, 'order_raw_correction_authority_v1'
    })))
    return replace(request, handshake=handshake,
                   financial=replace(current, operations=(*current.operations, correction))), plan


def successor(prior, request, cut):
    root = working_successor(prior, request, cut)
    operations = tuple(operation for operation in request.financial.operations if operation.available_at > cut)
    capabilities = tuple(sorted({*root.handshake.required_capabilities, CAPABILITY}))
    carry = root.financial.carry_bundle
    events = tuple(event for event in carry.events if event.available_at > cut)
    return replace(root, handshake=replace(root.handshake, required_capabilities=capabilities),
                   financial=replace(root.financial, operations=operations, carry_bundle=replace(carry, events=events)))


def continuous(request, plan, *, price):
    with NativeFinancialStreamSessionV2(request, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((request,))
    assert views[10][0] == views[15][0] == (0, 1)
    assert views[10][1][0] == 109 and views[15][1][0] == (91 if price == '94' else 108)
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [15, 31]
    metrics = _metrics(result)
    assert tuple(metrics[k] for k in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')) == (
        (2, -17, 6, 0.) if price == '94' else (2, 0, 6, .5))
    return views, result


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('cut', (8, 11), ids=('before-correction', 'before-receipt'))
def test_correction_and_feedback_join_the_original_book_across_restore(cross, cut):
    whole, plan = corrected(35, cross)
    views, expected = continuous(whole, plan, price='94')
    original, _ = corrected(cut, cross)
    prior = _first_owner(original, plan).with_action_fx_basis((original,))
    options = config(prior, plan)
    assert _balances(prior)[(0, 0)][0] == (109 if cut == 8 else 91)
    assert _metrics(prior)['closed_count'] == 0
    receipts = {row.source_event: row for row in options['imported_action_prefix'].cash_receipts()}
    if cut == 11:
        correction = receipts[33]
        assert (correction.kind, correction.received_at, correction.position, correction.effects) == (
            'position_correction', 15, (0, (0, 0., 11), (0, 0., -6)), ((0, 0, (-18, 0, 0, 0, 0, 0, 0)),))
    else:
        assert set(receipts) == {32}
        assert options['imported_action_prefix'].correction_history() is not None
    root = successor(prior, original, cut)
    middle = successor(prior, corrected(13, cross)[0], cut)
    tail = successor(prior, whole, cut)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        clocks = (FinancialInputClockV2(operation_id=33, source_id=33, source_sequence=0),) if cut == 8 else ()
        owner.append(middle, expected_generation=0, financial_clocks=clocks)
        assert _client_views(owner, after=cut) == {at: row for at, row in views.items() if cut < at <= 13}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        interim = owner.result(finalize=True).with_action_fx_basis((root, middle))
    assert _balances(interim) == {(0, 0): (91, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert _actions(interim)['alpha']['completion']['status'] == 'open'
    assert _actions(interim)['alpha']['native_net_counts'] == {0: -9}
    correction, = [row for row in interim.action_prefix_for_import().cash_receipts()
                   if row.kind == 'position_correction']
    assert correction.received_at == 15
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1)
        assert _client_views(owner, after=13) == {at: row for at, row in views.items() if at > 13}
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)
    local = {row['operation_id'] for row in _rows(result, 'account.operations') if row['parent_row'] is None}
    assert 32 not in local and (33 in local) == (cut == 8)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_fee_only_correction_with_no_position_posting_keeps_its_receipt(cross):
    whole, plan = corrected(35, cross, price='111')
    views, expected = continuous(whole, plan, price='111')
    original, _ = corrected(11, cross, price='111')
    prior = _first_owner(original, plan).with_action_fx_basis((original,))
    options = config(prior, plan)
    receipt, = options['imported_action_prefix'].cash_receipts()
    assert (receipt.kind, receipt.position, receipt.effects) == (
        'position_correction', None, ((0, 0, (-1, 0, 0, 0, 0, 0, 0)),))
    root = successor(prior, original, 11)
    tail = successor(prior, whole, 11)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner, after=11) == {at: row for at, row in views.items() if at > 11}
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)


def test_sealed_correction_rejects_a_changed_realized_posting():
    request, plan = corrected(11, False)
    result = _first_owner(request, plan).with_action_fx_basis((request,))
    prefix = result.action_prefix_for_import()
    (identity, receipts), = prefix.receipts.rows
    receipt, = receipts.cash_payments
    changed = replace(receipt, position=(0, (0, 0., 11), (0, 0., -7)))
    forged = ImportedActionReceiptsV1(rows=((identity, replace(receipts, cash_payments=(changed,))),))
    with pytest.raises(ValueError, match='pending position correction differs from its sealed native effects'):
        replace(prefix, receipts=forged)


def with_funding(horizon):
    request, plan = corrected(horizon, True)
    entitlement = CarryEvent(1001, 'funding_entitlement', (0, 0, 1), 3, 3, 1001, 0, reference='100')
    payment = CarryEvent(1002, 'funding_payment', (1001,), 8, 8, 1002, 0,
                         received_at=18, rate='0.02', causes=(1001,))
    data = request.financial
    events = tuple(event for event in (entitlement, payment) if event.available_at <= horizon)
    return replace(request, financial=replace(data, carry_bundle=replace(data.carry_bundle, events=events))), plan


def test_raw_correction_and_funding_keep_their_own_cash_and_receive_clocks():
    whole, plan = with_funding(35)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = _client_views(owner)
        expected = owner.result(finalize=True).with_action_fx_basis((whole,))
    assert [views[at][1][0] for at in (10, 15, 18)] == [109, 91, 89]
    source, _ = with_funding(11)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    assert [(row.kind, row.received_at) for row in options['imported_action_prefix'].cash_receipts()] == [
        ('position_correction', 15), ('funding', 18)]
    root = successor(prior, source, 11)
    tail = successor(prior, whole, 11)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner, after=11) == {at: row for at, row in views.items() if at > 11}
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _balances(result) == _balances(expected) == {(0, 0): (89, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [18, 31]
    assert _metrics(result) == _metrics(expected)
    metrics = _metrics(result)
    assert tuple(metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost')) == (
        2, -19, 6, 2)


def quantity_revision(horizon, cross):
    request, plan = raw_exit(horizon, cross)
    data = request.financial
    original = data.operations[0]
    replacement = replace(original, revision=1, available_at=9, payload=(0, 0, 2))
    correction = FinancialOperation(33, 30, 'correction', (30,), 9, 9, revision=1,
                                    definition_revision=1, replacement=replacement)
    exit_fill = FinancialOperation(34, 34, 'position_fill', (0, 0, -1), 16, 16, price='100', definition_revision=1)
    operations = (*data.operations, *(row for row in (correction, exit_fill) if row.available_at <= horizon))
    capabilities = tuple(sorted({*request.handshake.required_capabilities, 'order_raw_correction_authority_v1'}))
    return replace(request, handshake=replace(request.handshake, required_capabilities=capabilities),
                   financial=replace(data, operations=operations)), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_quantity_only_revision_restores_lots_and_awaits_the_new_exit(cross):
    whole, plan = quantity_revision(35, cross)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = _client_views(owner)
        expected = owner.result(finalize=True).with_action_fx_basis((whole,))
    assert [views[at][0][0] for at in (10, 15, 22)] == [0, 1, 0]
    assert [views[at][1][0] for at in (10, 15, 22)] == [109, 109, 109]

    source, _ = quantity_revision(11, cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    receipt, = options['imported_action_prefix'].cash_receipts()
    assert (receipt.kind, receipt.position, receipt.effects) == (
        'position_correction', (0, (0, 0., 11), (1, 100., 11)), ())
    root = successor(prior, source, 11)
    tail = successor(prior, whole, 11)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        clock = FinancialInputClockV2(operation_id=34, source_id=34, source_sequence=0)
        owner.append(tail, expected_generation=0, financial_clocks=(clock,))
        assert _client_views(owner, after=11) == {at: row for at, row in views.items() if at > 11}
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [22, 31]
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)


def test_raw_correction_cannot_change_an_order_owned_fill():
    base, plan = raw_exit(35, False)
    data = base.financial
    original, = (row.operation for row in data.order_bundle.recorded_reports)
    replacement = replace(original, revision=1, available_at=16, price='90')
    invalid = FinancialOperation(33, original.source_event_id, 'correction', (original.operation_id,),
                                 16, 16, revision=1, definition_revision=1, replacement=replacement)
    capabilities = tuple(sorted({*base.handshake.required_capabilities, 'order_raw_correction_authority_v1'}))
    request = replace(base, handshake=replace(base.handshake, required_capabilities=capabilities),
                      financial=replace(data, operations=(*data.operations, invalid)))
    with pytest.raises(ValueError, match='UnsupportedCorrection') as rejected:
        _first_owner(request, plan)
    partial = rejected.value.quantbt_financial_partial
    journal = partial.financial_audit_page_v1('account.operations', 0, 32, 4096)['rows']
    assert original.operation_id in {row['operation_id'] for row in journal}
    assert 33 not in {row['operation_id'] for row in journal}
