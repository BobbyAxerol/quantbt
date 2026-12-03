"""Saved-packet and one-field negative controls; no native account execution."""
import json

import numpy as np
import pytest

from tools.q121_runtime import clock164_guard as owner, clock164_recovery as recovery
from tools.q121_runtime.clock164_inputs import corrected
from tools.q121_runtime.family164_oracle import _array
from tools.q121_runtime.stage3164_native_packet import read_packet
from tools.q121_runtime.stage3164_shared_actual import audit, reports
from tools.q121_runtime.shared164_lifecycle import audit as lifecycle


@pytest.fixture(scope='module')
def pilot(): return corrected('portfolio', 'adverse')[1]


@pytest.fixture
def witness(pilot):
    result = read_packet(owner.LANE / recovery.CASE)
    order = result.native.order_execution
    ids = _array(order, 'report_ids', 6, kind='iu')
    codes = _array(order, 'report_codes', 2, kind='iu')
    times = _array(order, 'report_times', 3, kind='i')
    late, = [i for i, row in enumerate(ids) if int(codes[i, 0]) == 3 and int(row[3]) == 301]
    cancel, = np.flatnonzero(_array(order, 'command_ids', 4, kind='iu')[:, 0] == 301)
    place, = np.flatnonzero(_array(order, 'command_ids', 4, kind='iu')[:, 0] == 201 * 256)
    return result, order, int(late), int(cancel), int(place), times


@pytest.fixture(scope='module')
def modeled_pilot():
    from tests.tools.test_spot164_facts import market
    from tools.q121_runtime.clock164_inputs import amend
    from tools.q121_runtime.stage3164_shared import make_shared

    return amend(make_shared(market(), 'adverse'))


@pytest.fixture
def modeled_witness(modeled_pilot):
    from tests.tools.test_stage3164_command_audit import witness as submitted_commands

    native, _, _ = submitted_commands()
    order = native.order_execution
    setup = modeled_pilot.policy_setup
    profile = modeled_pilot.request.order_bundle.profile
    available = setup.cancel_at + profile.cancel_latency_ns // 2
    received = available + profile.feedback_latency_ns
    order.command_times[:, 0] = (setup.entry_at, setup.cancel_at)
    order.command_counts[0, 1] = setup.upper_ticks[0]
    order.reports_available = True
    order.correction_count = 0
    order.original_fill_count = 1
    # One independently authored one-lot buy at 3,000 with a 0.0004 quote tariff.
    order.report_ids = np.array([[5, 51456, 201, 301, 1, 5]], dtype=np.uint64)
    order.report_ids_valid = np.ones((1, 6), dtype=bool)
    order.report_codes = np.array([[3, 1]], dtype=np.uint8)
    order.report_codes_valid = np.ones((1, 2), dtype=bool)
    order.report_keys = np.array([[0, 0]], dtype=np.uint32)
    order.report_keys_valid = np.ones((1, 2), dtype=bool)
    order.report_times = np.array([[available, available, received]], dtype=np.int64)
    order.report_sides = np.array([1], dtype=np.int8)
    order.report_sides_valid = np.ones(1, dtype=bool)
    order.report_fill_delta_lots = np.array([1], dtype=np.int64)
    order.report_fill_price_ticks = np.array([300_000], dtype=np.int64)
    order.report_fill_price_valid = np.ones(1, dtype=bool)
    order.report_fee_report_ids = np.array([5], dtype=np.uint64)
    order.report_fee_currencies = np.array([0], dtype=np.uint32)
    order.report_fee_counts = np.array([12_000], dtype=np.int64)
    _, (fill,) = reports(native, modeled_pilot.request)
    assert (fill.task, fill.fill.lots, fill.economic, fill.available, fill.received) == (
        201, 1, available, available, received)
    return native, order, order.report_times


def test_saved_race_reconciles_money_and_two_responses_without_rewriting(pilot, witness):
    result, order, _, _, _, _ = witness
    bits = lambda: {n: None if getattr(order, n) is None else getattr(order, n).tobytes()
                    for n, *_ in order.array_schema}
    before = bits()
    proof = audit(result, pilot.request)
    behavior = owner.qualify_behavior(result, pilot)
    assert proof['original_fills'] == 3 and proof['observations_checked'] == 406
    assert proof['maximum_nav_abs_error'] < 1e-8
    assert len(behavior['lifecycle']['cancel_responses']) == 2
    assert len(behavior['lifecycle']['fill_observations']) == 3
    assert before == bits()


@pytest.mark.parametrize('field,column,value', [
    ('report_ids', 1, 51457), ('report_ids', 2, 202), ('report_ids', 3, 999),
    ('report_ids', 3, 302), ('report_ids', 4, 2), ('report_ids_valid', 3, False),
    ('report_keys', 0, 1), ('report_keys', 1, 1), ('report_keys_valid', 0, False),
    ('report_sides', None, -1), ('report_sides_valid', None, False)])
def test_late_fill_cannot_use_foreign_identity_mask_revision_or_side(modeled_pilot, modeled_witness, field, column, value):
    native, order, _ = modeled_witness
    array = _array(order, field, 6 if field.startswith('report_ids') else 2
                   if field.startswith('report_keys') else 1, kind='biu')
    if column is None: array[0] = value
    else: array[0, column] = value
    with pytest.raises((AssertionError, ValueError)): reports(native, modeled_pilot.request)


@pytest.mark.parametrize('fault', ['before-request', 'at-request', 'at-effective',
    'after-effective', 'available-at-effective', 'feedback'])
def test_pending_window_is_strict_and_uses_native_availability(modeled_pilot, modeled_witness, fault):
    native, _, times = modeled_witness
    profile = modeled_pilot.request.order_bundle.profile
    requested = modeled_pilot.policy_setup.cancel_at
    effective = requested + profile.cancel_latency_ns
    if fault == 'feedback': times[0, 2] += 1
    elif fault == 'available-at-effective':
        times[0, 1:] = (effective, effective + profile.feedback_latency_ns)
    else:
        at = {'before-request': requested - 1, 'at-request': requested,
              'at-effective': effective, 'after-effective': effective + 1}[fault]
        times[0] = (at, at, at + profile.feedback_latency_ns)
    with pytest.raises(AssertionError, match='outside the strict pending-cancel/feedback window'):
        reports(native, modeled_pilot.request)


@pytest.mark.parametrize('row,field,column,value', [
    ('cancel', 'command_ids', 1, 202 * 256), ('cancel', 'command_codes', 0, 2),
    ('cancel', 'command_ids_valid', 1, False), ('cancel', 'command_ids_valid', 2, True),
    ('cancel', 'command_codes_valid', 0, False), ('cancel', 'command_keys_valid', 0, True),
    ('cancel', 'command_counts_valid', 0, True), ('cancel', 'command_flags_valid', 0, True),
    ('cancel', 'command_sides_valid', None, True), ('cancel', 'command_times_valid', 1, True),
    ('cancel', 'command_times', 0, 0), ('place', 'command_ids', 2, 202),
    ('place', 'command_ids', 3, 2), ('place', 'command_keys', 0, 1),
    ('place', 'command_codes', 0, 2), ('place', 'command_keys_valid', 0, False),
    ('place', 'command_sides', None, -1), ('place', 'command_times', 0, 0)])
def test_provenance_requires_actual_submitted_place_and_cancel(modeled_pilot, modeled_witness, row, field, column, value):
    native, order, _ = modeled_witness
    i = 1 if row == 'cancel' else 0
    width = 4 if field.startswith(('command_ids', 'command_codes')) else 1 if 'sides' in field else 2
    array = _array(order, field, width, kind='biu')
    if column is None: array[i] = value
    else: array[i, column] = value
    with pytest.raises((AssertionError, ValueError)): reports(native, modeled_pilot.request)


@pytest.mark.parametrize('fault', ['missing-cancel', 'duplicate-command', 'duplicate-response', 'response-mask'])
def test_no_missing_duplicate_or_masked_cancel_proof(pilot, witness, fault):
    result, order, late, cancel, place, _ = witness
    if fault in ('missing-cancel', 'duplicate-command'):
        _array(order, 'command_ids', 4)[cancel, 0] = 999 if fault == 'missing-cancel' else 201 * 256
        check = lambda: reports(result.native, pilot.request)
    else:
        codes = _array(order, 'report_codes', 2)
        if fault == 'duplicate-response': codes[late, 0] = 2
        else:
            response, = [i for i, row in enumerate(_array(order, 'report_ids', 6))
                if int(row[3]) == 301 and int(codes[i, 0]) in (2, 7)]
            _array(order, 'report_codes_valid', 2, kind='b')[response, 0] = False
        check = lambda: lifecycle(result, pilot)
    with pytest.raises((AssertionError, ValueError)): check()


def test_missing_native_command_columns_fail_with_explicit_provenance_error(modeled_pilot, modeled_witness):
    native, order, _ = modeled_witness
    del order.command_ids
    with pytest.raises(AssertionError, match='missing pending-cancel submitted command facts'):
        reports(native, modeled_pilot.request)


@pytest.mark.parametrize('field', ['report_fill_delta_lots', 'report_fee_counts', 'posting_counts'])
def test_money_and_quantity_corruptions_still_fail(pilot, witness, field):
    result, order, late, *_ = witness
    target = result.native if field == 'posting_counts' else order
    array = getattr(target, field).reshape(-1)
    array[late if field == 'report_fill_delta_lots' else 0] += 1
    with pytest.raises((AssertionError, ValueError)): audit(result, pilot.request)


def test_authority_protects_exact_failed_facts_and_cannot_expand(monkeypatch):
    original = recovery.authority()
    assert len(original['protected_pins']) == 34
    assert owner.shared.read_json(owner.LANE / recovery.CASE / 'receipt.json')['status'] == 'FAIL_RETAINED'
    reader = owner.shared.read_json
    for field, value in [('case', 'portfolio-base-family'), ('no_financial_rerun', 1),
        ('maximum_total_seconds', 601), ('maximum_cumulative_stage3_sessions', 11),
        ('protected_pins', {}), ('status', 'PROPOSED')]:
        with monkeypatch.context() as m:
            m.setattr(owner.shared, 'read_json', lambda p: reader(p) | {field: value}
                      if p == recovery.ORIGINAL_AUTHORITY else reader(p))
            with pytest.raises(ValueError): recovery.authority()


def test_original_failed_receipt_cannot_be_relabelled_or_recovery_source_swapped(monkeypatch):
    reader = owner.shared.read_json
    folder = owner.LANE / recovery.CASE
    with monkeypatch.context() as m:
        m.setattr(owner.shared, 'read_json', lambda p: reader(p) | {'status': 'PASS'}
            if p == folder / 'receipt.json' else reader(p))
        with pytest.raises(ValueError, match='exact saved'): recovery.authority()
    # No prospective recovery receipt exists during the initial qualification.
    if not (owner.LANE / 'commands' / recovery.COMMAND / 'receipt.json').is_file():
        assert not recovery.recovered(folder)
        assert not owner.scope_continuation_allowed(owner.source_pins())
    assert not recovery.recovered(owner.base.LANE / 'portfolio-base-family')


@pytest.mark.parametrize('field,value', [('new_financial_sessions', 1),
    ('reconciliation_command', 'other'), ('prior_authority_sha256', '0' * 64), ('protected_pins', {})])
def test_cold_wiring_successor_cannot_expand_or_erase_failure_custody(monkeypatch, field, value):
    reader = owner.shared.read_json
    monkeypatch.setattr(owner.shared, 'read_json', lambda p: reader(p) | {field: value}
        if p == recovery.WIRING_AUTHORITY else reader(p))
    with pytest.raises(ValueError): recovery.authority()


@pytest.mark.parametrize('ordinal', [1, 2, 3])
def test_spent_cleanup_debits_cannot_disappear_or_reduce(monkeypatch, ordinal):
    path = owner.LANE / f'cleanup-{ordinal:02}/receipt.json'
    digest = owner.q.digest
    monkeypatch.setattr(owner.q, 'digest', lambda p: '0' * 64 if p == path else digest(p))
    with pytest.raises(ValueError, match='cleanup debit'): owner.inherited_seconds(owner.shared.read_json(owner.ADMISSION))


def test_default_stopped_finance_has_no_implicit_continuation():
    import ast
    tree = ast.parse((owner.ROOT / 'tools/q121_runtime/spot164_native_guard.py').read_text())
    function, = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name == 'scope_continuation_allowed']
    assert isinstance(function.body[-1], ast.Return) and function.body[-1].value.value is False
